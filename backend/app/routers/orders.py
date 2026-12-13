import asyncio
from collections import deque
import hashlib
import hmac
import json
import logging
import re
from datetime import datetime, timezone
from threading import Lock
from typing import Any, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, text
from sqlalchemy.orm import Session, load_only
from starlette.concurrency import run_in_threadpool

from app.adapters.supplier_adapter import DummyJSONAdapter
from app.core.concurrency import BoundedLRUDict, KeyedLockPool, SingleFlightAsyncCache
from app.core.config import settings
from app.core.membership import is_pro_member
from app.core.supabase_rest import (
    escape_like,
    execute_supabase_with_retry,
    fetch_live_product_row_https,
    fetch_product_by_id_https,
    get_supabase_client,
    invalidate_supabase_rest_cache,
    is_pg_tcp_reachable,
    is_product_active_row,
    same_email,
)
from app.database import SessionLocal, engine
from app.email_utils import send_order_confirmation
from app.models import Notification, Order, OrderItem, Product, User
from app.push_utils import send_push_notification
from app.security import get_current_user, get_optional_current_user, require_role, resolve_user_role

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Order Dispatch"])

_MEM_ORDERS_LOCK = Lock()
_MEM_ORDERS: deque[dict[str, Any]] = deque(maxlen=256)
_MEM_ORDER_SEQ: int = 5000

_FULFILLMENT_LOCK = Lock()
_FULFILLED_ORDER_IDS: BoundedLRUDict[bool] = BoundedLRUDict(max_size=1024, ttl_seconds=86400)
_FULFILLED_SESSION_IDS: BoundedLRUDict[bool] = BoundedLRUDict(max_size=1024, ttl_seconds=86400)
_ORDER_IDEMPOTENCY_CACHE: BoundedLRUDict[dict[str, Any]] = BoundedLRUDict(max_size=512, ttl_seconds=86400)
_ORDER_IDEMPOTENCY_FLIGHT = SingleFlightAsyncCache(max_entries=256, default_ttl=86400.0)
_STOCK_LOCK_POOL = KeyedLockPool(64)

# Authoritative server-side add-on catalog (never trust client-supplied prices)
_ADDON_FEES: tuple[tuple[str, tuple[str, ...], float], ...] = (
    ("gift_wrap", ("gift_wrap", "gift wrapping"), 9.99),
    ("extended_warranty", ("extended_warranty", "extended 2-year warranty", "2-year warranty"), 29.99),
    ("express_handling", ("express_handling", "priority express handling", "express handling"), 14.50),
)

_TAX_RATE = 0.05


def generate_order_receipt_token(order_id: int, customer_email: str) -> str:
    """Create an HMAC-SHA256 receipt capability token bound to order_id + customer_email."""
    secret = (settings.SECRET_KEY or "penguin-store-hmac-fallback").encode("utf-8")
    msg = f"order-receipt:{int(order_id)}:{customer_email.strip().lower()}".encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_order_receipt_token(
    order_id: int,
    customer_email: str,
    candidate_token: Optional[str],
) -> bool:
    if not candidate_token or not customer_email:
        return False
    expected = generate_order_receipt_token(order_id, customer_email)
    return hmac.compare_digest(candidate_token.strip(), expected)


def _compute_variant_delta(category: str, selected_variant: Optional[str]) -> float:
    if not selected_variant or not selected_variant.strip():
        return 0.0
    v = selected_variant.strip().lower()
    cat = (category or "").strip().lower()
    is_apparel = any(
        kw in cat for kw in ("cloth", "fashion", "apparel", "wear", "jacket", "shoe", "foot")
    )
    if is_apparel:
        if "pro custom fit" in v:
            return 18.0
        if v.startswith("xl") or "tailored fit" in v:
            return 8.0
        return 0.0

    if "collector studio edition" in v:
        return 45.0
    if "pro edition" in v:
        return 24.0
    return 0.0


def _compute_addons_unit_delta(
    selected_addons: Optional[List[str]],
    waived: tuple[str, ...] = (),
) -> float:
    if not selected_addons:
        return 0.0
    matched_ids: set[str] = set()
    total = 0.0
    for raw in selected_addons:
        if not raw:
            continue
        norm = str(raw).strip().lower()
        for addon_id, needles, fee in _ADDON_FEES:
            if addon_id not in matched_ids and addon_id not in waived and any(n in norm for n in needles):
                matched_ids.add(addon_id)
                total += fee
    return round(total, 2)


def _compute_moq_discount_percent(quantity: int) -> float:
    if quantity >= 50:
        return 22.0
    if quantity >= 10:
        return 12.0
    return 0.0


def compute_authoritative_unit_price(
    product_row: dict[str, Any],
    quantity: int,
    selected_variant: Optional[str] = None,
    selected_addons: Optional[List[str]] = None,
    waived_addons: tuple[str, ...] = (),
) -> float:
    """Compute exact unit price from live DB product record + variant + B2B MOQ tier + add-ons."""
    base_price = max(0.0, float(product_row.get("price") or 0.0))
    variant_delta = _compute_variant_delta(
        str(product_row.get("category") or ""),
        selected_variant,
    )
    moq_pct = _compute_moq_discount_percent(int(quantity))
    discounted_base = (base_price + variant_delta) * (1.0 - moq_pct / 100.0)
    addons_delta = _compute_addons_unit_delta(selected_addons, waived_addons)
    return round(discounted_base + addons_delta, 2)


def compute_authoritative_promo_discount(
    subtotal: float,
    promo_code: Optional[str],
) -> tuple[float, Optional[str]]:
    """Evaluate valid server-side promo rules; unknown codes yield $0.00 discount."""
    if subtotal <= 0 or not promo_code or not promo_code.strip():
        return 0.0, None
    code = promo_code.strip().upper()
    if code == "PENGUIN10":
        return round(subtotal * 0.10, 2), code
    if code == "WELCOME20":
        disc = 20.0 if subtotal >= 200.0 else round(subtotal * 0.10, 2)
        return round(min(disc, subtotal), 2), code
    if code in ("WHOLESALE15", "B2BBULK"):
        disc = round(subtotal * 0.15, 2) if subtotal >= 250.0 else round(subtotal * 0.08, 2)
        return round(min(disc, subtotal), 2), code
    if code == "ARCTIC5":
        disc = 5.0 if subtotal >= 15.0 else 0.0
        return round(min(disc, subtotal), 2), (code if disc > 0 else None)
    return 0.0, None


def calculate_server_order_pricing(
    items: List["CartItem"],
    promo_code: Optional[str] = None,
    product_lookup=None,
    waived_addons: tuple[str, ...] = (),
) -> dict[str, Any]:
    """
    Recalculate all unit prices, B2B MOQ discounts, add-ons, promo discounts,
    and 5% tax strictly on the server from live product records.
    """
    lookup_fn = product_lookup or fetch_live_product_row_https
    subtotal = 0.0
    resolved_lines: list[dict[str, Any]] = []
    for cart_item in items:
        prod_dict = lookup_fn(cart_item.product_id)
        if prod_dict is None or not is_product_active_row(prod_dict):
            raise HTTPException(
                status_code=404,
                detail=f"Product ID {cart_item.product_id} not found or unavailable.",
            )
        avail_stock = int(
            prod_dict.get("stock") if prod_dict.get("stock") is not None else 50
        )
        if avail_stock < cart_item.quantity:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Insufficient stock for {prod_dict.get('name')}. "
                    f"Available: {avail_stock}, Requested: {cart_item.quantity}"
                ),
            )
        unit_price = compute_authoritative_unit_price(
            prod_dict,
            quantity=cart_item.quantity,
            selected_variant=cart_item.selected_variant,
            selected_addons=cart_item.selected_addons,
            waived_addons=waived_addons,
        )
        line_total = round(unit_price * cart_item.quantity, 2)
        subtotal = round(subtotal + line_total, 2)
        resolved_lines.append(
            {
                "product": prod_dict,
                "cart_item": cart_item,
                "unit_price": unit_price,
                "line_total": line_total,
                "available_stock": avail_stock,
            }
        )

    discount, applied_code = compute_authoritative_promo_discount(subtotal, promo_code)
    taxable = max(0.0, round(subtotal - discount, 2))
    tax = round(taxable * _TAX_RATE, 2)
    grand_total = round(taxable + tax, 2)
    return {
        "lines": resolved_lines,
        "subtotal": round(subtotal, 2),
        "discount": discount,
        "applied_promo_code": applied_code,
        "tax": tax,
        "total": grand_total,
    }


