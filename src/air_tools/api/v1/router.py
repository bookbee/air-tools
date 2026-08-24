from __future__ import annotations

from fastapi import APIRouter

from air_tools.api.v1 import agents, system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(agents.router)
