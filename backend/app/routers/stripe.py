
import os
import logging
from datetime import datetime, timezone
from urllib.parse import urlparse

import stripe
from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    Header,
    Request,
    HTTPException,
    Depends,
)
from starlette.concurrency import run_in_threadpool
from app.core.concurrency import BoundedLRUDict

_STRIPE_IDEMPOTENCY_CACHE: BoundedLRUDict[dict] = BoundedLRUDict(max_size=512, ttl_seconds=86400)
from typing import Any, List, Optional
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models import (
    Order,
    User,
    PremiumSubscription,
)
from app.security import get_current_user, get_optional_current_user
from app.adapters.supplier_adapter import DummyJSONAdapter

load_dotenv()

logger = logging.getLogger(__name__)

stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

STRIPE_WEBHOOK_SECRET = os.getenv(
    "STRIPE_WEBHOOK_SECRET"
)

STRIPE_PREMIUM_PRICE_ID = os.getenv(
    "STRIPE_PREMIUM_PRICE_ID",
    "",
).strip()

FRONTEND_URL = os.getenv(
    "FRONTEND_URL",
    "http://localhost:8080",
).rstrip("/")

ENVIRONMENT = os.getenv(
    "ENVIRONMENT",
    "development",
).lower()

router = APIRouter(tags=["Stripe Checkout"])


class PaymentRequest(BaseModel):
    currency: str = "usd"
    order_id: Optional[int] = None
    frontend_origin: str | None = None
    # Optional 1-step pre-order creation fields if caller posts cart + shipping directly
    customer_name: Optional[str] = None
    customer_email: Optional[str] = None
    shipping_address: Optional[str] = None
    city: Optional[str] = None
    state_province: Optional[str] = "Punjab"
    country: Optional[str] = "Pakistan"
    postal_code: Optional[str] = None
    promo_code: Optional[str] = None
    items: Optional[List[dict[str, Any]]] = Field(default=None, max_length=50)
    receipt_token: Optional[str] = Field(default=None, max_length=128)


class VerifySessionBody(BaseModel):
    session_id: Optional[str] = None
    order_id: Optional[int] = None


class SubscriptionCheckoutRequest(BaseModel):
    frontend_origin: str | None = None


def require_stripe():
    if not stripe.api_key:
        raise HTTPException(
            status_code=503,
            detail="Stripe is not configured.",
        )

    if (
        ENVIRONMENT != "production"
        and stripe.api_key.startswith("sk_live_")
    ):
        raise HTTPException(
            status_code=503,
            detail=(
                "Live Stripe payments are disabled "
                "in the local environment."
            ),
        )


_OWNED_FRONTEND_HOSTS = frozenset(
    {
        "penguinstore.co",
        "www.penguinstore.co",
        "sayedmoosanaqvi.github.io",
        "penguin-store.github.io",
    }
)


def resolve_frontend_url(origin: str | None) -> str:
    """
    Resolve the safe frontend return base URL for Stripe Checkout redirects.
    Supports:
    - Local Flutter Web development on any localhost / 127.0.0.1 port
    - GitHub Pages subpaths (e.g. https://<user>.github.io/Penguin_Store)
    - Custom production domains matching FRONTEND_URL
    """
    if not origin or not origin.strip():
        return FRONTEND_URL

    cleaned = origin.strip().rstrip("/")
    parsed = urlparse(cleaned)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return FRONTEND_URL

    # Allow any localhost / 127.0.0.1 origin for local Flutter Web testing
    if parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
        return cleaned

    # Only hosts we control: a wildcard *.github.io would leak receipt tokens via success_url
    configured = urlparse(FRONTEND_URL)
    is_allowed_domain = (
        parsed.hostname == configured.hostname
        or parsed.hostname in _OWNED_FRONTEND_HOSTS
    )
    if is_allowed_domain:
        if parsed.path and parsed.path not in ("", "/"):
            return f"{parsed.scheme}://{parsed.netloc}{parsed.path.rstrip('/')}"
        # Only attach configured subpath (e.g. /Penguin_Store) if host is github.io or matches configured host
        if (
            (parsed.hostname and parsed.hostname.endswith(".github.io"))
            or parsed.hostname == configured.hostname
        ) and configured.path and configured.path not in ("", "/"):
            return f"{parsed.scheme}://{parsed.netloc}{configured.path.rstrip('/')}"
        return f"{parsed.scheme}://{parsed.netloc}"

    return FRONTEND_URL


