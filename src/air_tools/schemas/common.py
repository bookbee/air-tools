"""System surfaces: liveness, readiness, capabilities."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from air_tools.constants import AgentName, DownstreamService


class Principal(BaseModel):
    """The authenticated caller. No channel concept here — unlike air-platform,
    this service has one caller shape: another AIR service, or an operator."""

    model_config = ConfigDict(frozen=True)

    key_id: str
    name: str
    scopes: frozenset[str] = frozenset()

    def has_scope(self, scope: str) -> bool:
        return scope in self.scopes


class HealthResponse(BaseModel):
    """Liveness. Dependency-free on purpose — a downstream having a bad minute
    must never make this look dead and get killed."""

    status: str = "ok"
    service: str
    version: str


class DependencyStatus(BaseModel):
    service: DownstreamService
    configured: bool
    reachable: bool | None = None
    latency_ms: float | None = None
    detail: str | None = None


class ReadyResponse(BaseModel):
    """Readiness: can this replica serve an agent call at all? Gates on air-llm
    alone — the one dependency without which no agent can reason."""

    ready: bool
    service: str
    version: str
    checked_at: datetime
    dependencies: list[DependencyStatus] = Field(default_factory=list)


class CapabilitiesResponse(BaseModel):
    """What this deployment can do right now — the inventory air-platform's
    planner assembles its tool/agent list from at runtime (docs/00-plan.md §4
    Q1 in air-platform), so a new agent here needs no release there."""

    service: str
    version: str
    env: str
    agents: list[AgentName]