def decrement_stock_atomic(
    client: Any,
    product_id: int,
    quantity: int,
    known_available: Optional[int] = None,
) -> bool:
    """
    Atomically decrement stock in PostgreSQL so 100+ concurrent checkouts
    can NEVER oversell inventory below zero.
    1) Single-statement atomic SQL `UPDATE ... WHERE stock >= qty RETURNING stock`
    2) Supabase RPC `decrement_stock_atomic` / `decrement_product_stock_atomic`
    3) Optimistic Compare-And-Swap (`.eq("stock", live_stock)`) retry loop
    """
    pid = int(product_id)
    qty = int(quantity)
    if qty <= 0:
        return False

    with _STOCK_LOCK_POOL.for_key(pid):
        # 1. Fastest & 100% atomic PostgreSQL row-locked conditional UPDATE
        if is_pg_tcp_reachable():
            try:
                with engine.begin() as conn:
                    row = conn.execute(
                        text(
                            """
                            UPDATE products
                            SET stock = stock - :qty
                            WHERE id = :pid
                              AND COALESCE(is_active, TRUE) = TRUE
                              AND COALESCE(stock, 0) >= :qty
                            RETURNING stock
                            """
                        ),
                        {"pid": pid, "qty": qty},
                    ).fetchone()
                    return row is not None and int(row[0]) >= 0
            except Exception as pg_exc:
                logger.debug("PG atomic stock update fallback to RPC/CAS for #%s: %s", pid, pg_exc)

        # 2. Supabase RPC functions
        for rpc_name in ("decrement_stock_atomic", "decrement_product_stock_atomic"):
            try:
                rpc_res = client.rpc(
                    rpc_name,
                    {"p_product_id": pid, "p_qty": qty},
                ).execute()
                if rpc_res.data is not None:
                    if isinstance(rpc_res.data, int):
                        return rpc_res.data >= 0
                    if isinstance(rpc_res.data, list) and rpc_res.data:
                        val = rpc_res.data[0]
                        return int(val) >= 0 if isinstance(val, int) else True
            except Exception:
                continue

        # 3. Optimistic CAS loop against LIVE database stock (never stale cache!)
        for _attempt in range(6):
            try:
                res = (
                    client.table("products")
                    .select("id,stock,is_active")
                    .eq("id", pid)
                    .limit(1)
                    .execute()
                )
                rows = res.data or []
                if not rows:
                    return False
                live_row = rows[0]
                if live_row.get("is_active") is False:
                    return False
                live_stock = int(live_row.get("stock") if live_row.get("stock") is not None else 0)
                if live_stock < qty:
                    return False

                upd = (
                    client.table("products")
                    .update({"stock": live_stock - qty})
                    .eq("id", pid)
                    .eq("stock", live_stock)
                    .execute()
                )
                if upd.data and len(upd.data) > 0:
                    return True
            except Exception as exc:
                logger.warning("CAS stock decrement retry error for #%s: %s", pid, exc)
                return False
        return False


def increment_stock_atomic(client: Any, product_id: int, quantity: int) -> None:
    """Compensating atomic stock restore if a subsequent line item in a multi-item order fails."""
    pid = int(product_id)
    qty = int(quantity)
    if qty <= 0:
        return
    with _STOCK_LOCK_POOL.for_key(pid):
        if is_pg_tcp_reachable():
            try:
                with engine.begin() as conn:
                    conn.execute(
                        text("UPDATE products SET stock = COALESCE(stock, 0) + :qty WHERE id = :pid"),
                        {"pid": pid, "qty": qty},
                    )
                    return
            except Exception:
                pass
        try:
            client.rpc("increment_stock_atomic", {"p_product_id": pid, "p_qty": qty}).execute()
            return
        except Exception:
            pass
        try:
            res = client.table("products").select("stock").eq("id", pid).limit(1).execute()
            if res.data:
                cur = int(res.data[0].get("stock") or 0)
                client.table("products").update({"stock": cur + qty}).eq("id", pid).execute()
        except Exception:
            pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _request_fingerprint(*parts: Any) -> str:
    """Bind an Idempotency-Key to its caller and cart so a reused key cannot replay
    another customer's order (and receipt token)."""
    blob = json.dumps(parts, sort_keys=True, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _checkout_cache_key(payload: "CheckoutRequest", clean_email: str, idem: str, user_id: Optional[int]) -> str:
    return _request_fingerprint(
        idem,
        clean_email,
        user_id,
        (payload.payment_method or "COD").strip().upper(),
        [item.model_dump() for item in payload.items],
        payload.promo_code,
    )


class CartItem(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., ge=1, le=1000)
    unit_price: Optional[float] = Field(default=None, gt=0, le=1_000_000)
    selected_variant: Optional[str] = Field(default=None, max_length=120)
    selected_addons: Optional[List[str]] = Field(default=None, max_length=10)
    pricing_mode: Optional[str] = Field(default="B2C", max_length=32)


class CheckoutRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=150)
    customer_email: str = Field(..., min_length=3, max_length=254)
    shipping_address: str = Field(..., min_length=1, max_length=300)
    city: str = Field(..., min_length=1, max_length=100)
    state_province: Optional[str] = Field(default="Punjab", max_length=100)
    country: Optional[str] = Field(default="Pakistan", max_length=100)
    postal_code: str = Field(..., min_length=1, max_length=30)
    promo_code: Optional[str] = Field(default=None, max_length=64)
    discount_amount: Optional[float] = Field(default=0.0, ge=0.0)
    tax_amount: Optional[float] = Field(default=0.0, ge=0.0)
    currency_code: Optional[str] = Field(default="USD", max_length=12)
    payment_method: Optional[str] = Field(default="COD", max_length=32)
    items: List[CartItem] = Field(..., max_length=50)


_UNPAID_DRAFT_STATUSES = {
    "pending",
    "pending_payment",
    "Pending Payment",
    "cancelled",
    "canceled",
    "Cancelled",
    "failed",
    "expired",
}


def clear_user_cart_everywhere_sync(
    user_id: Optional[int] = None,
    user_email: Optional[str] = None,
) -> int:
    """Clear the authenticated owner's `cart_items`.

    Only a server-derived `user_id` is honoured. An email typed into a checkout form is
    never used to pick a cart, otherwise a guest could empty another customer's cart.
    """
    if user_id is None or int(user_id) <= 0:
        return 0
    uid = int(user_id)
    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("cart_items").delete().eq("user_id", uid).execute()
        )
        return len(res.data or [])
    except Exception as exc:
        logger.warning("Failed to clear Supabase cart_items for user_id=%s: %s", uid, exc)
        return 0