def _stripe_id(value):
    if isinstance(value, str):
        return value

    if isinstance(value, dict):
        return value.get("id")

    return None


def _stripe_datetime(timestamp):
    if timestamp is None:
        return None

    try:
        return datetime.fromtimestamp(
            int(timestamp),
            tz=timezone.utc,
        )
    except (TypeError, ValueError, OverflowError):
        return None


def _subscription_period_and_price(subscription):
    items = (
        (subscription.get("items") or {})
        .get("data") or []
    )

    for item in items:
        price = item.get("price") or {}

        price_id = _stripe_id(price)

        if price_id == STRIPE_PREMIUM_PRICE_ID:
            period_end = (
                item.get("current_period_end")
                or subscription.get("current_period_end")
            )

            return (
                _stripe_datetime(period_end),
                price_id,
            )

    return None, None


def _sync_subscription(db: Session, subscription):
    subscription_id = _stripe_id(
        subscription.get("id")
    )

    customer_id = _stripe_id(
        subscription.get("customer")
    )

    metadata = subscription.get("metadata") or {}
    user_id = metadata.get("penguin_user_id")

    record = None

    if subscription_id:
        record = db.query(PremiumSubscription).filter(
            PremiumSubscription.stripe_subscription_id
            == subscription_id
        ).first()

    if record is None and customer_id:
        record = db.query(PremiumSubscription).filter(
            PremiumSubscription.stripe_customer_id
            == customer_id
        ).first()

    if record is None and user_id:
        try:
            user_id_int = int(user_id)
        except (TypeError, ValueError):
            logger.warning(
                "Invalid subscription user metadata."
            )
            return False

        user = db.get(User, user_id_int)

        if user is None:
            logger.warning(
                "Subscription references unknown user."
            )
            return False

        record = db.query(PremiumSubscription).filter(
            PremiumSubscription.user_id
            == user.id
        ).first()

        if record is None:
            record = PremiumSubscription(
                user_id=user.id,
            )
            db.add(record)

    if record is None:
        logger.warning(
            "No Penguin Store account found "
            "for subscription %s",
            subscription_id,
        )
        return False

    if (
        record.stripe_subscription_id
        and record.stripe_subscription_id
        != subscription_id
        and record.status not in (
            "canceled",
            "incomplete_expired",
            "inactive",
        )
    ):
        logger.warning(
            "Subscription mismatch for user %s",
            record.user_id,
        )
        return False

    period_end, price_id = (
        _subscription_period_and_price(subscription)
    )

    subscription_status = subscription.get(
        "status",
        "inactive",
    )

    if not price_id:
        logger.warning(
            "Subscription %s is not on "
            "the configured Premium price.",
            subscription_id,
        )
        subscription_status = "inactive"

    record.stripe_customer_id = customer_id
    record.stripe_subscription_id = subscription_id
    record.stripe_price_id = price_id
    record.plan_name = "premium"
    record.status = subscription_status
    record.current_period_end = period_end
    record.cancel_at_period_end = bool(
        subscription.get("cancel_at_period_end", False)
    )

    db.commit()

    logger.info(
        "Premium subscription synchronized for user %s",
        record.user_id,
    )

    return True


def _sync_subscription_from_stripe(subscription_id):
    subscription = stripe.Subscription.retrieve(
        subscription_id
    )

    db = SessionLocal()

    try:
        return _sync_subscription(
            db,
            subscription,
        )
    except Exception:
        db.rollback()
        logger.exception(
            "Premium subscription sync failed."
        )
        raise
    finally:
        db.close()


def _ensure_customer(
    user: User,
    db: Session,
) -> str:
    record = db.query(PremiumSubscription).filter(
        PremiumSubscription.user_id == user.id
    ).first()

    if record and record.stripe_customer_id:
        return record.stripe_customer_id

    customer = stripe.Customer.create(
        email=user.email,
        metadata={
            "penguin_user_id": str(user.id),
        },
        idempotency_key=(
            f"penguin-premium-customer-{user.id}"
        ),
    )

    if record is None:
        record = PremiumSubscription(
            user_id=user.id,
            status="inactive",
            plan_name="premium",
        )

        db.add(record)

    record.stripe_customer_id = customer.id

    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception(
            "Unable to save Stripe customer."
        )
        raise HTTPException(
            status_code=503,
            detail="Unable to prepare billing account.",
        )

    return customer.id


