"""air-llm client — the model gateway every agent's reasoning goes through.

Reached over HTTP, not imported as a package — the precedent air-platform and
air-classifier both follow for air-llm. `probe()` mirrors
`air_platform.clients.llm.LlmClient`, hitting `/v1/ready` rather than
`/v1/health` for the same reason: air-llm's health route is dependency-free
liveness, `/v1/ready` is gated on a provider actually answering.

`chat()` is the piece air-platform's own `LlmClient` doesn't need yet but this
one does — every agent's reason/interpret step is a `POST /v1/inference` call,
wire-shaped exactly like air-classifier's `providers/air_llm_provider.py`.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Final

import httpx
from pydantic import BaseModel, ConfigDict, Field

from air_tools.config import Settings
from air_tools.constants import HEADER_API_KEY, DownstreamService
from air_tools.observability import metrics
from air_tools.observability.logging import get_logger
from air_tools.schemas.common import DependencyStatus

__all__ = ["ChatResult", "LlmClient"]

logger = get_logger(__name__)

_READY_PATH: Final[str] = "/v1/ready"
_INFERENCE_PATH: Final[str] = "/v1/inference"


class ChatResult(BaseModel):
    """air-llm's `/v1/inference` response, trimmed to what an agent needs.

    Every field is defaulted: a missing or malformed field degrades to an
    absent value rather than failing the call — deciding whether the *answer*
    is usable is the agent's job, not this envelope's.
    """

    model_config = ConfigDict(extra="ignore")

    refusal: bool = False
    finish_reason: str | None = None
    content: str = ""
    cost_usd: float = 0.0


class LlmClient:
    def __init__(self, settings: Settings) -> None:
        self._config = settings.llm
        self._client: httpx.AsyncClient | None = None
        self._lock = asyncio.Lock()
        self._closed = False

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            async with self._lock:
                if self._client is None:
                    headers = {}
                    if self._config.api_key is not None:
                        headers[HEADER_API_KEY] = self._config.api_key.get_secret_value()
                    self._client = httpx.AsyncClient(
                        base_url=self._config.base_url,
                        timeout=self._config.timeout_s,
                        headers=headers,
                    )
        return self._client

    async def probe(self) -> DependencyStatus:
        client = await self._http()
        started = time.perf_counter()
        try:
            response = await client.get(_READY_PATH, timeout=self._config.health_timeout_s)
            elapsed_ms = (time.perf_counter() - started) * 1000
            ok = response.status_code == httpx.codes.OK
            metrics.record_downstream_call(
                service=DownstreamService.LLM, outcome="ok" if ok else "error"
            )
            return DependencyStatus(
                service=DownstreamService.LLM,
                configured=True,
                reachable=ok,
                latency_ms=round(elapsed_ms, 3),
                detail=None if ok else f"air-llm returned HTTP {response.status_code}",
            )
        except httpx.TimeoutException:
            metrics.record_downstream_call(service=DownstreamService.LLM, outcome="timeout")
            return DependencyStatus(
                service=DownstreamService.LLM,
                configured=True,
                reachable=False,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                detail=f"no response within {self._config.health_timeout_s}s",
            )
        except httpx.HTTPError as exc:
            metrics.record_downstream_call(service=DownstreamService.LLM, outcome="unavailable")
            logger.warning("llm.probe_failed", error=type(exc).__name__)
            return DependencyStatus(
                service=DownstreamService.LLM,
                configured=True,
                reachable=False,
                latency_ms=round((time.perf_counter() - started) * 1000, 3),
                detail=f"connection failed ({type(exc).__name__})",
            )

    async def chat(
        self,
        *,
        model: str,
        messages: list[dict[str, str]],
        max_tokens: int = 1024,
        json_schema: dict[str, Any] | None = None,
        schema_name: str | None = None,
    ) -> ChatResult:
        """One reason/interpret call. Raises `httpx.HTTPError` on failure —
        callers (an agent's `reason`/`interpret` step) decide their own
        fallback; this client does not swallow errors the way `probe()` does,
        because a probe result that says "unreachable" is useful and a chat
        result that silently means the same thing is not."""
        client = await self._http()
        body: dict[str, Any] = _ChatBody(
            model=model,
            messages=[_ChatMessage(**m) for m in messages],
            max_tokens=max_tokens,
            json_schema=json_schema,
            schema_name=schema_name,
        ).model_dump(exclude_none=True)
        response = await client.post(_INFERENCE_PATH, json=body, timeout=self._config.timeout_s)
        response.raise_for_status()
        return ChatResult.model_validate(response.json())

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._client is not None:
            await self._client.aclose()
            self._client = None


class _ChatMessage(BaseModel):
    role: str
    content: str


class _ChatBody(BaseModel):
    task: str = "chat"
    model: str
    messages: list[_ChatMessage]
    max_tokens: int
    json_schema: dict[str, Any] | None = None
    schema_name: str | None = None
    cache_prefix: bool = Field(default=True)
