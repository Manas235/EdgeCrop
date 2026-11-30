from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.crops import router as crops_router
from app.api.routes.disease_detections import router as disease_detections_router
from app.api.routes.farms import router as farms_router
from app.api.routes.health import router as health_router


api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(farms_router)
api_router.include_router(crops_router)
api_router.include_router(disease_detections_router)
