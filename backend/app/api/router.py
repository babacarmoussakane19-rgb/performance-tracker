from fastapi import APIRouter

from app.api.routes import analytics, auth, goals, habits, health, tracking

api_router = APIRouter(prefix="/api")
for module in (health, auth, habits, tracking, analytics, goals):
    api_router.include_router(module.router)
