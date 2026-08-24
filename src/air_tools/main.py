"""The application factory.

Phase-0 skeleton: `create_app(settings)` never reaches for the environment on
its own, so tests assemble a complete app without exporting a variable. The
one thing that gates readiness is air-llm; the service otherwise boots and
serves `/v1/health` regardless (a recoverable dependency outage must not
become a crash loop).
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any, Final

import orjson
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from air_tools import __version__
from air_tools.agents.order_tracking import OrderTrackingAgent
from air_tools.api.deps import STATE_ATTR, AppState
from air_tools.api.errors import install_error_handlers
from air_tools.api.middleware import install_middleware
from air_tools.api.v1.router import api_router
from air_tools.api.v1.system import build_metrics_router
from air_tools.clients.llm import LlmClient
from air_tools.config import Settings, get_settings
from air_tools.observability.logging import configure_logging, get_logger
from air_tools.security.api_keys import ApiKeyStore

__all__ = ["OrjsonResponse", "app", "create_app"]

_log = get_logger(__name__)

_TITLE: Final[str] = "AIR Tools"
_DESCRIPTION: Final[str] = """
Read-only capability calls and domain agents for the AIR platform.

Each agent (`POST /v1/agents/{name}`) does its own reason -> tool call ->
interpret loop against air-llm and returns one structured result. This
service holds no mutating surface anywhere — reaching a mutation is
air-action's job, proposed by whichever caller assembled the turn.
""".strip()


class OrjsonResponse(JSONResponse):
    def render(self, content: Any) -> bytes:
        return orjson.dumps(content, option=orjson.OPT_NON_STR_KEYS)


def _build_lifespan(state: AppState) -> Any:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        _log.info(
            "startup.complete",
            version=__version__,
            env=state.settings.app.env,
            port=state.settings.app.port,
            api_keys=len(state.key_store),
        )
        try:
            yield
        finally:
            await state.llm.aclose()
            _log.info("shutdown.complete")

    return lifespan


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()
    configure_logging(resolved)

    key_store = ApiKeyStore.load(resolved)
    llm = LlmClient(resolved)

    state = AppState(
        settings=resolved,
        key_store=key_store,
        llm=llm,
        order_tracking=OrderTrackingAgent(llm),
    )

    app = FastAPI(
        title=_TITLE,
        description=_DESCRIPTION,
        version=__version__,
        docs_url="/docs" if resolved.app.docs_enabled else None,
        redoc_url="/redoc" if resolved.app.docs_enabled else None,
        openapi_url="/openapi.json" if resolved.app.docs_enabled else None,
        default_response_class=OrjsonResponse,
        lifespan=_build_lifespan(state),
    )
    setattr(app.state, STATE_ATTR, state)

    install_middleware(app, resolved)
    install_error_handlers(app)
    app.include_router(api_router, prefix="/v1")
    if resolved.obs.metrics_enabled:
        app.include_router(build_metrics_router(resolved.obs.metrics_path))

    return app


app = create_app()
