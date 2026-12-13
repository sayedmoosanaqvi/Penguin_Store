"""Revenue & unit-economics aggregation from live Supabase rows. No sample data."""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from app.core.membership import subscription_is_active
from app.core.supabase_rest import execute_supabase_with_retry

logger = logging.getLogger(__name__)

_PAGE = 1000
_MAX_ROWS = 20_000
_UNPAID = {"pending", "pending_payment", "pending payment", "cancelled", "canceled", "failed", "expired", "refunded"}


def _fetch_all(build: Callable[[Any], Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for start in range(0, _MAX_ROWS, _PAGE):
        res = execute_supabase_with_retry(
            lambda c, s=start: build(c).range(s, s + _PAGE - 1).execute()
        )
        batch = res.data or []
        rows.extend(r for r in batch if isinstance(r, dict))
        if len(batch) < _PAGE:
            break
    return rows


def _is_revenue_order(row: dict[str, Any]) -> bool:
    return not any(
        str(row.get(key) or "").strip().lower() in _UNPAID for key in ("payment_status", "status")
    )


def _addon_list(raw: Any) -> list[str]:
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            return []
    return [str(x) for x in raw] if isinstance(raw, list) else []


def _payment_method(row: dict[str, Any]) -> str:
    if row.get("stripe_session_id"):
        return "STRIPE"
    return "STRIPE" if str(row.get("payment_method") or "").upper() == "STRIPE" else "COD"


def _monthly_subscription_price() -> float | None:
    price_id = os.getenv("STRIPE_PREMIUM_PRICE_ID", "").strip()
    if not price_id:
        return None
    try:
        import stripe

        price = stripe.Price.retrieve(price_id)
        amount = price.get("unit_amount") if hasattr(price, "get") else price.unit_amount
        return round(float(amount) / 100.0, 2) if amount else None
    except Exception:
        logger.debug("Stripe price lookup unavailable", exc_info=True)
        return None


def _mcp_calls(since: datetime | None) -> int:
    def _op(client):
        q = client.table("mcp_audit_logs").select("id", count="exact").eq("method", "tools/call")
        if since is not None:
            q = q.gte("created_at", since.isoformat())
        return q.limit(1).execute()

    try:
        return int(execute_supabase_with_retry(_op).count or 0)
    except Exception:
        logger.debug("mcp_audit_logs count unavailable", exc_info=True)
        return 0


def summarize_revenue() -> dict[str, Any]:
    from app.routers.orders import _compute_addons_unit_delta

    unavailable: list[str] = []

    def _safe(name: str, build: Callable[[Any], Any]) -> list[dict[str, Any]]:
        try:
            return _fetch_all(build)
        except Exception:
            logger.warning("Revenue source %s unavailable", name, exc_info=True)
            unavailable.append(name)
            return []

    orders = _safe("orders", lambda c: c.table("orders").select("*").order("id"))
    paid = {int(o["id"]): o for o in orders if o.get("id") and _is_revenue_order(o)}
    items = _safe("order_items", lambda c: c.table("order_items").select("*").order("id"))

    b2c = b2b = addons = 0.0
    for item in items:
        if int(item.get("order_id") or 0) not in paid:
            continue
        qty = int(item.get("quantity") or 0)
        line = float(item.get("unit_price") or 0.0) * qty
        addon_total = min(line, _compute_addons_unit_delta(_addon_list(item.get("selected_addons"))) * qty)
        addons += addon_total
        if str(item.get("pricing_mode") or "").upper() == "B2B" or qty >= 10:
            b2b += line - addon_total
        else:
            b2c += line - addon_total

    gmv = sum(float(o.get("total_amount") or 0.0) for o in paid.values())
    split: dict[str, dict[str, float]] = {
        "STRIPE": {"orders": 0, "revenue": 0.0},
        "COD": {"orders": 0, "revenue": 0.0},
    }
    for order in paid.values():
        bucket = split[_payment_method(order)]
        bucket["orders"] += 1
        bucket["revenue"] += float(order.get("total_amount") or 0.0)

    rfqs = _safe("rfq_requests", lambda c: c.table("rfq_requests").select("*").order("id"))
    pipeline = {s: {"count": 0, "value": 0.0} for s in ("Pending", "Quoted", "Approved", "Rejected")}
    for rfq in rfqs:
        label = str(rfq.get("status") or "Pending").capitalize()
        bucket = pipeline.get(label)
        if bucket is None:
            continue
        unit = float(rfq.get("admin_quote_price") or rfq.get("target_unit_price") or 0.0)
        bucket["count"] += 1
        bucket["value"] += unit * int(rfq.get("quantity") or 0)

    subs = _safe("premium_subscriptions", lambda c: c.table("premium_subscriptions").select("*").order("user_id"))
    active_subs = sum(1 for s in subs if subscription_is_active(s))
    monthly_price = _monthly_subscription_price()

    now = datetime.now(timezone.utc)
    stripe_key = os.getenv("STRIPE_SECRET_KEY", "")

    for bucket in (*split.values(), *pipeline.values()):
        for key in ("revenue", "value"):
            if key in bucket:
                bucket[key] = round(bucket[key], 2)

    return {
        "generated_at": now.isoformat(),
        "currency": "USD",
        "stripe_mode": "live" if stripe_key.startswith("sk_live_") else ("test" if stripe_key else "unconfigured"),
        "gmv": round(gmv, 2),
        "paid_orders": len(paid),
        "average_order_value": round(gmv / len(paid), 2) if paid else 0.0,
        "streams": {
            "b2c_merchandise": round(b2c, 2),
            "b2b_bulk_merchandise": round(b2b, 2),
            "addon_upsells": round(addons, 2),
            "rfq_approved_value": pipeline["Approved"]["value"],
        },
        "payment_split": split,
        "rfq_pipeline": pipeline,
        "subscriptions": {
            "active": active_subs,
            "monthly_price": monthly_price,
            "monthly_recurring_revenue": (
                round(active_subs * monthly_price, 2) if monthly_price is not None else None
            ),
        },
        "mcp_api": {
            "tool_calls_total": _mcp_calls(None),
            "tool_calls_30d": _mcp_calls(now - timedelta(days=30)),
            "tool_calls_24h": _mcp_calls(now - timedelta(hours=24)),
        },
        "unavailable_sources": unavailable,
    }