_UNKNOWN_COLUMN = re.compile(r"Could not find the '([A-Za-z0-9_]+)' column")


def write_dropping_unknown_columns(write, rows: list[dict[str, Any]]) -> Any:
    """Run a PostgREST write, removing only the columns this database does not have yet.

    A partially applied migration must not cost us the columns that do exist, such as
    add-ons and the B2B pricing mode that revenue reporting is built on.
    """
    pending = [dict(r) for r in rows]
    for _ in range(16):
        try:
            return execute_supabase_with_retry(lambda c, p=pending: write(c, p))
        except Exception as exc:
            match = _UNKNOWN_COLUMN.search(str(exc))
            if not match or not any(match.group(1) in r for r in pending):
                raise
            column = match.group(1)
            pending = [{k: v for k, v in r.items() if k != column} for r in pending]
            if not any(pending):
                raise
    raise RuntimeError("Too many unknown columns; apply supabase_migrations.sql.")


def _safe_update_order_row_sync(order_id: int, updates: dict[str, Any]) -> None:
    """Update `orders` row in Supabase, gracefully stripping columns not yet migrated."""
    oid = int(order_id)
    try:
        write_dropping_unknown_columns(
            lambda c, p: c.table("orders").update(p[0]).eq("id", oid).execute(),
            [updates],
        )
    except Exception as exc:
        logger.warning("Order #%s update failed: %s", oid, exc)


def _normalize_order_status_label(row: dict[str, Any]) -> str:
    raw_status = str(row.get("status") or "").strip()
    pay_status = str(row.get("payment_status") or "").strip()
    pay_low = pay_status.lower()
    st_low = raw_status.lower()

    # Preserve fulfillment progression states set by Admin
    for milestone in ("Delivered", "Shipped", "Packed", "Processing"):
        if st_low == milestone.lower() or pay_low == milestone.lower():
            return milestone

    if st_low in ("cancelled", "canceled") or pay_low in ("cancelled", "canceled"):
        return "Cancelled"
    if st_low in ("pending_payment", "pending payment") or pay_low in ("pending", "pending_payment"):
        return "Pending Payment"
    if pay_low in ("paid", "cod_confirmed", "confirmed") or st_low.startswith("confirmed"):
        return "Confirmed"
    return raw_status or "Confirmed"


def _normalize_payment_status_value(row: dict[str, Any]) -> str:
    pay_st = str(row.get("payment_status") or "").strip().lower()
    method = str(row.get("payment_method") or "COD").strip().upper()
    if pay_st in ("paid", "pending", "pending_payment", "cancelled", "canceled", "cod_confirmed"):
        return "cancelled" if pay_st == "canceled" else pay_st
    # Handle legacy rows where admin overwrote payment_status with shipping milestone
    if method == "STRIPE":
        return "paid"
    return "cod_confirmed"


def _is_order_visible_in_customer_history(order_dict: dict[str, Any]) -> bool:
    """Hide unpaid abandoned Stripe drafts & cancelled drafts from default Order Tracking."""
    pay_st = str(order_dict.get("payment_status") or "").strip().lower()
    st = str(order_dict.get("status") or "").strip().lower()
    if pay_st in ("pending", "pending_payment", "cancelled", "canceled", "failed", "expired"):
        return False
    if st in ("pending_payment", "pending payment", "cancelled", "canceled"):
        return False
    return True


def _serialize_db_order_with_items(
    row: dict[str, Any],
    raw_items: list[dict[str, Any]],
    mem_match: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    mem = mem_match or {}
    oid = int(row.get("id") or row.get("order_id") or mem.get("order_id") or 0)
    serialized_items: list[dict[str, Any]] = []
    for raw_item in raw_items:
        pid = int(raw_item.get("product_id") or 0)
        prod = fetch_product_by_id_https(pid)
        raw_addons = raw_item.get("selected_addons")
        if isinstance(raw_addons, str) and raw_addons.strip().startswith("["):
            try:
                parsed_addons = json.loads(raw_addons)
            except Exception:
                parsed_addons = []
        elif isinstance(raw_addons, list):
            parsed_addons = raw_addons
        else:
            parsed_addons = []

        serialized_items.append(
            {
                "product_id": pid,
                "product_name": (
                    raw_item.get("product_name")
                    or (prod.get("name") if prod else None)
                    or f"Product #{pid}"
                ),
                "image_url": (
                    raw_item.get("image_url")
                    or (prod.get("image_url") if prod else "")
                    or ""
                ),
                "quantity": int(raw_item.get("quantity") or 1),
                "unit_price": float(raw_item.get("unit_price") or 0.0),
                "selected_variant": raw_item.get("selected_variant"),
                "selected_addons": parsed_addons,
                "pricing_mode": raw_item.get("pricing_mode") or "B2C",
                "fulfillment_type": raw_item.get("fulfillment_type") or "IN_HOUSE",
                "dispatch_status": raw_item.get("dispatch_status") or "QUEUED_FOR_PACKING",
                "tracking_number": raw_item.get("tracking_number") or f"LOCAL-PK-{pid}-001",
            }
        )

    final_items = serialized_items if serialized_items else list(mem.get("items") or [])
    merged_source = {**mem, **row}
    if mem.get("status") and not row.get("status"):
        merged_source["status"] = mem["status"]
    if mem.get("payment_method") and not row.get("payment_method"):
        merged_source["payment_method"] = mem["payment_method"]
    if mem.get("payment_status") and not row.get("payment_status"):
        merged_source["payment_status"] = mem["payment_status"]

    raw_pay_st = str(row.get("payment_status") or mem.get("payment_status") or "").strip().lower()
    raw_method = str(row.get("payment_method") or "").strip().upper()
    mem_method = str(mem.get("payment_method") or "").strip().upper()
    has_stripe_clues = bool(
        row.get("stripe_session_id")
        or mem.get("stripe_session_id")
        or raw_pay_st in ("paid", "pending", "pending_payment")
        or raw_method == "STRIPE"
        or mem_method == "STRIPE"
    )
    pay_method = "STRIPE" if has_stripe_clues else (raw_method or mem_method or "COD")
    merged_source["payment_method"] = pay_method

    return {
        "id": oid,
        "order_id": oid,
        "order_number": row.get("order_number") or mem.get("order_number") or f"ORD-{oid}",
        "user_id": row.get("user_id") or mem.get("user_id"),
        "customer_name": row.get("customer_name") or mem.get("customer_name") or "Customer",
        "customer_email": str(row.get("customer_email") or mem.get("customer_email") or "").strip().lower(),
        "shipping_address": row.get("shipping_address") or mem.get("shipping_address") or "",
        "city": row.get("city") or mem.get("city") or "",
        "state_province": row.get("state_province") or mem.get("state_province") or "Punjab",
        "country": row.get("country") or mem.get("country") or "Pakistan",
        "postal_code": row.get("postal_code") or mem.get("postal_code") or "",
        "subtotal_amount": float(
            row.get("subtotal_amount")
            or mem.get("subtotal_amount")
            or row.get("total_amount")
            or 0.0
        ),
        "discount_amount": float(
            row.get("discount_amount") or mem.get("discount_amount") or 0.0
        ),
        "tax_amount": float(row.get("tax_amount") or mem.get("tax_amount") or 0.0),
        "promo_code": row.get("promo_code") or mem.get("promo_code"),
        "currency_code": row.get("currency_code") or mem.get("currency_code") or "USD",
        "total_amount": float(row.get("total_amount") or mem.get("total_amount") or 0.0),
        "payment_method": pay_method,
        "payment_status": _normalize_payment_status_value(merged_source),
        "status": _normalize_order_status_label(merged_source),
        "stripe_session_id": row.get("stripe_session_id") or mem.get("stripe_session_id"),
        "stripe_payment_intent_id": row.get("stripe_payment_intent_id") or mem.get("stripe_payment_intent_id"),
        "stock_deducted": bool(
            row.get("stock_deducted")
            if row.get("stock_deducted") is not None
            else mem.get("stock_deducted", pay_method == "COD")
        ),
        "email_sent": bool(row.get("email_sent") or mem.get("email_sent", False)),
        "paid_at": row.get("paid_at") or mem.get("paid_at"),
        "fulfilled_at": row.get("fulfilled_at") or mem.get("fulfilled_at"),
        "created_at": str(
            row.get("created_at") or mem.get("created_at") or datetime.now(timezone.utc).isoformat()
        ),
        "items": final_items,
    }


def get_order_record(order_id: int) -> Optional[dict[str, Any]]:
    """Retrieve an order record from Supabase HTTPS REST merged with in-memory state."""
    mem_copy: Optional[dict[str, Any]] = None
    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if int(o.get("order_id") or o.get("id") or 0) == int(order_id):
                mem_copy = dict(o)
                break

    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("orders").select("*").eq("id", int(order_id)).limit(1).execute()
        )
        rows = res.data or []
        if rows:
            row = rows[0]
            items_res = execute_supabase_with_retry(
                lambda c: c.table("order_items").select("*").eq("order_id", int(order_id)).execute()
            )
            raw_items = [r for r in (items_res.data or []) if isinstance(r, dict)]
            return _serialize_db_order_with_items(row, raw_items, mem_copy)
    except Exception:
        pass

    return mem_copy


