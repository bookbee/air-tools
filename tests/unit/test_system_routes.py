"""The three operational surfaces."""

from __future__ import annotations

import httpx
import pytest
from fastapi import FastAPI

from tests.conftest import DEV_KEY, NO_SCOPE_KEY, auth


async def test_health_needs_no_auth_and_no_dependencies(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/health")

    assert response.status_code == httpx.codes.OK
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "air-tools"


@pytest.mark.usefixtures("unreachable_llm")
async def test_ready_is_503_when_llm_is_unreachable(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/ready")

    assert response.status_code == httpx.codes.SERVICE_UNAVAILABLE
    body = response.json()
    assert body["ready"] is False
    llm = next(d for d in body["dependencies"] if d["service"] == "air-llm")
    assert llm["reachable"] is False


@pytest.mark.usefixtures("reachable_llm")
async def test_ready_is_200_when_llm_is_reachable(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/ready")

    assert response.status_code == httpx.codes.OK
    assert response.json()["ready"] is True


@pytest.mark.usefixtures("unreachable_llm")
async def test_ready_never_leaks_upstream_detail(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/ready")

    detail = response.json()["dependencies"][0]["detail"]
    assert "http://" not in detail
    assert "air-llm.invalid" not in detail
    assert "8083" not in detail


async def test_capabilities_requires_a_key(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/capabilities")

    assert response.status_code == httpx.codes.UNAUTHORIZED
    assert response.headers["content-type"].startswith("application/problem+json")


async def test_capabilities_requires_admin_read(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/capabilities", headers=auth(NO_SCOPE_KEY))

    assert response.status_code == httpx.codes.FORBIDDEN


async def test_capabilities_lists_the_agent_registry(client: httpx.AsyncClient) -> None:
    response = await client.get("/v1/capabilities", headers=auth(DEV_KEY))

    assert response.status_code == httpx.codes.OK
    assert response.json()["agents"] == ["order-tracking"]


async def test_metrics_exposes_the_prometheus_payload(client: httpx.AsyncClient) -> None:
    response = await client.get("/metrics")

    assert response.status_code == httpx.codes.OK
    assert "air_tools_requests_total" in response.text


async def test_metrics_is_absent_from_the_openapi_document(app: FastAPI) -> None:
    assert "/metrics" not in app.openapi()["paths"]
