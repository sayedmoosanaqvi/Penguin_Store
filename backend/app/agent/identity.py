"""Server-verified caller identity for CTRL-X tools.

Set by the chat endpoint from the JWT, never from the request body or the prompt, so no
model output can change whose data a tool reads or writes.
"""

from __future__ import annotations

from contextvars import ContextVar
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AgentIdentity:
    user_id: int
    email: str
    is_admin: bool = False


_CURRENT: ContextVar[Optional[AgentIdentity]] = ContextVar("ctrlx_identity", default=None)


def set_agent_identity(identity: Optional[AgentIdentity]) -> None:
    _CURRENT.set(identity)


def current_agent_identity() -> Optional[AgentIdentity]:
    return _CURRENT.get()
