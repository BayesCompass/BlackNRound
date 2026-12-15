from fastapi import APIRouter

from app.api.v1.endpoints import buy_ahead, enquiries, health, pipeline, setup, simulation

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(setup.router, tags=["setup"])
api_router.include_router(enquiries.router, tags=["enquiries"])
api_router.include_router(pipeline.router, tags=["pipeline"])
api_router.include_router(simulation.router, tags=["simulation"])
api_router.include_router(buy_ahead.router, tags=["simulation"])
