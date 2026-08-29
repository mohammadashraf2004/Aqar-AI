"""Tool execution context — the identity and budget every tool runs under.

Security spec §24–25: a tool call arrives with arguments chosen by a language
model, on behalf of a caller the model cannot vouch for. The context is how the
*backend's* view of who is calling reaches the tool layer, so authorization is
decided from the authenticated principal and never from anything the model
said.

The per-turn ``tool_calls_remaining`` budget is the §22/§23 backstop against an
agent looping on tools until the bill or the request timeout says otherwise.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from core.config import get_settings
from core.enums import UserRole


@dataclass
class Principal:
    """Who the tool call is for, as resolved by the API's auth layer.

    Anonymous is a valid principal — public catalog tools are open — but it can
    never satisfy anything above ``ToolAccess.PUBLIC``.
    """

    user_id: int | None = None
    role: UserRole | None = None
    developer_ids: frozenset[int] = frozenset()

    @property
    def is_authenticated(self) -> bool:
        return self.user_id is not None

    @property
    def is_platform_admin(self) -> bool:
        return self.role == UserRole.PLATFORM_ADMIN

    @property
    def is_developer(self) -> bool:
        return self.is_platform_admin or bool(self.developer_ids)

    @property
    def is_developer_admin(self) -> bool:
        return self.is_platform_admin or self.role == UserRole.DEVELOPER_ADMIN

    def may_act_for_developer(self, developer_id: int | None) -> bool:
        if developer_id is None:
            return False
        return self.is_platform_admin or developer_id in self.developer_ids

    @classmethod
    def anonymous(cls) -> Principal:
        return cls()

    @classmethod
    def from_user(cls, user) -> Principal:
        """Build from a loaded ``User`` (with memberships)."""
        if user is None:
            return cls.anonymous()
        return cls(
            user_id=user.id,
            role=user.role,
            developer_ids=frozenset(m.developer_id for m in (user.memberships or [])),
        )


class ToolBudgetExceededError(Exception):
    """Raised when a turn asks for more tool calls than §22 allows."""


@dataclass
class ToolBudget:
    """Tool-call allowance for one conversational turn (§22–23).

    Shared by reference across every agent node in a turn, so five agents each
    calling two tools spends the turn's budget once rather than five times.
    """

    remaining: int = field(
        default_factory=lambda: get_settings().AI_MAX_TOOL_CALLS_PER_TURN
    )

    def consume(self) -> None:
        if self.remaining <= 0:
            raise ToolBudgetExceededError(
                f"tool-call budget of {get_settings().AI_MAX_TOOL_CALLS_PER_TURN} exhausted"
            )
        self.remaining -= 1


@dataclass
class ToolContext:
    """Everything a tool needs. Agents get one of these; tools never open their
    own sessions or reach for globals."""

    session: AsyncSession
    user_id: int | None = None
    kb_id: int | None = None
    knowledge_service: object | None = None  # KnowledgeRetrievalService | None
    principal: Principal = field(default_factory=Principal.anonymous)
    budget: ToolBudget = field(default_factory=ToolBudget)

    def __post_init__(self) -> None:
        # ``user_id`` predates ``principal``; keep the two consistent whichever
        # one the caller supplied.
        if self.principal.user_id is None and self.user_id is not None:
            self.principal = Principal(user_id=self.user_id)
        elif self.user_id is None:
            self.user_id = self.principal.user_id

    @property
    def tool_calls_remaining(self) -> int:
        return self.budget.remaining

    def consume_call(self) -> None:
        self.budget.consume()
