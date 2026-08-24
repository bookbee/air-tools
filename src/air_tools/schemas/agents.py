"""The coarse per-sub-task agent contract.

air-platform decomposes a turn into sub-tasks and sends one `AgentRequest` per
sub-task to `POST /v1/agents/{name}`; this service does its own reason → tool
call → interpret loop internally (its own air-llm calls) and returns one
`AgentResult` air-platform folds into the final synthesis. air-platform never
sees the intermediate reasoning — only this one request/response pair.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from air_tools.constants import AgentName


class AgentRequest(BaseModel):
    #: The sub-task text, already PII-masked by air-platform's guardrails-in
    #: stage (docs/01-hld.md §4 in air-platform) — never raw customer text.
    task: str = Field(min_length=1, max_length=4000)
    #: Whose data this task concerns, if any. Ownership is still enforced here,
    #: never assumed from the caller's say-so.
    user_id: str | None = None
    #: Planner-supplied hints (extracted entities, prior turn context) — never
    #: authoritative, always re-derived or re-checked by the agent itself.
    context: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    agent: AgentName
    status: Literal["ok", "error", "needs_confirmation"]
    #: Structured summary air-platform's synthesis step reads from — not prose
    #: meant for the customer directly.
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)
    #: True only for a result that describes a mutation this agent could not
    #: and did not perform. air-tools has no mutating surface at all — a
    #: `needs_confirmation` result is a description for air-platform to route
    #: to air-action, never an executed side effect here.
    needs_confirmation: bool = False
