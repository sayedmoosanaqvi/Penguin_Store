"""End-to-End Production Blocker & Order Fulfillment Lifecycle QA Suite.

Verifies all 6 critical production blockers against the FastAPI + Supabase stack:
  1. CORS Preflight `OPTIONS` returns `200 OK` (including `Cache-Control`, `Authorization`,
     `Idempotency-Key`, localhost random ports, GitHub Pages, and `penguinstore.co`).
  2. 50 parallel `asyncio.to_thread` Supabase calls execute over isolated HTTP/1.1 clients
     with ZERO `httpx.ReadError` / `WinError 10035` socket collisions.
  3. Low-RAM Visual Search (`ENABLE_LOCAL_RESNET_ONNX=false`) returns structured matches
     on `/api/search/visual` and `/api/v1/search/visual` and rejects blank noise cleanly.
  4. Admin Create -> `PUT`/`PATCH` Edit -> Permanent `DELETE` removes test products across
     `/api/v1/products/`, `/api/trending/top-10`, `/api/recommendations/for-user`, and
     `/api/premium-3d/catalog`, while strictly protecting Product `#144`.
  5. Full Stripe & COD Order Fulfillment Lifecycle ("One Idempotent Function, Three Trigger
     Paths": Verify-Session + Webhook + Self-Healing Reconciler + Cancel + COD Parity + Cart Clear).
  6. Live Admin Order Status updates sync to Customer Order Tracking without clobbering `payment_status`.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import io
import json
import time
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.security import create_access_token
from app.core.supabase_rest import fetch_live_product_row_https, get_supabase_client
from app.main import app
from app.middleware.security import reset_rate_limiter_for_tests
from app.models import User


def _make_jwt(email: str, *, is_admin: bool = False) -> str:
    role = "admin" if is_admin else "customer"
    return create_access_token(
        data={"sub": email, "is_admin": is_admin, "role": role}
    )


def _find_or_stub_admin_and_customer():
    """Locate real Supabase users for realistic E2E cart/order testing, or build clean stubs."""
    client = get_supabase_client()
    rows = client.table("users").select("id,email,is_admin,role,is_active").limit(20).execute().data or []
    admin_row = next(
        (r for r in rows if r.get("is_admin") or str(r.get("role") or "").lower() == "admin"),
        None,
    )
    cust_row = next(
        (r for r in rows if not (r.get("is_admin") or str(r.get("role") or "").lower() == "admin")),
        None,
    )
    if admin_row is None and rows:
        admin_row = rows[0]
    if cust_row is None and rows:
        cust_row = rows[-1]
    return admin_row, cust_row


@pytest.fixture(autouse=True)
def _clear_rate_limits():
    reset_rate_limiter_for_tests()
    yield
    reset_rate_limiter_for_tests()


# ---------------------------------------------------------------------------
# 1. BLOCKER 1: CORS PREFLIGHT `OPTIONS` -> `200 OK`
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "origin",
    [
        "http://localhost:54321",
        "http://127.0.0.1:61234",
        "https://sayedmoosanaqvi.github.io",
        "https://penguinstore.co",
    ],
)
@pytest.mark.parametrize(
    ("path", "req_method"),
    [
        ("/api/v1/products/", "GET"),
        ("/auth/me", "GET"),
        ("/api/v1/products/144", "PUT"),
        ("/api/v1/products/144", "DELETE"),
        ("/api/search/visual", "POST"),
        ("/api/v1/stripe/verify-session", "POST"),
    ],
)
def test_cors_preflight_options_returns_200_ok(origin: str, path: str, req_method: str):
    with TestClient(app) as tc:
        resp = tc.options(
            path,
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": req_method,
                "Access-Control-Request-Headers": (
                    "authorization,cache-control,content-type,idempotency-key,pragma"
                ),
            },
        )
        assert resp.status_code == 200, (
            f"Preflight failed ({resp.status_code}) for {req_method} {path} from {origin}: {resp.text}"
        )
        assert resp.headers.get("access-control-allow-origin") == origin
        assert resp.headers.get("access-control-allow-credentials") == "true"
        allow_methods = resp.headers.get("access-control-allow-methods", "").upper()
        assert req_method in allow_methods


# ---------------------------------------------------------------------------
# 2. BLOCKER 2: 50 PARALLEL `asyncio.to_thread` SUPABASE QUERIES (`0` WinError 10035)
# ---------------------------------------------------------------------------


def test_50_concurrent_supabase_threadpool_queries_zero_socket_errors():
    async def _run_burst():
        def _worker(idx: int) -> int:
            c = get_supabase_client()
            res = c.table("products").select("id,name").limit(3).execute()
            assert isinstance(res.data, list)
            return idx

        results = await asyncio.gather(
            *[asyncio.to_thread(_worker, i) for i in range(50)]
        )
        assert len(results) == 50

    asyncio.run(_run_burst())


# ---------------------------------------------------------------------------
# 3. BLOCKER 3: HOMEPAGE VISUAL SEARCH (LOW-RAM GROQ VISION + RRF CONTRACT)
# ---------------------------------------------------------------------------


def test_visual_search_low_ram_valid_and_blank_images():
    # 1. Textured product-like image (blue sneaker silhouette on white studio bg)
    img = Image.new("RGB", (320, 320), (255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((60, 120, 260, 220), radius=24, fill=(25, 95, 210), outline=(10, 30, 80), width=4)
    draw.ellipse((85, 140, 155, 195), fill=(240, 245, 255))
    draw.line((70, 210, 250, 210), fill=(220, 220, 220), width=6)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    valid_bytes = buf.getvalue()

    with TestClient(app) as tc:
        for endpoint in ("/api/search/visual", "/api/v1/search/visual"):
            resp = tc.post(
                endpoint,
                files={"file": ("sneaker_photo.jpg", valid_bytes, "image/jpeg")},
            )
            assert resp.status_code == 200, resp.text
            body = resp.json()
            assert isinstance(body.get("matches"), list)
            assert len(body["matches"]) > 0
            assert "confidence_tier" in body
            assert "search_summary" in body
            assert isinstance(body.get("analysis"), dict)
            assert "vision_engine" in body["analysis"]

        # 2. Pure solid white blank image -> rejected cleanly without fake matches
        blank = Image.new("RGB", (200, 200), (250, 250, 250))
        b_buf = io.BytesIO()
        blank.save(b_buf, format="PNG")
        b_resp = tc.post(
            "/api/search/visual",
            files={"file": ("blank.png", b_buf.getvalue(), "image/png")},
        )
        assert b_resp.status_code == 200
        b_json = b_resp.json()
        assert b_json["analysis"]["is_blank_or_noise"] is True
        assert b_json["matches"] == []


# ---------------------------------------------------------------------------
# 4. BLOCKER 4: ADMIN CREATE -> PUT/PATCH EDIT -> PERMANENT DELETE & #144 GUARD
# ---------------------------------------------------------------------------


def test_admin_crud_edit_and_permanent_delete_across_all_feeds():
    admin_row, _ = _find_or_stub_admin_and_customer()
    assert admin_row is not None, "Expected at least one user in Supabase `users` table."

    # Override get_current_user only if needed, or sign real JWT for admin_row
    admin_user = User(
        id=int(admin_row["id"]),
        email=str(admin_row["email"]),
        is_admin=True,
        role="admin",
        is_active=True,
    )
    from app.core.security import get_current_user

    app.dependency_overrides[get_current_user] = lambda: admin_user
    created_id: int | None = None
    try:
        with TestClient(app) as tc:
            # 1. Guard check: Product #144 MUST NOT be deletable
            guard_resp = tc.delete("/api/v1/products/144")
            assert guard_resp.status_code == 403

            # 2. Create temporary test product
            unique_tag = uuid.uuid4().hex[:6]
            create_resp = tc.post(
                "/api/v1/products/",
                json={
                    "name": f"QA Ephemeral Item {unique_tag}",
                    "description": "Temporary automated QA test item.",
                    "price": 79.99,
                    "category": "mens-shirts",
                    "stock": 12,
                    "is_featured": False,
                    "image_url": "https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400",
                },
            )
            assert create_resp.status_code == 201, create_resp.text
            created_id = int(create_resp.json()["id"])

            # 3. Edit via PUT (custom non-hardcoded category + updated price/stock)
            put_resp = tc.put(
                f"/api/v1/products/{created_id}",
                json={
                    "name": f"QA Updated PUT {unique_tag}",
                    "price": 89.50,
                    "category": "Mens Luxury Shirts",
                    "stock": 19,
                },
            )
            assert put_resp.status_code == 200, put_resp.text
            assert put_resp.json()["price"] == 89.50
            assert put_resp.json()["category"] == "Mens Luxury Shirts"
            assert put_resp.json()["stock"] == 19

            # 4. Edit via PATCH
            patch_resp = tc.patch(
                f"/api/v1/products/{created_id}",
                json={"price": 94.25},
            )
            assert patch_resp.status_code == 200, patch_resp.text
            assert patch_resp.json()["price"] == 94.25

            # 5. Delete permanently
            del_resp = tc.delete(f"/api/v1/products/{created_id}")
            assert del_resp.status_code == 200, del_resp.text
            deleted_id = created_id
            created_id = None

            # 6. Verify zero ghost presence across ALL public & AI endpoints
            cat_ids = {int(p["id"]) for p in tc.get("/api/v1/products/").json()}
            assert deleted_id not in cat_ids
            assert 144 in cat_ids

            assert tc.get(f"/api/v1/products/{deleted_id}").status_code == 404

            trend_resp = tc.get("/api/trending/top-10")
            if trend_resp.status_code == 200:
                trend_list = trend_resp.json().get("products") or trend_resp.json().get("trending_products") or []
                assert deleted_id not in {int(p["id"]) for p in trend_list if isinstance(p, dict) and "id" in p}

            rec_resp = tc.get(f"/api/recommendations/for-user/{admin_user.email}")
            if rec_resp.status_code == 200:
                rec_list = rec_resp.json().get("recommendations") or []
                assert deleted_id not in {int(p["id"]) for p in rec_list if isinstance(p, dict) and "id" in p}

            c3d_resp = tc.get("/api/premium-3d/catalog")
            if c3d_resp.status_code == 200:
                c3d_ids = set(c3d_resp.json().get("product_ids") or [])
                assert deleted_id not in c3d_ids
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        if created_id is not None:
            try:
                get_supabase_client().table("products").delete().eq("id", created_id).execute()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# 5 & 6. BLOCKERS 5 & 6: STRIPE + COD FULFILLMENT, CART CLEAR, RECONCILER & ADMIN SYNC
# ---------------------------------------------------------------------------


def test_full_stripe_and_cod_order_fulfillment_lifecycle():
    admin_row, cust_row = _find_or_stub_admin_and_customer()
    assert cust_row is not None and admin_row is not None

    buyer = User(
        id=int(cust_row["id"]),
        email=str(cust_row["email"]).strip().lower(),
        is_admin=False,
        role="customer",
        is_active=True,
    )
    admin = User(
        id=int(admin_row["id"]),
        email=str(admin_row["email"]).strip().lower(),
        is_admin=True,
        role="admin",
        is_active=True,
    )
    buyer_token = _make_jwt(buyer.email, is_admin=False)
    buyer_headers = {"Authorization": f"Bearer {buyer_token}"}

    # Pick an active in-stock product (excluding #144 so we restore stock cleanly)
    sb = get_supabase_client()
    prod_rows = (
        sb.table("products")
        .select("id,name,price,stock,is_active")
        .neq("id", 144)
        .gt("stock", 5)
        .limit(5)
        .execute()
        .data
        or []
    )
    target_prod = next((r for r in prod_rows if r.get("is_active") is not False), prod_rows[0])
    pid = int(target_prod["id"])
    initial_stock = int(target_prod["stock"])
    created_order_ids: list[int] = []

    from app.core.security import get_current_user, get_optional_current_user

    try:
        app.dependency_overrides[get_current_user] = lambda: buyer
        app.dependency_overrides[get_optional_current_user] = lambda: buyer

        with TestClient(app) as tc, patch(
            "app.routers.orders.send_order_confirmation", return_value=None
        ), patch("app.routers.orders.send_push_notification", return_value=None):
            # Step A: Add item to server-synced Supabase cart
            tc.delete("/api/v1/cart/", headers=buyer_headers)
            add_cart = tc.put(
                "/api/v1/cart/sync",
                headers=buyer_headers,
                json={"items": [{"product_id": pid, "quantity": 1, "selected_variant": ""}]},
            )
            assert add_cart.status_code == 200
            assert len(tc.get("/api/v1/cart/", headers=buyer_headers).json()["items"]) == 1

            # Step B: Create STRIPE `pending_payment` order
            idem_1 = f"qa-stripe-{uuid.uuid4().hex[:10]}"
            co_resp = tc.post(
                "/api/orders/checkout",
                headers={**buyer_headers, "Idempotency-Key": idem_1},
                json={
                    "customer_name": "QA Stripe Buyer",
                    "customer_email": buyer.email,
                    "shipping_address": "42 Test Boulevard",
                    "city": "Lahore",
                    "state_province": "Punjab",
                    "country": "Pakistan",
                    "postal_code": "54000",
                    "payment_method": "STRIPE",
                    "items": [{"product_id": pid, "quantity": 1}],
                },
            )
            assert co_resp.status_code == 200, co_resp.text
            stripe_oid = int(co_resp.json()["order_id"])
            created_order_ids.append(stripe_oid)
            assert co_resp.json()["status"] == "pending_payment"
            assert co_resp.json()["cart_cleared"] is False

            # Unpaid draft MUST NOT clear cart yet and MUST NOT appear in Order Tracking yet!
            assert len(tc.get("/api/v1/cart/", headers=buyer_headers).json()["items"]) == 1
            my_before = tc.get("/api/v1/orders/my", headers=buyer_headers).json()["orders"]
            assert stripe_oid not in {int(o["order_id"]) for o in my_before}

            # Attach fake Stripe session ID and simulate BOTH verify-session AND webhook!
            fake_sid = f"cs_test_{uuid.uuid4().hex}"
            from app.routers.orders import attach_stripe_session_to_order_sync

            attach_stripe_session_to_order_sync(stripe_oid, fake_sid, "pi_test_123")

            fake_stripe_session = {
                "id": fake_sid,
                "mode": "payment",
                "payment_status": "paid",
                "status": "complete",
                "payment_intent": "pi_test_123",
                "metadata": {
                    "order_id": str(stripe_oid),
                    "internal_order_id": str(stripe_oid),
                    "user_id": str(buyer.id),
                    "customer_email": buyer.email,
                },
            }

            with patch("stripe.api_key", "sk_test_mock"), patch(
                "stripe.checkout.Session.retrieve", return_value=fake_stripe_session
            ):
                # Trigger 1: Frontend POST /api/v1/stripe/verify-session/{sid}
                v1 = tc.post(
                    f"/api/v1/stripe/verify-session/{fake_sid}?order_id={stripe_oid}",
                    headers=buyer_headers,
                )
                assert v1.status_code == 200, v1.text
                assert v1.json()["paid"] is True
                assert v1.json()["cart_cleared"] is True

                # Trigger 2 (Idempotent Replay): GET /api/v1/stripe/verify-session?session_id=...
                v2 = tc.get(
                    f"/api/v1/stripe/verify-session?session_id={fake_sid}",
                    headers=buyer_headers,
                )
                assert v2.status_code == 200
                assert v2.json()["already_fulfilled"] is True

                # Trigger 2b (Webhook Replay): _fulfill_paid_order
                from app.routers.stripe import _fulfill_paid_order

                assert asyncio.run(_fulfill_paid_order(fake_stripe_session)) is True

            # Verify stock decremented ONCE (not 3x!), cart cleared to 0, and order in /orders/my!
            after_stripe_row = fetch_live_product_row_https(pid)
            assert after_stripe_row is not None
            assert int(after_stripe_row["stock"]) == initial_stock - 1

            cart_after_stripe = tc.get("/api/v1/cart/", headers=buyer_headers).json()
            assert cart_after_stripe["items"] == []

            my_after = tc.get("/api/v1/orders/my", headers=buyer_headers).json()["orders"]
            matched_stripe = next((o for o in my_after if int(o["order_id"]) == stripe_oid), None)
            assert matched_stripe is not None
            assert matched_stripe["payment_status"] == "paid"
            assert matched_stripe["payment_method"] == "STRIPE"
            assert len(matched_stripe["items"]) == 1

            # Step C: Self-Healing Reconciler (Trigger Path #3 — browser closed before verify!)
            tc.put(
                "/api/v1/cart/sync",
                headers=buyer_headers,
                json={"items": [{"product_id": pid, "quantity": 1, "selected_variant": ""}]},
            )
            co_reconcile = tc.post(
                "/api/orders/checkout",
                headers=buyer_headers,
                json={
                    "customer_name": "QA Reconcile Buyer",
                    "customer_email": buyer.email,
                    "shipping_address": "99 Self Heal Ave",
                    "city": "Karachi",
                    "postal_code": "75500",
                    "payment_method": "STRIPE",
                    "items": [{"product_id": pid, "quantity": 1}],
                },
            )
            reconcile_oid = int(co_reconcile.json()["order_id"])
            created_order_ids.append(reconcile_oid)
            reconcile_sid = f"cs_test_heal_{uuid.uuid4().hex}"
            attach_stripe_session_to_order_sync(reconcile_oid, reconcile_sid, "pi_heal_456")

            heal_session_obj = {
                "id": reconcile_sid,
                "mode": "payment",
                "payment_status": "paid",
                "status": "complete",
                "payment_intent": "pi_heal_456",
                "metadata": {"order_id": str(reconcile_oid)},
            }
            with patch("stripe.api_key", "sk_test_mock"), patch(
                "stripe.checkout.Session.retrieve", return_value=heal_session_obj
            ):
                # Customer opens Order Tracking directly WITHOUT calling /verify-session!
                healed_orders = tc.get("/api/v1/orders/my", headers=buyer_headers).json()["orders"]
                assert reconcile_oid in {int(o["order_id"]) for o in healed_orders}
                assert tc.get("/api/v1/cart/", headers=buyer_headers).json()["items"] == []

            # Step D: Stripe Cancel Flow -> marks draft `cancelled` while preserving cart!
            tc.put(
                "/api/v1/cart/sync",
                headers=buyer_headers,
                json={"items": [{"product_id": pid, "quantity": 1, "selected_variant": ""}]},
            )
            co_cancel = tc.post(
                "/api/orders/checkout",
                headers=buyer_headers,
                json={
                    "customer_name": "QA Cancel Buyer",
                    "customer_email": buyer.email,
                    "shipping_address": "10 Cancel St",
                    "city": "Islamabad",
                    "postal_code": "44000",
                    "payment_method": "STRIPE",
                    "items": [{"product_id": pid, "quantity": 1}],
                },
            )
            cancel_oid = int(co_cancel.json()["order_id"])
            created_order_ids.append(cancel_oid)
            cancel_resp = tc.post(f"/api/v1/stripe/cancel-order/{cancel_oid}", headers=buyer_headers)
            assert cancel_resp.status_code == 200
            assert cancel_resp.json()["cart_cleared"] is False
            # Cart MUST still contain the 1 item!
            assert len(tc.get("/api/v1/cart/", headers=buyer_headers).json()["items"]) == 1
            # Cancelled draft MUST NOT pollute Order Tracking!
            assert cancel_oid not in {
                int(o["order_id"])
                for o in tc.get("/api/v1/orders/my", headers=buyer_headers).json()["orders"]
            }

            # Step E: COD Checkout Parity + Admin Order Status Live Sync
            co_cod = tc.post(
                "/api/orders/checkout",
                headers=buyer_headers,
                json={
                    "customer_name": "QA COD Buyer",
                    "customer_email": buyer.email,
                    "shipping_address": "77 COD Lane",
                    "city": "Lahore",
                    "postal_code": "54000",
                    "payment_method": "COD",
                    "items": [{"product_id": pid, "quantity": 1}],
                },
            )
            assert co_cod.status_code == 200
            cod_oid = int(co_cod.json()["order_id"])
            created_order_ids.append(cod_oid)
            assert co_cod.json()["cart_cleared"] is True
            assert tc.get("/api/v1/cart/", headers=buyer_headers).json()["items"] == []

            # Switch to Admin -> update order status to "Shipped" -> verify live in Customer Tracking!
            app.dependency_overrides[get_current_user] = lambda: admin
            upd_st = tc.put(
                f"/api/orders/admin/{stripe_oid}/status",
                json={"status": "Shipped"},
            )
            assert upd_st.status_code == 200

            app.dependency_overrides[get_current_user] = lambda: buyer
            tracked = tc.get("/api/v1/orders/my", headers=buyer_headers).json()["orders"]
            shipped_order = next(o for o in tracked if int(o["order_id"]) == stripe_oid)
            assert shipped_order["status"] == "Shipped"
            assert shipped_order["payment_status"] == "paid"
            assert shipped_order["items"][0]["dispatch_status"] == "SHIPPED"

    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_optional_current_user, None)
        # Clean up test orders, cart, and restore exact initial stock!
        try:
            sb.table("products").update({"stock": initial_stock}).eq("id", pid).execute()
            sb.table("cart_items").delete().eq("user_id", buyer.id).execute()
            if created_order_ids:
                sb.table("order_items").delete().in_("order_id", created_order_ids).execute()
                sb.table("orders").delete().in_("id", created_order_ids).execute()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 7. PHASE 3: B2B MOQ TIER PRICING & WHOLESALE RFQ LIFECYCLE
# ---------------------------------------------------------------------------


def test_b2b_moq_pricing_and_rfq_lifecycle():
    from app.core.security import get_current_user, get_optional_current_user
    from app.routers.orders import (
        CartItem,
        calculate_server_order_pricing,
        compute_authoritative_unit_price,
    )

    sample_prod = {
        "id": 144,
        "name": "B2B Wholesale Reference Product",
        "category": "Electronics",
        "price": 100.0,
        "stock": 500,
        "is_active": True,
    }

    # Exact server-side MOQ discount tiers: 1-9 => 0%, 10-49 => 12% off, 50+ => 22% off
    assert compute_authoritative_unit_price(sample_prod, quantity=1) == 100.0
    assert compute_authoritative_unit_price(sample_prod, quantity=9) == 100.0
    assert compute_authoritative_unit_price(sample_prod, quantity=10) == 88.0
    assert compute_authoritative_unit_price(sample_prod, quantity=49) == 88.0
    assert compute_authoritative_unit_price(sample_prod, quantity=50) == 78.0

    # Variant + MOQ + Add-on calculation verification
    pricing = calculate_server_order_pricing(
        [CartItem(product_id=144, quantity=10, pricing_mode="B2B")],
        promo_code="PENGUIN10",
        product_lookup=lambda _pid: sample_prod,
    )
    assert pricing["subtotal"] == 880.0
    assert pricing["discount"] == 88.0
    assert pricing["tax"] == 39.6
    assert pricing["total"] == 831.6

    # RFQ create -> buyer read -> admin quote/approve lifecycle
    admin_row, cust_row = _find_or_stub_admin_and_customer()
    assert cust_row is not None and admin_row is not None
    buyer = User(
        id=int(cust_row["id"]),
        email=str(cust_row["email"]).strip().lower(),
        is_admin=False,
        role="customer",
        is_active=True,
    )
    admin = User(
        id=int(admin_row["id"]),
        email=str(admin_row["email"]).strip().lower(),
        is_admin=True,
        role="admin",
        is_active=True,
    )

    created_rfq_id: int | None = None
    try:
        app.dependency_overrides[get_current_user] = lambda: buyer
        app.dependency_overrides[get_optional_current_user] = lambda: buyer

        with TestClient(app) as tc:
            create_rfq = tc.post(
                "/api/v1/rfq",
                json={
                    "product_id": 144,
                    "product_name": "QA B2B Bulk Item",
                    "customer_email": buyer.email,
                    "customer_name": "QA B2B Buyer",
                    "company_name": "Penguin Wholesale QA",
                    "quantity": 25,
                    "target_unit_price": 75.0,
                    "customization_notes": "Custom logo packaging QA test",
                },
            )
            assert create_rfq.status_code == 201, create_rfq.text
            created_rfq_id = int(create_rfq.json()["id"])
            assert create_rfq.json()["status"] == "Pending"

            my_rfqs = tc.get("/api/v1/rfq/my")
            assert my_rfqs.status_code == 200
            assert created_rfq_id in {int(r["id"]) for r in my_rfqs.json()["items"]}

            app.dependency_overrides[get_current_user] = lambda: admin
            upd = tc.patch(
                f"/api/v1/admin/rfq/{created_rfq_id}",
                json={
                    "status": "Approved",
                    "admin_quote_price": 78.5,
                    "admin_reply": "Approved wholesale pallet pricing.",
                },
            )
            assert upd.status_code == 200, upd.text
            assert upd.json()["status"] == "Approved"
            assert upd.json()["admin_quote_price"] == 78.5
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_optional_current_user, None)
        if created_rfq_id is not None:
            try:
                get_supabase_client().table("rfq_requests").delete().eq("id", created_rfq_id).execute()
            except Exception:
                pass

