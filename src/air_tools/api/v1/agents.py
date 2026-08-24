"""`POST /v1/agents/{name}` — one coarse call per sub-task.

Read-only, structurally: nothing in this router, or anywhere in this service,
holds a mutating client. An agent that decides a mutation is warranted returns
`needs_confirmation=True` and stops (schemas/agents.py); air-platform is the
one that talks to air-action. This mirrors air-tools/air-action's split at
air-platform layer, one level down — the same boundary, enforced again here
rather than trusted from one layer up.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends

from air_tools.api.deps import AppState, get_app_state, require_scope
from air_tools.api.errors import NotFoundError
from air_tools.constants import SCOPE_AGENTS_READ, AgentName
from air_tools.schemas.agents import AgentRequest, AgentResult
from air_tools.schemas.common import Principal

router = APIRouter(prefix="/agents", tags=["agents"])


@router.post(
    "/{name}",
    response_model=AgentResult,
    summary="Run one agent against one sub-task",
)
async def run_agent(
    name: AgentName,
    request: AgentRequest,
    state: Annotated[AppState, Depends(get_app_state)],
    _principal: Annotated[Principal, require_scope(SCOPE_AGENTS_READ)],
) -> AgentResult:
    if name is AgentName.ORDER_TRACKING:
        return await state.order_tracking.run(request)
    raise NotFoundError(f"No agent named '{name.value}'.")  # pragma: no cover — closed enum
