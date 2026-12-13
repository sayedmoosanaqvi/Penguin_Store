"""Penguin Pro membership lookup over Supabase HTTPS (server-side source of truth)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.core.concurrency import BoundedLRUDict
from app.core.supabase_rest import execute_supabase_with_retry

logger = logging.getLogger(__name__)

_PRO_CACHE: BoundedLRUDict[bool] = BoundedLRUDict(max_size=1024, ttl_seconds=60)
ACTIVE_STATUSES = ("active", "trialing")


def subscription_is_active(row: dict) -> bool:
    if str(row.get("status") or "").lower() not in ACTIVE_STATUSES:
        return False
    end = row.get("current_period_end")
    if not end:
        return False
    try:
        parsed = datetime.fromisoformat(str(end).replace("Z", "+00:00"))
    except ValueError:
        return False
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed > datetime.now(timezone.utc)


def prime_pro_cache(user_ids: list[int | None]) -> None:
    """Resolve many memberships in one query so list endpoints do not query per row."""
    missing = sorted({int(u) for u in user_ids if u and _PRO_CACHE.get(int(u)) is None})
    if not missing:
        return
    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("premium_subscriptions")
            .select("user_id,status,current_period_end")
            .in_("user_id", missing)
            .execute()
        )
    except Exception:
        logger.debug("Batch membership lookup failed", exc_info=True)
        return
    active = {int(r["user_id"]) for r in (res.data or []) if subscription_is_active(r)}
    for uid in missing:
        _PRO_CACHE.set(uid, uid in active)


def is_pro_member(user_id: int | None) -> bool:
    """True only for a paid, unexpired subscription. Fails closed."""
    if user_id is None or int(user_id) <= 0:
        return False
    uid = int(user_id)
    cached = _PRO_CACHE.get(uid)
    if cached is not None:
        return cached
    try:
        res = execute_supabase_with_retry(
            lambda c: c.table("premium_subscriptions")
            .select("status,current_period_end")
            .eq("user_id", uid)
            .limit(1)
            .execute()
        )
        rows = res.data or []
    except Exception:
        logger.debug("Membership lookup failed", exc_info=True)
        return False
    active = bool(rows and subscription_is_active(rows[0]))
    _PRO_CACHE.set(uid, active)
    return active
