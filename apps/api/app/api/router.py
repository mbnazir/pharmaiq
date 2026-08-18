from fastapi import APIRouter

from app.modules.auth.router import router as auth_router
from app.modules.catalog.router import router as catalog_router
from app.modules.devices.router import router as devices_router
from app.modules.identity.router import router as identity_router
from app.modules.system.router import router as system_router

api_router = APIRouter()
api_router.include_router(system_router, tags=["system"])
api_router.include_router(auth_router, tags=["authentication"])
api_router.include_router(identity_router, tags=["users"])
api_router.include_router(devices_router, tags=["devices"])
api_router.include_router(catalog_router, tags=["catalog"])
