"""The agent protocol: reason -> tool call -> interpret.

Ported from shopassist-service's proven shape (`services/agents/*.py`,
`OrderTrackingAgent` being its most complete example), with the placement
decided for air-tools rather than air-platform: each agent owns its own
air-llm calls, so a new agent needs no air-platform release and air-platform's
planner sees only the coarse `AgentRequest` -> `AgentResult` contract
(schemas/agents.py).

`reason` and `interpret` are both air-llm calls; the tool call between them is
this service's own data access (read-only, by construction — see the module
docstring on `api/v1/agents.py`). An agent that wants to propose a mutation
returns `needs_confirmation=True` and stops; it never calls air-action itself.
"""

from __future__ import annotations

from typing import Protocol

from air_tools.schemas.agents import AgentRequest, AgentResult


class Agent(Protocol):
    """One domain expert. `run` is the whole contract `api/v1/agents.py` needs;
    `reason`/`interpret` are implementation detail an agent is free to shape
    however its own tool call needs — the protocol constrains only the
    outer request/response pair."""

    async def run(self, request: AgentRequest) -> AgentResult: ...
