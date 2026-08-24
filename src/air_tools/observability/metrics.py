"""Prometheus metrics. Every label value comes from a closed enum or config —
never a caller-supplied string, which is how a 404 flood becomes a cardinality
incident."""

from __future__ import annotations

from typing import Final

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

from air_tools.constants import AgentName, DownstreamService

__all__ = ["CONTENT_TYPE", "REGISTRY", "record_agent_call", "record_downstream_call", "render"]

#: Private registry: more than one AIR service can run in one process during
#: integration tests, and the global registry would collide on duplicate names.
REGISTRY: Final[CollectorRegistry] = CollectorRegistry()

CONTENT_TYPE: Final[str] = "text/plain; version=0.0.4; charset=utf-8"

_AGENT_BUCKETS: Final[tuple[float, ...]] = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 15.0, 30.0)

_REQUESTS = Counter(
    "air_tools_requests_total",
    "HTTP requests, by route template and status.",
    ["endpoint", "status", "key_id"],
    registry=REGISTRY,
)

_REQUEST_SECONDS = Histogram(
    "air_tools_request_seconds",
    "HTTP request duration.",
    ["endpoint"],
    registry=REGISTRY,
)

_AGENT_CALLS = Counter(
    "air_tools_agent_calls_total",
    "Agent invocations, by agent and outcome.",
    ["agent", "outcome"],
    registry=REGISTRY,
)

_AGENT_SECONDS = Histogram(
    "air_tools_agent_seconds",
    "Agent call duration (reason + tool-call + interpret).",
    ["agent"],
    buckets=_AGENT_BUCKETS,
    registry=REGISTRY,
)

_DOWNSTREAM_CALLS = Counter(
    "air_tools_downstream_calls_total",
    "Calls to other AIR services, by outcome.",
    ["service", "outcome"],
    registry=REGISTRY,
)


def record_request(*, endpoint: str, status: int, key_id: str, duration_s: float) -> None:
    _REQUESTS.labels(endpoint, str(status), key_id).inc()
    _REQUEST_SECONDS.labels(endpoint).observe(duration_s)


def record_agent_call(*, agent: AgentName, outcome: str, duration_s: float) -> None:
    """`outcome`: `ok` | `error` | `unhandled`."""
    _AGENT_CALLS.labels(agent.value, outcome).inc()
    _AGENT_SECONDS.labels(agent.value).observe(duration_s)


def record_downstream_call(*, service: DownstreamService, outcome: str) -> None:
    _DOWNSTREAM_CALLS.labels(service.value, outcome).inc()


def render() -> bytes:
    return generate_latest(REGISTRY)
