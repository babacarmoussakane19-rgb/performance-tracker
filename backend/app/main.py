import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.router import api_router
from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Personal Performance Tracker API",
    version="1.0.0",
    # Operation ids become readable names in the generated TypeScript types.
    generate_unique_id_function=lambda route: route.name,
)

if origins := get_settings().cors_origin_list:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )


@app.exception_handler(AppError)
def handle_app_error(_: Request, error: AppError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
    return JSONResponse({"detail": error.message}, error.status_code, headers)


@app.exception_handler(OperationalError)
def handle_database_outage(_: Request, error: OperationalError) -> JSONResponse:
    logger.error("Database unavailable: %s", error.orig)
    return JSONResponse({"detail": "The database is unavailable. Try again shortly."}, 503)


@app.get("/")
def root():
    return {"message": "Personal Performance Tracker API", "status": "running"}


app.include_router(api_router)