def find_order_id_by_stripe_session_sync(session_id: str) -> Optional[int]:
    clean_sid = (session_id or "").strip()
    if not clean_sid:
        return None
    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if str(o.get("stripe_session_id") or "").strip() == clean_sid:
                return int(o.get("order_id") or o.get("id") or 0)
    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("orders")
            .select("id")
            .eq("stripe_session_id", clean_sid)
            .order("id", desc=True)
            .limit(1)
            .execute()
        )
        rows = res.data or []
        if rows and rows[0].get("id"):
            return int(rows[0]["id"])
    except Exception:
        pass
    return None


def attach_stripe_session_to_order_sync(
    order_id: int,
    session_id: str,
    payment_intent_id: Optional[str] = None,
) -> None:
    """Persist `stripe_session_id` onto the `pending_payment` order before redirect."""
    clean_sid = (session_id or "").strip()
    if not clean_sid:
        return
    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if int(o.get("order_id") or o.get("id") or 0) == int(order_id):
                o["stripe_session_id"] = clean_sid
                if payment_intent_id:
                    o["stripe_payment_intent_id"] = payment_intent_id
                break
    updates: dict[str, Any] = {
        "stripe_session_id": clean_sid,
        "payment_method": "STRIPE",
    }
    if payment_intent_id:
        updates["stripe_payment_intent_id"] = payment_intent_id
    _safe_update_order_row_sync(int(order_id), updates)


def cancel_pending_stripe_order_sync(order_id: int) -> Optional[dict[str, Any]]:
    """Mark an unpaid `pending_payment` Stripe draft as `cancelled` WITHOUT clearing the cart."""
    rec = get_order_record(int(order_id))
    if rec is None:
        return None
    pay_st = str(rec.get("payment_status") or "").strip().lower()
    if pay_st in ("paid", "cod_confirmed"):
        # Never cancel an already paid/confirmed order!
        return rec

    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if int(o.get("order_id") or o.get("id") or 0) == int(order_id):
                o["payment_status"] = "cancelled"
                o["status"] = "Cancelled"
                break

    _safe_update_order_row_sync(
        int(order_id),
        {
            "status": "cancelled",
            "payment_status": "cancelled",
        },
    )
    return get_order_record(int(order_id))


def _fulfill_paid_order_core_sync(
    *,
    order_id: int,
    session_id: str,
    payment_intent_id: Optional[str] = None,
    buyer_user_id: Optional[int] = None,
) -> tuple[Optional[dict[str, Any]], bool, bool]:
    """Thread-safe atomic core of `fulfill_stripe_session`.

    Returns `(order_record, was_already_fulfilled, skip_email)`.
    """
    clean_sid = str(session_id or "").strip()
    oid = int(order_id)

    with _FULFILLMENT_LOCK:
        rec = get_order_record(oid)
        if rec is None:
            return None, False, True

        already_in_lru = _FULFILLED_ORDER_IDS.contains(oid) or (
            bool(clean_sid) and _FULFILLED_SESSION_IDS.contains(clean_sid)
        )
        already_paid_db = (
            str(rec.get("payment_status") or "").strip().lower() == "paid"
            and bool(rec.get("stock_deducted", True))
        )
        already_emailed = bool(rec.get("email_sent"))

        if already_in_lru or (already_paid_db and already_emailed) or bool(rec.get("fulfilled_at")):
            _FULFILLED_ORDER_IDS.set(oid, True)
            if clean_sid:
                _FULFILLED_SESSION_IDS.set(clean_sid, True)
            # Idempotent guarantee: ensure Supabase cart_items is empty even on replay!
            clear_user_cart_everywhere_sync(user_id=rec.get("user_id") or buyer_user_id)
            return rec, True, True

        _FULFILLED_ORDER_IDS.set(oid, True)
        if clean_sid:
            _FULFILLED_SESSION_IDS.set(clean_sid, True)

    client = get_supabase_client()
    now_iso = datetime.now(timezone.utc).isoformat()

    # 1. Atomically decrement stock ONCE
    if not rec.get("stock_deducted"):
        for item in rec.get("items") or []:
            pid = int(item.get("product_id") or 0)
            qty = int(item.get("quantity") or 1)
            if pid > 0 and qty > 0:
                decrement_stock_atomic(client, pid, qty)
        invalidate_supabase_rest_cache()

    # 2. Clear buyer's server-synced Supabase `cart_items`!
    clear_user_cart_everywhere_sync(user_id=rec.get("user_id") or buyer_user_id)

    # 3. Mark order `Confirmed` + `paid` in memory and Supabase
    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if int(o.get("order_id") or o.get("id") or 0) == oid:
                o["payment_method"] = "STRIPE"
                o["payment_status"] = "paid"
                o["status"] = "Confirmed"
                o["stripe_session_id"] = clean_sid or o.get("stripe_session_id")
                if payment_intent_id:
                    o["stripe_payment_intent_id"] = payment_intent_id
                o["stock_deducted"] = True
                o["email_sent"] = True
                o["paid_at"] = now_iso
                o["fulfilled_at"] = now_iso
                for it in o.get("items") or []:
                    if it.get("dispatch_status") in (None, "", "PENDING_PAYMENT"):
                        it["dispatch_status"] = "QUEUED_FOR_PACKING"
                break

    _safe_update_order_row_sync(
        oid,
        {
            "status": "Confirmed",
            "payment_method": "STRIPE",
            "payment_status": "paid",
            "stripe_session_id": clean_sid or rec.get("stripe_session_id"),
            "stripe_payment_intent_id": payment_intent_id,
            "stock_deducted": True,
            "email_sent": True,
            "paid_at": now_iso,
            "fulfilled_at": now_iso,
        },
    )

    updated = get_order_record(oid) or {
        **rec,
        "status": "Confirmed",
        "payment_method": "STRIPE",
        "payment_status": "paid",
        "stripe_session_id": clean_sid,
        "stock_deducted": True,
        "email_sent": True,
        "paid_at": now_iso,
        "fulfilled_at": now_iso,
    }
    return updated, False, already_emailed