# Existing one-time Payment Intent placeholder
@router.post("/create-payment-intent")
def create_payment_intent(data: PaymentRequest):
    raise HTTPException(
        status_code=501,
        detail=(
            "Payment Intent integration "
            "is not configured."
        ),
    )


# Existing & v1 one-time product checkout session (Supabase HTTPS + memory-aware + Idempotency-Key)
@router.post("/create-checkout-session")
@router.post("/api/v1/stripe/create-checkout-session")
def create_checkout_session(
    data: PaymentRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=128),
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    require_stripe()

    from app.routers.orders import _request_fingerprint

    clean_idem = (idempotency_key or "").strip()
    idem_cache_key = (
        "stripe_session:"
        + _request_fingerprint(
            clean_idem,
            current_user.id if current_user is not None else None,
            data.model_dump(),
        )
        if clean_idem
        else ""
    )
    if idem_cache_key:
        cached_resp = _STRIPE_IDEMPOTENCY_CACHE.get(idem_cache_key)
        if cached_resp is not None:
            return cached_resp

    frontend = resolve_frontend_url(data.frontend_origin)

    from app.routers.orders import (
        CartItem,
        CheckoutRequest,
        _execute_checkout_sync,
        attach_stripe_session_to_order_sync,
        caller_owns_order,
        generate_order_receipt_token,
        get_order_record,
    )

    resolved_order_id = data.order_id
    if resolved_order_id is None:
        if not data.items:
            raise HTTPException(
                status_code=400,
                detail="Provide either an existing order_id or cart items to create a Stripe Checkout Session.",
            )
        clean_email = (
            (data.customer_email or (current_user.email if current_user else "") or "")
            .strip()
            .lower()
        )
        if "@" not in clean_email:
            raise HTTPException(status_code=422, detail="Enter a valid customer email address.")
        try:
            parsed_items = [CartItem(**it) for it in data.items]
        except (ValidationError, TypeError):
            raise HTTPException(status_code=422, detail="Invalid cart items.")
        pre_req = CheckoutRequest(
            customer_name=(data.customer_name or "Valued Customer").strip(),
            customer_email=clean_email,
            shipping_address=(data.shipping_address or "Standard Delivery").strip(),
            city=(data.city or "Lahore").strip(),
            state_province=(data.state_province or "Punjab").strip(),
            country=(data.country or "Pakistan").strip(),
            postal_code=(data.postal_code or "54000").strip(),
            promo_code=data.promo_code,
            currency_code="USD",
            payment_method="STRIPE",
            items=parsed_items,
        )
        _, _, resolved_order_id = _execute_checkout_sync(
            pre_req,
            clean_email,
            clean_idem or None,
            current_user.id if current_user is not None else None,
        )

    order_record = get_order_record(resolved_order_id)
    if not order_record:
        raise HTTPException(
            status_code=404,
            detail=f"Order #{resolved_order_id} not found.",
        )

    # Paying by bare order_id requires proof of ownership: the response carries a receipt token.
    if data.order_id is not None:
        if not caller_owns_order(order_record, current_user, data.receipt_token):
            raise HTTPException(status_code=403, detail="You are not authorized to pay for this order.")
        if str(order_record.get("payment_status") or "").lower() in ("paid", "cod_confirmed"):
            raise HTTPException(status_code=409, detail="This order is already confirmed.")

    total_usd = float(order_record.get("total_amount") or 0.0)
    amount_cents = int(round(total_usd * 100))

    if amount_cents < 50:
        amount_cents = 50  # Stripe minimum charge is $0.50 USD

    # Build itemized summary for the Stripe Checkout page
    items = order_record.get("items") or []
    item_descriptions = []
    for item in items[:5]:
        p_name = item.get("product_name") or f"Product #{item.get('product_id')}"
        qty = item.get("quantity", 1)
        variant = item.get("selected_variant")
        addons = item.get("selected_addons") or []
        tag_parts = [p for p in [variant, *addons] if p]
        tag_str = f" ({', '.join(tag_parts)})" if tag_parts else ""
        item_descriptions.append(f"{qty}x {p_name}{tag_str}")

    summary_desc = (
        " • ".join(item_descriptions)
        if item_descriptions
        else f"Penguin Store Order #{resolved_order_id}"
    )
    if order_record.get("promo_code"):
        summary_desc += f" [Promo: {order_record['promo_code']}]"

    customer_email = str(order_record.get("customer_email") or "").strip() or None
    user_id_str = str(
        order_record.get("user_id")
        or (current_user.id if current_user is not None else "")
        or ""
    )
    receipt_token = (
        generate_order_receipt_token(resolved_order_id, customer_email)
        if customer_email
        else ""
    )

    try:
        create_kwargs = {
            "payment_method_types": ["card"],
            "customer_email": customer_email,
            "client_reference_id": str(resolved_order_id),
            "line_items": [
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {
                            "name": f"Penguin Store Order #{resolved_order_id}",
                            "description": summary_desc[:450],
                        },
                        "unit_amount": amount_cents,
                    },
                    "quantity": 1,
                }
            ],
            "mode": "payment",
            "success_url": (
                f"{frontend}/#/checkout-success"
                f"?session_id={{CHECKOUT_SESSION_ID}}"
                f"&order_id={resolved_order_id}"
                f"&receipt_token={receipt_token}"
            ),
            "cancel_url": f"{frontend}/#/checkout-cancel?order_id={resolved_order_id}",
            "metadata": {
                "order_id": str(resolved_order_id),
                "internal_order_id": str(resolved_order_id),
                "user_id": user_id_str,
                "customer_email": customer_email or "",
            },
        }
        if clean_idem:
            create_kwargs["idempotency_key"] = f"ps-checkout-{resolved_order_id}-{clean_idem}"

        session = stripe.checkout.Session.create(**create_kwargs)

        # Persist stripe_session_id onto the pending order BEFORE redirect!
        attach_stripe_session_to_order_sync(
            resolved_order_id,
            str(session.id),
            _stripe_id(getattr(session, "payment_intent", None)),
        )

        resp_payload = {
            "url": session.url,
            "checkout_url": session.url,
            "session_id": session.id,
            "order_id": resolved_order_id,
            "receipt_token": receipt_token,
        }
        if idem_cache_key:
            _STRIPE_IDEMPOTENCY_CACHE.set(idem_cache_key, resp_payload)
        return resp_payload

    except stripe.error.StripeError as exc:
        logger.exception("Product checkout session failed: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Unable to create Stripe Checkout Session.",
        )


