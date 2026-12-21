from fastapi import APIRouter

from app.api.v1.endpoints import (
    access_admin,
    accounts,
    analytics,
    auth,
    billing,
    buy_ahead,
    complaints,
    dashboard,
    demo,
    enquiries,
    health,
    inward,
    orders,
    pipeline,
    products,
    settings,
    setup,
    simulation,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(demo.router, tags=["demo"])
api_router.include_router(auth.router, tags=["auth"])
api_router.include_router(access_admin.router, tags=["access"])
api_router.include_router(settings.router, tags=["settings"])
api_router.include_router(products.router, tags=["products"])
api_router.include_router(inward.router, tags=["inward"])
api_router.include_router(orders.router, tags=["orders"])
api_router.include_router(setup.router, tags=["setup"])
api_router.include_router(enquiries.router, tags=["enquiries"])
api_router.include_router(pipeline.router, tags=["pipeline"])
api_router.include_router(simulation.router, tags=["simulation"])
api_router.include_router(dashboard.router, tags=["dashboard"])
api_router.include_router(billing.router, tags=["billing"])
api_router.include_router(complaints.router, tags=["complaints"])
api_router.include_router(analytics.router, tags=["analytics"])
api_router.include_router(accounts.router, tags=["accounts"])
api_router.include_router(buy_ahead.router, tags=["simulation"])