async def fulfill_stripe_session(
    session_id: str,
    order_id: Optional[int] = None,
    session_obj: Any = None,
    background_tasks: Optional[BackgroundTasks] = None,
) -> dict[str, Any]:
    """Single Authoritative Idempotent Stripe Fulfillment Engine.

    Invoked by ALL THREE trigger paths:
      1) `POST /api/v1/stripe/webhook` (`checkout.session.completed`)
      2) `GET`/`POST /api/v1/stripe/verify-session` (frontend success redirect)
      3) `reconcile_recent_pending_stripe_orders_sync` (self-healing on `/orders/my` & `/cart`)
    """
    import stripe

    clean_sid = str(session_id or "").strip()
    if session_obj is None:
        if not clean_sid:
            raise HTTPException(status_code=400, detail="Missing Stripe session_id.")
        session_obj = await run_in_threadpool(stripe.checkout.Session.retrieve, clean_sid)

    def _field(obj: Any, key: str, default: Any = None) -> Any:
        if isinstance(obj, dict):
            return obj.get(key, default)
        return getattr(obj, key, None) if hasattr(obj, key) else default

    mode = _field(session_obj, "mode", "payment")
    if mode and mode != "payment":
        raise HTTPException(status_code=400, detail="Not a product payment session.")

    pay_status = str(_field(session_obj, "payment_status", "") or "").strip().lower()
    checkout_status = str(_field(session_obj, "status", "") or "").strip().lower()
    is_paid = pay_status in ("paid", "no_payment_required")

    raw_pi = _field(session_obj, "payment_intent")
    payment_intent_id = (
        raw_pi.get("id")
        if isinstance(raw_pi, dict)
        else (str(raw_pi) if raw_pi else None)
    )

    metadata = _field(session_obj, "metadata") or {}
    if not isinstance(metadata, dict):
        try:
            metadata = dict(metadata)
        except Exception:
            metadata = {}

    resolved_oid: Optional[int] = None
    for meta_key in ("order_id", "internal_order_id"):
        if metadata.get(meta_key):
            try:
                resolved_oid = int(metadata[meta_key])
                break
            except (TypeError, ValueError):
                pass
    if resolved_oid is None:
        client_ref = _field(session_obj, "client_reference_id")
        if client_ref and str(client_ref).isdigit():
            resolved_oid = int(client_ref)
    if resolved_oid is None and clean_sid:
        resolved_oid = await run_in_threadpool(find_order_id_by_stripe_session_sync, clean_sid)

    # A caller-supplied order_id may only confirm the session's own order, never redirect it.
    if order_id is not None and resolved_oid is not None and int(order_id) != resolved_oid:
        raise HTTPException(status_code=400, detail="Checkout session does not match this order.")

    if not is_paid:
        existing_rec = (
            await run_in_threadpool(get_order_record, resolved_oid)
            if resolved_oid is not None
            else None
        )
        receipt_tok = (
            generate_order_receipt_token(resolved_oid, str(existing_rec.get("customer_email") or ""))
            if (existing_rec and resolved_oid is not None and existing_rec.get("customer_email"))
            else ""
        )
        return {
            "session_id": clean_sid,
            "order_id": resolved_oid,
            "receipt_token": receipt_tok,
            "payment_status": pay_status or "unpaid",
            "checkout_status": checkout_status or "open",
            "paid": False,
            "already_fulfilled": False,
            "cart_cleared": False,
            "order": existing_rec,
        }

    if resolved_oid is None:
        logger.error("Paid Stripe session %s could not be matched to any order_id.", clean_sid)
        return {
            "session_id": clean_sid,
            "order_id": None,
            "receipt_token": "",
            "payment_status": pay_status,
            "checkout_status": checkout_status or "complete",
            "paid": True,
            "already_fulfilled": False,
            "cart_cleared": False,
            "order": None,
        }

    charged_cents = _field(session_obj, "amount_total")
    if isinstance(charged_cents, int) and pay_status == "paid":
        owed = await run_in_threadpool(get_order_record, resolved_oid)
        owed_cents = int(round(float((owed or {}).get("total_amount") or 0.0) * 100))
        if owed_cents and charged_cents + 1 < owed_cents:
            logger.error("Stripe session %s paid less than order #%s total.", clean_sid, resolved_oid)
            raise HTTPException(status_code=400, detail="Payment amount does not cover this order.")

    meta_uid = str(metadata.get("user_id") or "")
    record, already_fulfilled, skip_email = await asyncio.to_thread(
        _fulfill_paid_order_core_sync,
        order_id=resolved_oid,
        session_id=clean_sid,
        payment_intent_id=payment_intent_id,
        buyer_user_id=int(meta_uid) if meta_uid.isdigit() else None,
    )

    if record is not None:
        clean_email = str(record.get("customer_email") or "").strip().lower()
        if clean_email and not skip_email:
            if background_tasks is not None:
                background_tasks.add_task(send_order_confirmation, clean_email, str(resolved_oid))
                background_tasks.add_task(
                    send_push_notification,
                    clean_email,
                    "Payment Verified & Order Confirmed!",
                    f"Stripe payment received for Order #{resolved_oid}. Your items are queued for dispatch.",
                )
            else:
                try:
                    await send_order_confirmation(clean_email, str(resolved_oid))
                except Exception:
                    pass
                try:
                    await send_push_notification(
                        clean_email,
                        "Payment Verified & Order Confirmed!",
                        f"Stripe payment received for Order #{resolved_oid}. Your items are queued for dispatch.",
                    )
                except Exception:
                    pass

    receipt_token = (
        generate_order_receipt_token(resolved_oid, str(record.get("customer_email") or ""))
        if (record and record.get("customer_email"))
        else ""
    )
    return {
        "session_id": clean_sid,
        "order_id": resolved_oid,
        "receipt_token": receipt_token,
        "payment_status": "paid",
        "checkout_status": checkout_status or "complete",
        "paid": True,
        "already_fulfilled": already_fulfilled,
        "cart_cleared": record is not None,
        "order": record,
    }


def reconcile_recent_pending_stripe_orders_sync(
    user_id: Optional[int] = None,
    user_email: Optional[str] = None,
) -> int:
    """Self-Healing Trigger Path #3:

    Automatically checks recent `pending_payment` Stripe orders for this customer;
    if Stripe reports `paid`, fulfills the order and clears `cart_items` on the spot!
    """
    import stripe

    if not getattr(stripe, "api_key", None):
        return 0

    clean_email = (user_email or "").strip().lower()
    candidates: dict[int, str] = {}

    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            oid = int(o.get("order_id") or o.get("id") or 0)
            sid = str(o.get("stripe_session_id") or "").strip()
            pay_st = str(o.get("payment_status") or "").strip().lower()
            if not oid or not sid or pay_st not in ("pending", "pending_payment", "unpaid"):
                continue
            matches_user = (
                user_id is not None and o.get("user_id") is not None and int(o["user_id"]) == int(user_id)
            ) or (clean_email and str(o.get("customer_email") or "").strip().lower() == clean_email)
            if matches_user:
                candidates[oid] = sid

    if clean_email:
        try:
            res = execute_supabase_with_retry(
                lambda c: c.table("orders")
                .select("id,customer_email,payment_status,stripe_session_id")
                .ilike("customer_email", escape_like(clean_email))
                .order("id", desc=True)
                .limit(10)
                .execute()
            )
            for row in res.data or []:
                if not same_email(row.get("customer_email"), clean_email):
                    continue
                oid = int(row.get("id") or 0)
                sid = str(row.get("stripe_session_id") or "").strip()
                pay_st = str(row.get("payment_status") or "").strip().lower()
                if oid and sid and pay_st in ("pending", "pending_payment", "unpaid"):
                    candidates.setdefault(oid, sid)
        except Exception:
            pass

    reconciled_count = 0
    for oid, sid in list(candidates.items())[:5]:
        try:
            sess = stripe.checkout.Session.retrieve(sid)
            p_status = getattr(sess, "payment_status", None) or (
                sess.get("payment_status") if isinstance(sess, dict) else ""
            )
            if str(p_status or "").lower() in ("paid", "no_payment_required"):
                raw_pi = getattr(sess, "payment_intent", None) or (
                    sess.get("payment_intent") if isinstance(sess, dict) else None
                )
                pi_id = raw_pi.get("id") if isinstance(raw_pi, dict) else (str(raw_pi) if raw_pi else None)
                rec, _, _ = _fulfill_paid_order_core_sync(
                    order_id=oid,
                    session_id=sid,
                    payment_intent_id=pi_id,
                    buyer_user_id=user_id,
                )
                if rec is not None:
                    reconciled_count += 1
        except Exception as exc:
            logger.debug("Pending Stripe order #%s reconcile skipped: %s", oid, exc)
    return reconciled_count