@router.get("/api/premium-subscriptions/plan")
def get_premium_plan():
    """Public plan facts. The price comes from Stripe, never from the client or a constant."""
    from app.services.revenue_service import _monthly_subscription_price

    configured = bool(stripe.api_key and STRIPE_PREMIUM_PRICE_ID)
    return {
        "billing_configured": configured,
        "monthly_price": _monthly_subscription_price() if configured else None,
        "currency": "USD",
    }


# New recurring Premium checkout
@router.post("/api/premium-subscriptions/checkout")
def create_premium_checkout(
    data: SubscriptionCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_stripe()

    if not STRIPE_PREMIUM_PRICE_ID:
        raise HTTPException(
            status_code=503,
            detail=(
                "Premium subscription pricing "
                "is not configured yet."
            ),
        )

    frontend = resolve_frontend_url(
        data.frontend_origin
    )

    existing = db.query(PremiumSubscription).filter(
        PremiumSubscription.user_id
        == current_user.id
    ).first()

    if (
        existing is not None
        and existing.stripe_subscription_id
        and existing.status in (
            "active",
            "trialing",
            "past_due",
            "unpaid",
            "paused",
        )
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "An existing subscription is linked "
                "to this account. Manage it through "
                "the billing portal."
            ),
        )

    try:
        customer_id = _ensure_customer(
            current_user,
            db,
        )

        session = stripe.checkout.Session.create(
            customer=customer_id,
            mode="subscription",
            payment_method_types=["card"],
            line_items=[
                {
                    "price": STRIPE_PREMIUM_PRICE_ID,
                    "quantity": 1,
                }
            ],
            client_reference_id=str(current_user.id),
            metadata={
                "penguin_user_id": str(current_user.id),
                "checkout_type": "premium_3d",
            },
            subscription_data={
                "metadata": {
                    "penguin_user_id": str(
                        current_user.id
                    ),
                    "product": "penguin_premium_3d",
                }
            },
            success_url=(
                f"{frontend}/#/"
                "?premium_checkout=success"
                "&session_id={CHECKOUT_SESSION_ID}"
            ),
            cancel_url=(
                f"{frontend}/#/"
                "?premium_checkout=cancel"
            ),
        )

        return {
            "url": session.url,
            "session_id": session.id,
        }

    except HTTPException:
        raise

    except stripe.error.StripeError:
        logger.exception(
            "Premium checkout session failed."
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "Unable to create Premium "
                "Checkout Session."
            ),
        )


