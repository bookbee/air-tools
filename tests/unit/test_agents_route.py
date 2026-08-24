"""`POST /v1/agents/{name}` — the coarse per-sub-task contract."""

from __future__ import annotations

import httpx
import respx

from tests.conftest import DEV_KEY, LLM_BASE_URL, NO_SCOPE_KEY, auth


async def test_run_agent_requires_a_key(client: httpx.AsyncClient) -> None:
    response = await client.post("/v1/agents/order-tracking", json={"task": "where is my order"})

    assert response.status_code == httpx.codes.UNAUTHORIZED


async def test_run_agent_requires_agents_read_scope(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/v1/agents/order-tracking",
        json={"task": "where is my order"},
        headers=auth(NO_SCOPE_KEY),
    )

    assert response.status_code == httpx.codes.FORBIDDEN


async def test_unknown_agent_name_is_rejected_by_the_path_enum(
    client: httpx.AsyncClient,
) -> None:
    """`AgentName` is a closed set — FastAPI 422s an unknown path value before
    the handler's own `NotFoundError` branch is ever reached."""
    response = await client.post(
        "/v1/agents/not-a-real-agent",
        json={"task": "hello"},
        headers=auth(DEV_KEY),
    )

    assert response.status_code == httpx.codes.UNPROCESSABLE_ENTITY


@respx.mock
async def test_order_tracking_degrades_cleanly_when_air_llm_is_unreachable(
    client: httpx.AsyncClient,
) -> None:
    """An agent's own model call failing must not crash the route or hang it —
    it degrades to a reported `status="error"` result, the same G5 philosophy
    air-platform applies one layer up."""
    respx.post(f"{LLM_BASE_URL}/v1/inference").mock(side_effect=httpx.ConnectError("refused"))

    response = await client.post(
        "/v1/agents/order-tracking",
        json={"task": "where is my order", "user_id": "cust-1"},
        headers=auth(DEV_KEY),
    )

    assert response.status_code == httpx.codes.OK
    body = response.json()
    assert body["agent"] == "order-tracking"
    assert body["status"] == "error"