async def finalize_paid_stripe_order(
    order_id: int,
    session_id: str,
    background_tasks: Optional[BackgroundTasks] = None,
) -> Optional[dict[str, Any]]:
    """Backward-compatible wrapper delegating directly to the idempotent fulfillment core."""
    result = await fulfill_stripe_session(
        session_id=session_id,
        order_id=order_id,
        session_obj={
            "id": session_id,
            "mode": "payment",
            "payment_status": "paid",
            "status": "complete",
            "metadata": {"order_id": str(order_id), "internal_order_id": str(order_id)},
        },
        background_tasks=background_tasks,
    )
    return result.get("order")


def _execute_checkout_sync(
    payload: CheckoutRequest,
    clean_email: str,
    idempotency_key: Optional[str] = None,
    user_id: Optional[int] = None,
) -> tuple[dict[str, Any], bool, int]:
    """Threadpool worker performing authoritative pricing, atomic stock deduction & DB insert."""
    global _MEM_ORDER_SEQ

    clean_idem = (idempotency_key or "").strip()[:128] or None
    cache_key = (
        _checkout_cache_key(payload, clean_email, clean_idem, user_id) if clean_idem else None
    )
    if cache_key:
        cached = _ORDER_IDEMPOTENCY_CACHE.get(cache_key)
        if cached is not None:
            return dict(cached), True, int(cached["order_id"])

    # Guest orders are never linked to an account from a typed email address.
    resolved_user_id = int(user_id) if (user_id is not None and int(user_id) > 0) else None

    wants_express = any(
        "express" in str(addon).lower() for item in payload.items for addon in (item.selected_addons or [])
    )
    pricing = calculate_server_order_pricing(
        payload.items,
        promo_code=payload.promo_code,
        waived_addons=("express_handling",) if wants_express and is_pro_member(resolved_user_id) else (),
    )
    subtotal_amount: float = pricing["subtotal"]
    discount: float = pricing["discount"]
    applied_promo_code: Optional[str] = pricing["applied_promo_code"]
    tax: float = pricing["tax"]
    final_total: float = pricing["total"]

    fulfillment_summary: dict[str, Any] = {
        "in_house_items": [],
        "dropship_dispatched": [],
    }
    prepared_items: list[dict[str, Any]] = []
    deducted_lines: list[tuple[int, int]] = []

    client = get_supabase_client()
    is_stripe_pending = (payload.payment_method or "COD").strip().upper() == "STRIPE"

    for line in pricing["lines"]:
        prod_dict = line["product"]
        cart_item: CartItem = line["cart_item"]
        effective_unit_price: float = line["unit_price"]
        avail_stock: int = line["available_stock"]

        if not is_stripe_pending:
            ok = decrement_stock_atomic(
                client,
                cart_item.product_id,
                cart_item.quantity,
                known_available=avail_stock,
            )
            if not ok:
                for prev_pid, prev_qty in deducted_lines:
                    increment_stock_atomic(client, prev_pid, prev_qty)
                invalidate_supabase_rest_cache()
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {prod_dict.get('name')}.",
                )
            deducted_lines.append((cart_item.product_id, cart_item.quantity))

        f_type = str(prod_dict.get("fulfillment_type") or "IN_HOUSE")
        tracking = f"LOCAL-PK-{cart_item.product_id}-001"
        dispatch_status = (
            "PENDING_PAYMENT" if is_stripe_pending else "QUEUED_FOR_PACKING"
        )

        if f_type == "DROPSHIP" and not is_stripe_pending:
            tracking = f"DS-{cart_item.product_id}-902"
            dispatch_status = "DISPATCHED"
            fulfillment_summary["dropship_dispatched"].append(
                {"product": prod_dict.get("name"), "tracking": tracking}
            )
        else:
            fulfillment_summary["in_house_items"].append(prod_dict.get("name"))

        prepared_items.append(
            {
                "product_id": cart_item.product_id,
                "product_name": prod_dict.get("name") or f"Product #{cart_item.product_id}",
                "image_url": prod_dict.get("image_url") or "",
                "quantity": cart_item.quantity,
                "unit_price": round(effective_unit_price, 2),
                "selected_variant": (cart_item.selected_variant or "").strip() or None,
                "selected_addons": cart_item.selected_addons or [],
                "pricing_mode": (
                    "B2B"
                    if cart_item.quantity >= 10
                    else (cart_item.pricing_mode or "B2C").strip()
                ),
                "fulfillment_type": f_type,
                "dispatch_status": dispatch_status,
                "tracking_number": tracking,
            }
        )

    invalidate_supabase_rest_cache()
    now_iso = datetime.now(timezone.utc).isoformat()
    initial_status = "Pending Payment" if is_stripe_pending else "Confirmed"
    initial_pay_status = "pending" if is_stripe_pending else "cod_confirmed"

    base_order_payload: dict[str, Any] = {
        "customer_name": payload.customer_name.strip(),
        "customer_email": clean_email,
        "shipping_address": payload.shipping_address.strip(),
        "city": payload.city.strip(),
        "state_province": (payload.state_province or "Punjab").strip(),
        "country": (payload.country or "Pakistan").strip(),
        "postal_code": payload.postal_code.strip(),
        "total_amount": final_total,
    }
    extended_order_payload: dict[str, Any] = {
        **base_order_payload,
        "user_id": resolved_user_id,
        "user_email": clean_email,
        "status": initial_status,
        "payment_method": "STRIPE" if is_stripe_pending else "COD",
        "payment_status": initial_pay_status,
        "subtotal_amount": round(subtotal_amount, 2),
        "discount_amount": discount,
        "tax_amount": tax,
        "promo_code": applied_promo_code,
        "currency_code": (payload.currency_code or "USD").strip().upper(),
        "stock_deducted": not is_stripe_pending,
        "email_sent": not is_stripe_pending,
        "fulfilled_at": None if is_stripe_pending else now_iso,
        "idempotency_key": clean_idem,
    }
    extended_order_payload = {k: v for k, v in extended_order_payload.items() if v is not None}

    created_order_id: int | None = None
    try:
        order_res = write_dropping_unknown_columns(
            lambda c, p: c.table("orders").insert(p[0]).execute(),
            [extended_order_payload],
        )
        if order_res.data:
            created_order_id = int(order_res.data[0]["id"])
    except Exception as exc:
        logger.error("Order insert failed: %s", exc)

    if created_order_id is not None and prepared_items:
        try:
            write_dropping_unknown_columns(
                lambda c, p: c.table("order_items").insert(p).execute(),
                [{"order_id": created_order_id, **p_item} for p_item in prepared_items],
            )
        except Exception as exc:
            logger.error("Line items for order #%s were not saved: %s", created_order_id, exc)

    order_mem_record = {
        "id": created_order_id or 0,
        "order_id": created_order_id or 0,
        "order_number": f"ORD-{created_order_id or 0}",
        "user_id": resolved_user_id,
        "customer_name": payload.customer_name.strip(),
        "customer_email": clean_email,
        "shipping_address": payload.shipping_address.strip(),
        "city": payload.city.strip(),
        "state_province": (payload.state_province or "Punjab").strip(),
        "country": (payload.country or "Pakistan").strip(),
        "postal_code": payload.postal_code.strip(),
        "subtotal_amount": round(subtotal_amount, 2),
        "discount_amount": discount,
        "tax_amount": tax,
        "promo_code": applied_promo_code,
        "currency_code": (payload.currency_code or "USD").strip().upper(),
        "total_amount": final_total,
        "payment_method": "STRIPE" if is_stripe_pending else "COD",
        "payment_status": initial_pay_status,
        "status": initial_status,
        "stock_deducted": not is_stripe_pending,
        "email_sent": not is_stripe_pending,
        "fulfilled_at": None if is_stripe_pending else now_iso,
        "created_at": now_iso,
        "items": prepared_items,
    }

    with _MEM_ORDERS_LOCK:
        if created_order_id is None:
            _MEM_ORDER_SEQ += 1
            created_order_id = _MEM_ORDER_SEQ
        order_mem_record["id"] = created_order_id
        order_mem_record["order_id"] = created_order_id
        order_mem_record["order_number"] = f"ORD-{created_order_id}"
        _MEM_ORDERS.appendleft(order_mem_record)

    # COD parity: clear Supabase `cart_items` immediately on confirmed COD checkout!
    if not is_stripe_pending:
        clear_user_cart_everywhere_sync(
            user_id=resolved_user_id,
            user_email=clean_email,
        )

    receipt_token = generate_order_receipt_token(created_order_id, clean_email)
    response_body = {
        "status": "pending_payment" if is_stripe_pending else "success",
        "order_id": created_order_id,
        "order_number": f"ORD-{created_order_id}",
        "receipt_token": receipt_token,
        "payment_method": "STRIPE" if is_stripe_pending else "COD",
        "payment_status": initial_pay_status,
        "subtotal_amount": round(subtotal_amount, 2),
        "discount_amount": discount,
        "tax_amount": tax,
        "total_charged": final_total,
        "promo_code": applied_promo_code,
        "cart_cleared": not is_stripe_pending,
        "fulfillment_routing": fulfillment_summary,
        "order": dict(order_mem_record),
    }
    if cache_key:
        _ORDER_IDEMPOTENCY_CACHE.set(cache_key, dict(response_body))
    return response_body, False, created_order_id


