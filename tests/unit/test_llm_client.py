"""The air-llm probe and chat call: probe never raises; chat propagates errors
for the caller (an agent) to decide its own fallback."""

from __future__ import annotations

import httpx
import respx

from air_tools.clients.llm import LlmClient
from air_tools.config import Settings


def _client(**llm: object) -> LlmClient:
    return LlmClient(
        Settings.model_validate(
            {"app": {"env": "test"}, "llm": {"base_url": "http://gateway:8083", **llm}}
        )
    )


@respx.mock
async def test_probe_reports_a_healthy_gateway() -> None:
    respx.get("http://gateway:8083/v1/ready").mock(return_value=httpx.Response(200))
    client = _client()

    status = await client.probe()

    assert status.reachable is True
    await client.aclose()


@respx.mock
async def test_probe_never_raises_on_a_connection_failure() -> None:
    respx.get("http://gateway:8083/v1/ready").mock(side_effect=httpx.ConnectError("boom"))
    client = _client()

    status = await client.probe()

    assert status.reachable is False
    assert "http://" not in (status.detail or "")
    await client.aclose()


@respx.mock
async def test_chat_returns_the_content_field() -> None:
    respx.post("http://gateway:8083/v1/inference").mock(
        return_value=httpx.Response(200, json={"content": "hello", "cost_usd": 0.001})
    )
    client = _client()

    result = await client.chat(model="fast", messages=[{"role": "user", "content": "hi"}])

    assert result.content == "hello"
    await client.aclose()


@respx.mock
async def test_chat_raises_on_a_connection_failure() -> None:
    """Unlike `probe()`, `chat()` does not swallow the error — the caller (an
    agent) is the one that decides how to degrade."""
    respx.post("http://gateway:8083/v1/inference").mock(side_effect=httpx.ConnectError("boom"))
    client = _client()

    try:
        await client.chat(model="fast", messages=[{"role": "user", "content": "hi"}])
        raised = False
    except httpx.HTTPError:
        raised = True

    assert raised
    await client.aclose()
