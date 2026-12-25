from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.devices import router as devices_router
from app.api.v1.drivers import router as drivers_router
from app.api.v1.fleet import router as fleet_router
from app.api.v1.organizations import router as organizations_router
from app.api.v1.tracking import router as tracking_router
from app.api.v1.vehicles import router as vehicles_router

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(fleet_router)
api_v1_router.include_router(vehicles_router)
api_v1_router.include_router(drivers_router)
api_v1_router.include_router(devices_router)
api_v1_router.include_router(tracking_router)
api_v1_router.include_router(organizations_router)