@router.post("/api/orders/checkout")
async def process_checkout(
    payload: CheckoutRequest,
    background_tasks: BackgroundTasks,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key", max_length=128),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Non-blocking, oversell-proof order checkout supporting `Idempotency-Key` headers.
    """
    if not payload.items:
        raise HTTPException(status_code=400, detail="Cart cannot be empty")

    clean_email = payload.customer_email.strip().lower()
    if "@" not in clean_email:
        raise HTTPException(
            status_code=422, detail="Enter a valid customer email address."
        )

    auth_uid = current_user.id if current_user is not None else None
    clean_idem = (idempotency_key or "").strip()[:128] or None
    if clean_idem:
        cache_key = _checkout_cache_key(payload, clean_email, clean_idem, auth_uid)
        cached = _ORDER_IDEMPOTENCY_CACHE.get(cache_key)
        if cached is not None:
            resp = dict(cached)
            resp["idempotent_replay"] = True
            return resp
        response_body, was_replay, created_order_id = await _ORDER_IDEMPOTENCY_FLIGHT.get_or_load_sync(
            f"idem:{cache_key}",
            lambda: _execute_checkout_sync(payload, clean_email, clean_idem, auth_uid),
            ttl=86400.0,
        )
    else:
        response_body, was_replay, created_order_id = await asyncio.to_thread(
            _execute_checkout_sync,
            payload,
            clean_email,
            None,
            auth_uid,
        )

    is_stripe_pending = (payload.payment_method or "COD").strip().upper() == "STRIPE"
    if not is_stripe_pending and not was_replay:
        background_tasks.add_task(
            send_order_confirmation,
            clean_email,
            str(created_order_id),
        )
        background_tasks.add_task(
            send_push_notification,
            clean_email,
            "Order Confirmed (COD)!",
            f"Your Cash-on-Delivery order #{created_order_id} is confirmed and being processed.",
        )

    return response_body


def _query_customer_orders_sync(
    *,
    clean_email: str,
    user_id: Optional[int] = None,
    include_drafts: bool = False,
) -> list[dict[str, Any]]:
    """Shared self-healing customer order query matching by `user_id` OR `LOWER(customer_email)`."""
    # Trigger Path #3: Reconcile any recently paid pending Stripe sessions first!
    reconcile_recent_pending_stripe_orders_sync(user_id=user_id, user_email=clean_email)

    with _MEM_ORDERS_LOCK:
        mem_by_id: dict[int, dict[str, Any]] = {}
        for o in _MEM_ORDERS:
            oid = int(o.get("order_id") or o.get("id") or 0)
            if not oid:
                continue
            matches = (
                user_id is not None and o.get("user_id") is not None and int(o["user_id"]) == int(user_id)
            ) or (clean_email and str(o.get("customer_email") or "").strip().lower() == clean_email)
            if matches:
                mem_by_id[oid] = dict(o)

    db_rows_by_id: dict[int, dict[str, Any]] = {}
    try:
        if clean_email:
            email_res = execute_supabase_with_retry(
                lambda c: c.table("orders")
                .select("*")
                .ilike("customer_email", escape_like(clean_email))
                .order("id", desc=True)
                .limit(50)
                .execute()
            )
            for r in email_res.data or []:
                if isinstance(r, dict) and r.get("id") and same_email(r.get("customer_email"), clean_email):
                    db_rows_by_id[int(r["id"])] = r

        if user_id is not None and int(user_id) > 0:
            try:
                uid_res = execute_supabase_with_retry(
                    lambda c: c.table("orders")
                    .select("*")
                    .eq("user_id", int(user_id))
                    .order("id", desc=True)
                    .limit(50)
                    .execute()
                )
                for r in uid_res.data or []:
                    if isinstance(r, dict) and r.get("id"):
                        db_rows_by_id[int(r["id"])] = r
            except Exception:
                pass
    except Exception as exc:
        logger.warning("Order history HTTPS query fallback: %s", exc)

    order_ids = sorted(db_rows_by_id.keys(), reverse=True)
    items_by_order: dict[int, list[dict[str, Any]]] = {}
    if order_ids:
        try:
            items_res = execute_supabase_with_retry(
                lambda c: c.table("order_items")
                .select("*")
                .in_("order_id", order_ids)
                .execute()
            )
            for raw_item in items_res.data or []:
                if isinstance(raw_item, dict) and raw_item.get("order_id"):
                    items_by_order.setdefault(int(raw_item["order_id"]), []).append(raw_item)
        except Exception:
            pass

    result: list[dict[str, Any]] = []
    seen_ids: set[int] = set()
    for oid in order_ids:
        seen_ids.add(oid)
        serialized = _serialize_db_order_with_items(
            db_rows_by_id[oid],
            items_by_order.get(oid, []),
            mem_by_id.get(oid),
        )
        if include_drafts or _is_order_visible_in_customer_history(serialized):
            result.append(serialized)

    for oid, mem_order in sorted(mem_by_id.items(), key=lambda kv: kv[0], reverse=True):
        if oid not in seen_ids:
            serialized_mem = _serialize_db_order_with_items(
                mem_order,
                list(mem_order.get("items") or []),
                mem_order,
            )
            if include_drafts or _is_order_visible_in_customer_history(serialized_mem):
                result.insert(0, serialized_mem)

    result.sort(key=lambda r: int(r.get("order_id") or 0), reverse=True)
    return result


@router.get("/api/v1/orders/my")
@router.get("/api/orders/my")
def get_my_orders(
    include_drafts: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
):
    """Standardized customer Order Tracking endpoint (self-heals pending Stripe sessions)."""
    clean_email = (current_user.email or "").strip().lower()
    orders_list = _query_customer_orders_sync(
        clean_email=clean_email,
        user_id=current_user.id,
        include_drafts=include_drafts,
    )
    return {
        "customer_email": clean_email,
        "user_id": current_user.id,
        "orders": orders_list,
    }


@router.get("/api/orders/history/{customer_email}")
def get_order_history(
    customer_email: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Retrieves past orders, line items (including variants, add-ons, promo discount),
    and tracking/fulfillment status over Supabase HTTPS + in-memory session history.
    """
    clean_email = customer_email.strip().lower()
    if not clean_email:
        return {"customer_email": customer_email, "orders": []}

    is_admin = resolve_user_role(current_user) == "admin"
    caller_email = (current_user.email or "").strip().lower()
    if not is_admin and caller_email != clean_email:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only view your own order history.",
        )

    uid_for_query = current_user.id if caller_email == clean_email else None
    orders_list = _query_customer_orders_sync(
        clean_email=clean_email,
        user_id=uid_for_query,
        include_drafts=False,
    )
    return {"customer_email": clean_email, "orders": orders_list}


