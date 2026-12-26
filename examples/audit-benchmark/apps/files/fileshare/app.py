"""Puts the application together."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import accounts, files, links, teams
from .config import Settings
from .database import Database
from .errors import ApiError
from .storage import BlobStorage


def handle_api_error(request: Request, error: ApiError) -> JSONResponse:
    return JSONResponse({"error": error.message}, status_code=error.status)


def handle_invalid_request(
    request: Request, error: RequestValidationError
) -> JSONResponse:
    """Say what is wrong without repeating the input, which may hold a password."""
    problems = [
        {"field": ".".join(str(part) for part in item["loc"]), "problem": item["msg"]}
        for item in error.errors()
    ]
    return JSONResponse(
        {"error": "invalid request", "problems": problems}, status_code=422
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    app = FastAPI(title="Team file sharing")
    app.state.settings = settings
    app.state.db = Database(settings.database_path)
    app.state.storage = BlobStorage(settings.storage_path)
    app.add_exception_handler(ApiError, handle_api_error)
    app.add_exception_handler(RequestValidationError, handle_invalid_request)
    for module in (accounts, teams, files, links):
        app.include_router(module.router)
    return app