# New Stripe billing management portal
@router.post("/api/premium-subscriptions/portal")
def create_premium_billing_portal(
    data: SubscriptionCheckoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    require_stripe()

    frontend = resolve_frontend_url(
        data.frontend_origin
    )

    subscription = db.query(
        PremiumSubscription
    ).filter(
        PremiumSubscription.user_id
        == current_user.id
    ).first()

    if (
        subscription is None
        or not subscription.stripe_customer_id
    ):
        raise HTTPException(
            status_code=404,
            detail="No billing account found.",
        )

    try:
        session = stripe.billing_portal.Session.create(
            customer=subscription.stripe_customer_id,
            return_url=f"{frontend}/#/",
        )

        return {
            "url": session.url,
        }

    except stripe.error.StripeError:
        logger.exception(
            "Unable to open billing portal."
        )

        raise HTTPException(
            status_code=502,
            detail="Unable to open billing portal.",
        )


# Verify Stripe Checkout session & finalize order + cart clear + email idempotently
@router.get("/api/payments/checkout-status")
@router.get("/api/v1/stripe/verify-session/{session_id}")
@router.post("/api/v1/stripe/verify-session/{session_id}")
async def verify_stripe_checkout_session(
    session_id: str,
    order_id: int | None = None,
):
    require_stripe()

    from app.routers.orders import fulfill_stripe_session

    try:
        return await fulfill_stripe_session(
            session_id=session_id,
            order_id=order_id,
        )
    except HTTPException:
        raise
    except stripe.error.StripeError:
        raise HTTPException(
            status_code=400,
            detail="Unable to verify checkout session.",
        )


@router.get("/api/v1/stripe/verify-session")
@router.post("/api/v1/stripe/verify-session")
async def verify_stripe_checkout_session_query_or_body(
    session_id: str | None = None,
    order_id: int | None = None,
    body: VerifySessionBody | None = None,
):
    require_stripe()

    eff_sid = (session_id or (body.session_id if body else "") or "").strip()
    eff_oid = order_id if order_id is not None else (body.order_id if body else None)
    if not eff_sid:
        raise HTTPException(status_code=400, detail="Missing Stripe session_id.")

    from app.routers.orders import fulfill_stripe_session

    try:
        return await fulfill_stripe_session(
            session_id=eff_sid,
            order_id=eff_oid,
        )
    except HTTPException:
        raise
    except stripe.error.StripeError:
        raise HTTPException(
            status_code=400,
            detail="Unable to verify checkout session.",
        )


@router.post("/api/v1/stripe/cancel-order/{order_id}")
@router.post("/api/stripe/cancel-order/{order_id}")
async def cancel_stripe_pending_order(
    order_id: int,
    receipt_token: Optional[str] = None,
    current_user: Optional[User] = Depends(get_optional_current_user),
):
    """Mark an unpaid `pending_payment` Stripe draft as `cancelled` while keeping cart intact."""
    from app.routers.orders import (
        cancel_pending_stripe_order_sync,
        caller_owns_order,
        get_order_record,
    )

    if current_user is None and not receipt_token:
        raise HTTPException(status_code=401, detail="Authentication or receipt token required.")
    record = await run_in_threadpool(get_order_record, int(order_id))
    if record is None:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")
    if not caller_owns_order(record, current_user, receipt_token):
        raise HTTPException(status_code=403, detail="You are not authorized to cancel this order.")

    updated = await run_in_threadpool(cancel_pending_stripe_order_sync, int(order_id))
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Order #{order_id} not found.")
    return {
        "status": "cancelled",
        "order_id": int(order_id),
        "cart_cleared": False,
        "order": updated,
    }


async def _fulfill_paid_order(session_data):
    metadata = session_data.get("metadata") or {}
    raw_oid = metadata.get("order_id") or metadata.get("internal_order_id")
    session_id = session_data.get("id") or ""

    try:
        from app.routers.orders import fulfill_stripe_session

        res = await fulfill_stripe_session(
            session_id=str(session_id),
            order_id=int(raw_oid) if (raw_oid and str(raw_oid).isdigit()) else None,
            session_obj=session_data,
        )
        return bool(res.get("order") is not None)
    except Exception:
        logger.exception("Stripe webhook order fulfillment failed for order %s", raw_oid)
        return False


def _mark_subscription_canceled(subscription_data):
    subscription_id = _stripe_id(
        subscription_data.get("id")
    )

    db = SessionLocal()

    try:
        record = db.query(PremiumSubscription).filter(
            PremiumSubscription.stripe_subscription_id
            == subscription_id
        ).first()

        if record is None:
            return False

        record.status = "canceled"
        record.cancel_at_period_end = False

        db.commit()

        return True

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def _invoice_subscription_id(invoice):
    direct = _stripe_id(
        invoice.get("subscription")
    )

    if direct:
        return direct

    parent = invoice.get("parent") or {}

    details = (
        parent.get("subscription_details")
        or {}
    )

    return _stripe_id(
        details.get("subscription")
    )


# Shared verified Stripe webhook
@router.post("/webhook")
@router.post("/api/v1/stripe/webhook")
async def stripe_webhook(request: Request):
    if not STRIPE_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Stripe webhook is not configured.",
        )

    payload = await request.body()

    signature = request.headers.get(
        "stripe-signature"
    )

    if not signature:
        raise HTTPException(
            status_code=400,
            detail="Missing Stripe signature.",
        )

    try:
        event = stripe.Webhook.construct_event(
            payload,
            signature,
            STRIPE_WEBHOOK_SECRET,
        )

    except (
        ValueError,
        stripe.error.SignatureVerificationError,
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid Stripe webhook signature.",
        )

    event_type = event["type"]
    event_data = event["data"]["object"]

    try:
        if event_type in (
            "checkout.session.completed",
            "checkout.session.async_payment_succeeded",
        ):
            mode = event_data.get("mode")

            if mode == "subscription":
                subscription_id = _stripe_id(
                    event_data.get("subscription")
                )

                if not subscription_id:
                    return {
                        "status": "subscription_pending"
                    }

                synced = await run_in_threadpool(
                    _sync_subscription_from_stripe,
                    subscription_id,
                )

                return {
                    "status": (
                        "subscription_synced"
                        if synced
                        else "subscription_unmatched"
                    ),
                }

            if mode == "payment":
                if event_data.get("payment_status") not in ("paid", "no_payment_required"):
                    return {
                        "status": "payment_pending"
                    }

                fulfilled = await _fulfill_paid_order(
                    event_data
                )

                if not fulfilled:
                    raise HTTPException(
                        status_code=500,
                        detail="Order fulfillment not completed.",
                    )

                return {
                    "status": "order_fulfilled"
                }

        if event_type == "checkout.session.expired":
            meta = event_data.get("metadata") or {}
            exp_oid = meta.get("order_id") or meta.get("internal_order_id")
            if exp_oid and str(exp_oid).isdigit():
                from app.routers.orders import cancel_pending_stripe_order_sync

                await run_in_threadpool(cancel_pending_stripe_order_sync, int(exp_oid))
                return {"status": "order_cancelled"}

        if event_type in (
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.resumed",
        ):
            subscription_id = _stripe_id(
                event_data.get("id")
            )

            if subscription_id:
                synced = await run_in_threadpool(
                    _sync_subscription_from_stripe,
                    subscription_id,
                )

                return {
                    "status": (
                        "subscription_synced"
                        if synced
                        else "subscription_unmatched"
                    ),
                }

        if event_type == "customer.subscription.deleted":
            canceled = await run_in_threadpool(
                _mark_subscription_canceled,
                event_data,
            )

            return {
                "status": (
                    "subscription_canceled"
                    if canceled
                    else "subscription_unmatched"
                ),
            }

        if event_type in (
            "invoice.paid",
            "invoice.payment_failed",
        ):
            subscription_id = _invoice_subscription_id(
                event_data
            )

            if subscription_id:
                synced = await run_in_threadpool(
                    _sync_subscription_from_stripe,
                    subscription_id,
                )

                return {
                    "status": (
                        "subscription_synced"
                        if synced
                        else "subscription_unmatched"
                    ),
                }

        return {
            "status": "ignored"
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Stripe webhook processing failed: %s",
            event_type,
        )

        raise HTTPException(
            status_code=500,
            detail="Stripe webhook processing failed.",
        )
