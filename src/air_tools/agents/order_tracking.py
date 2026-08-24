"""Example agent: the shape to copy for every future one.

A real deployment's tool call needs an order-data source — shopassist-service's
`EcommerceClient` (Postgres, via a sibling `*-database` repo) is the model to
follow, but no such source exists in this workspace yet. `_lookup_order`
below is the one method to replace; `reason`/`interpret` and `run`'s error
handling are the reusable part.
"""

from __future__ import annotations

import json
import time
from typing import Any, Final

import httpx

from air_tools.clients.llm import LlmClient
from air_tools.constants import AgentName
from air_tools.observability import metrics
from air_tools.observability.logging import get_logger
from air_tools.schemas.agents import AgentRequest, AgentResult

logger = get_logger(__name__)

#: air-llm routing aliases for this agent's two calls — role-scoped, matching
#: the enterprise diagram's per-role LLM endpoints (AgentReason/AgentInterpret),
#: realised as air-llm `routing.yaml` aliases rather than separate services.
_REASON_MODEL: Final[str] = "agent_reason"
_INTERPRET_MODEL: Final[str] = "agent_interpret"


class OrderTrackingAgent:
    def __init__(self, llm: LlmClient) -> None:
        self._llm = llm

    async def run(self, request: AgentRequest) -> AgentResult:
        started = time.perf_counter()
        try:
            result = await self._run(request)
            metrics.record_agent_call(
                agent=AgentName.ORDER_TRACKING,
                outcome=result.status,
                duration_s=time.perf_counter() - started,
            )
            return result
        except httpx.HTTPError as exc:
            logger.warning("agent.order_tracking.llm_call_failed", error=type(exc).__name__)
            metrics.record_agent_call(
                agent=AgentName.ORDER_TRACKING,
                outcome="error",
                duration_s=time.perf_counter() - started,
            )
            return AgentResult(
                agent=AgentName.ORDER_TRACKING,
                status="error",
                summary="Could not reach the model gateway to plan this request.",
            )

    async def _run(self, request: AgentRequest) -> AgentResult:
        plan = await self._reason(request)

        if plan.get("action") == "cancel_order":
            # A cancellation is proposed, never executed here — air-tools has
            # no mutating surface at all (see api/v1/agents.py's docstring).
            # air-platform routes this on to air-action's propose/confirm path.
            return AgentResult(
                agent=AgentName.ORDER_TRACKING,
                status="needs_confirmation",
                summary=f"Cancelling order {plan.get('order_id')} needs your confirmation.",
                data={"order_id": plan.get("order_id"), "action": "cancel_order"},
                needs_confirmation=True,
            )

        order = await self._lookup_order(user_id=request.user_id, order_id=plan.get("order_id"))
        summary = await self._interpret(request, order)
        return AgentResult(
            agent=AgentName.ORDER_TRACKING,
            status="ok",
            summary=summary,
            data={"order": order},
        )

    async def _reason(self, request: AgentRequest) -> dict[str, Any]:
        """Which order, and what the caller wants done with it — structured,
        not prose, so `_run` can branch on it without parsing free text."""
        result = await self._llm.chat(
            model=_REASON_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Extract the order_id and action (lookup|cancel_order) "
                    "from the customer's message. Respond as JSON.",
                },
                {"role": "user", "content": request.task},
            ],
            max_tokens=200,
            json_schema={
                "type": "object",
                "properties": {
                    "order_id": {"type": "string"},
                    "action": {"type": "string", "enum": ["lookup", "cancel_order"]},
                },
                "required": ["action"],
            },
            schema_name="order_tracking_plan",
        )
        return dict(json.loads(result.content)) if result.content else {}

    async def _interpret(self, request: AgentRequest, order: dict[str, Any]) -> str:
        """Turn the tool result into the structured summary `AgentResult.summary`
        carries — still not the customer-facing prose, which is air-platform's
        synthesis step's job once every sub-task's result is back."""
        result = await self._llm.chat(
            model=_INTERPRET_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Summarise this order lookup result in one sentence.",
                },
                {"role": "user", "content": str(order)},
            ],
            max_tokens=120,
        )
        return result.content or "No summary available."

    async def _lookup_order(self, *, user_id: str | None, order_id: str | None) -> dict[str, Any]:
        """Replace with a real order-data client (Postgres, an internal API —
        shopassist-service's `EcommerceClient` is the model). Must enforce that
        `user_id` actually owns `order_id` before returning anything —
        shopassist's own retrospective names skipping this check as its
        highest-severity gap."""
        raise NotImplementedError(
            "no order-data source configured — this is a Phase-0 skeleton; "
            "wire a real client here before this agent serves real traffic"
        )
