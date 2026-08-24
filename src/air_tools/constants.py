"""Stable identifiers shared across the service.

Public surface: these values appear in API responses, metric labels, and
config keys. Renaming one is a breaking change.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

HEADER_API_KEY: Final[str] = "X-API-Key"
HEADER_REQUEST_ID: Final[str] = "X-Request-ID"

#: Base URI for RFC 9457 `type` values.
ERROR_TYPE_BASE: Final[str] = "https://air.dev/problems/air-tools"

SCOPE_AGENTS_READ: Final[str] = "agents:read"
SCOPE_ADMIN_READ: Final[str] = "admin:read"

ALL_SCOPES: Final[frozenset[str]] = frozenset({SCOPE_AGENTS_READ, SCOPE_ADMIN_READ})


class DownstreamService(StrEnum):
    """Services this one calls. Values match repo names, for metric labels."""

    LLM = "air-llm"


class AgentName(StrEnum):
    """Registered agents. Closed on purpose — the same reasoning air-platform's
    `Route` enum uses: a Prometheus label value must not grow without bound, and
    `/v1/capabilities` is the actual inventory of what is live."""

    ORDER_TRACKING = "order-tracking"
