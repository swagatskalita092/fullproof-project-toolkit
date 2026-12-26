"""Application factory."""

from fastapi import FastAPI

from . import bookings, rooms, series, users
from .auth import KeyCache
from .config import database_path
from .db import init_db


def create_app(db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="Meeting room booking")
    app.state.db_path = db_path or database_path()
    app.state.key_cache = KeyCache()
    init_db(app.state.db_path)

    for module in (users, rooms, bookings, series):
        app.include_router(module.router)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app
