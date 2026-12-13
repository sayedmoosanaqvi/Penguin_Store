"""Metered MCP API plans: daily tool-call quotas backed by `mcp_audit_logs`."""

from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from threading import Lock
from typing import Any

from app.core.concurrency import BoundedLRUDict
from app.core.membership import is_pro_member
from app.core.supabase_rest import get_supabase_client
from app.mcp import audit
from app.mcp.auth import SCOPE_B2B_WRITE, SCOPE_CATALOG_READ, SCOPE_COMMERCE_WRITE

logger = logging.getLogger(__name__)

SANDBOX = "sandbox"
ENTERPRISE = "enterprise"

PLANS: dict[str, dict[str, Any]] = {
    SANDBOX: {
        "id": SANDBOX,
        "name": "Free Sandbox",
        "daily_tool_calls": 100,
        "scopes": [SCOPE_CATALOG_READ, SCOPE_COMMERCE_WRITE],
        "requires": "Any account",
    },
    ENTERPRISE: {
        "id": ENTERPRISE,
        "name": "Enterprise Procurement API",
        "daily_tool_calls": 10_000,
        "scopes": [SCOPE_CATALOG_READ, SCOPE_COMMERCE_WRITE, SCOPE_B2B_WRITE],
        "requires": "Penguin Pro subscription",
    },
}

_USAGE: BoundedLRUDict[tuple[str, int]] = BoundedLRUDict(max_size=1024, ttl_seconds=30)
_LOCK = Lock()


def plan_for(user_id: int, role: str) -> dict[str, Any]:
    if role == "admin" or is_pro_member(user_id):
        return PLANS[ENTERPRISE]
    return PLANS[SANDBOX]


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _count_from_store(user_id: int, day: str) -> int:
    with audit._LOCK:  # noqa: SLF001
        in_memory = sum(
            1
            for r in audit._MEM  # noqa: SLF001
            if r.get("user_id") == user_id
            and r.get("method") == "tools/call"
            and str(r.get("created_at") or "").startswith(day)
        )
    try:
        res = (
            get_supabase_client()
            .table(audit.AUDIT_TABLE)
            .select("id", count="exact")
            .eq("user_id", user_id)
            .eq("method", "tools/call")
            .gte("created_at", f"{day}T00:00:00+00:00")
            .limit(1)
            .execute()
        )
        return max(int(res.count or 0), in_memory)
    except Exception:
        logger.debug("MCP usage count fell back to memory at %s", time.time(), exc_info=True)
        return in_memory


def used_today(user_id: int) -> int:
    day = _today()
    cached = _USAGE.get(user_id)
    if cached is not None and cached[0] == day:
        return cached[1]
    count = _count_from_store(user_id, day)
    _USAGE.set(user_id, (day, count))
    return count


def consume(user_id: int, role: str) -> tuple[bool, dict[str, Any]]:
    """Reserve one tool call. Returns (allowed, usage snapshot)."""
    plan = plan_for(user_id, role)
    with _LOCK:
        used = used_today(user_id)
        allowed = used < plan["daily_tool_calls"]
        if allowed:
            used += 1
            _USAGE.set(user_id, (_today(), used))
    return allowed, usage_snapshot(plan, used)


def usage_snapshot(plan: dict[str, Any], used: int) -> dict[str, Any]:
    return {
        "plan": plan["id"],
        "plan_name": plan["name"],
        "daily_limit": plan["daily_tool_calls"],
        "used_today": used,
        "remaining": max(0, plan["daily_tool_calls"] - used),
    }
