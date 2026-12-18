from fastapi import APIRouter

from app.api.routes.auth import router as auth_router
from app.api.routes.investigations import router as investigations_router
from app.api.routes.reports import router as reports_router

api_router = APIRouter()
api_router.include_router(auth_router)
api_router.include_router(investigations_router)
api_router.include_router(reports_router)