@router.get("/api/orders/detail/{order_id}")
@router.get("/api/v1/orders/{order_id}")
def get_single_order_detail(
    order_id: int,
    receipt_token: Optional[str] = Query(default=None, max_length=128),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """
    Anti-IDOR order lookup: requires either an authenticated JWT matching the order's
    customer_email / user_id (or admin role), OR a valid HMAC-SHA256 receipt_token.
    """
    if current_user is None and not (receipt_token and receipt_token.strip()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication or valid receipt token required to view order details.",
        )

    record = get_order_record(order_id)
    if record is None:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")

    order_email = str(record.get("customer_email") or "").strip().lower()
    order_uid = record.get("user_id")
    has_valid_token = verify_order_receipt_token(order_id, order_email, receipt_token)

    if current_user is not None:
        caller_role = resolve_user_role(current_user)
        caller_email = (current_user.email or "").strip().lower()
        same_uid = order_uid is not None and int(order_uid) == int(current_user.id)
        if (
            caller_role == "admin"
            or same_uid
            or (caller_email and caller_email == order_email)
            or has_valid_token
        ):
            return {"order": record}
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view another customer's order.",
        )

    if not has_valid_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired order receipt token.",
        )

    return {"order": record}


def caller_owns_order(
    record: dict[str, Any],
    current_user: Optional[User],
    receipt_token: Optional[str],
) -> bool:
    """Admin, the signed-in buyer, or the holder of this order's HMAC receipt token."""
    order_email = str(record.get("customer_email") or "").strip().lower()
    if current_user is not None:
        if resolve_user_role(current_user) == "admin":
            return True
        order_uid = record.get("user_id")
        if order_uid is not None and int(order_uid) == int(current_user.id):
            return True
        if order_email and same_email(current_user.email, order_email):
            return True
    return verify_order_receipt_token(int(record.get("order_id") or 0), order_email, receipt_token)


class OrderStatusUpdate(BaseModel):
    status: str = Field(..., min_length=2, max_length=64)


@router.get("/api/orders/admin/all")
def list_all_orders_admin(
    current_user: User = Depends(require_role(["admin"])),
):
    with _MEM_ORDERS_LOCK:
        mem_by_id = {
            int(o["order_id"]): dict(o)
            for o in _MEM_ORDERS
            if o.get("order_id")
        }

    out_list: list[dict[str, Any]] = []
    seen: set[int] = set()
    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("orders").select("*").order("id", desc=True).limit(100).execute()
        )
        db_rows = [r for r in (res.data or []) if isinstance(r, dict) and r.get("id")]
        oids = [int(r["id"]) for r in db_rows]
        items_map: dict[int, list[dict[str, Any]]] = {}
        if oids:
            it_res = execute_supabase_with_retry(
                lambda c: c.table("order_items").select("*").in_("order_id", oids).execute()
            )
            for it in it_res.data or []:
                if isinstance(it, dict) and it.get("order_id"):
                    items_map.setdefault(int(it["order_id"]), []).append(it)

        for row in db_rows:
            oid = int(row["id"])
            seen.add(oid)
            serialized = _serialize_db_order_with_items(
                row,
                items_map.get(oid, []),
                mem_by_id.get(oid),
            )
            if _is_order_visible_in_customer_history(serialized):
                out_list.append(serialized)
    except Exception:
        pass

    for oid, mem_ord in sorted(mem_by_id.items(), key=lambda kv: kv[0], reverse=True):
        if oid not in seen and _is_order_visible_in_customer_history(mem_ord):
            out_list.insert(0, mem_ord)
    return {"orders": out_list}


@router.put("/api/orders/admin/{order_id}/status")
@router.patch("/api/v1/admin/orders/{order_id}")
def update_order_status_admin(
    order_id: int,
    payload: OrderStatusUpdate,
    current_user: User = Depends(require_role(["admin"])),
):
    clean_status = payload.status.strip()
    dispatch_map = {
        "confirmed": "QUEUED_FOR_PACKING",
        "processing": "PROCESSING",
        "packed": "PACKED",
        "shipped": "SHIPPED",
        "delivered": "DELIVERED",
        "cancelled": "CANCELLED",
    }
    next_dispatch = dispatch_map.get(clean_status.lower(), clean_status.upper())

    with _MEM_ORDERS_LOCK:
        for o in _MEM_ORDERS:
            if int(o.get("order_id") or o.get("id") or 0) == int(order_id):
                o["status"] = clean_status
                for it in o.get("items") or []:
                    it["dispatch_status"] = next_dispatch
                break

    # Update `orders.status` first; only fall back to `payment_status` if `status` column isn't migrated
    try:
        execute_supabase_with_retry(
            lambda c: c.table("orders").update({"status": clean_status}).eq("id", int(order_id)).execute()
        )
    except Exception:
        try:
            execute_supabase_with_retry(
                lambda c: c.table("orders").update({"payment_status": clean_status}).eq("id", int(order_id)).execute()
            )
        except Exception:
            pass

    # Synchronize `order_items.dispatch_status` so Customer Order Tracking reflects Admin status live!
    try:
        execute_supabase_with_retry(
            lambda c: c.table("order_items")
            .update({"dispatch_status": next_dispatch})
            .eq("order_id", int(order_id))
            .execute()
        )
    except Exception:
        pass

    return {
        "status": "updated",
        "order_id": order_id,
        "new_status": clean_status,
        "dispatch_status": next_dispatch,
    }
