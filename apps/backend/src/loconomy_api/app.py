from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine

from .observation_store import ObservationStore
from .observations import create_observation_router
from .region_store import postgis_region_reader
from .regions import RegionReader, create_region_router
from .settings import Settings

Probe = Callable[[], Awaitable[bool]]


def create_app(
    settings: Settings, *, probe: Probe | None = None, region_reader: RegionReader | None = None,
) -> FastAPI:
    engine = create_async_engine(
        settings.database_url(),
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=2500"},
        pool_pre_ping=True,
    )

    async def check_database() -> bool:
        # Confirm connectivity, spatial extension and one-time schema bootstrap.
        async with engine.connect() as connection:
            result = await connection.execute(
                text(
                    "SELECT PostGIS_Version() IS NOT NULL "
                    "AND EXISTS (SELECT 1 FROM alembic_version)"
                )
            )
            return bool(result.scalar_one())

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        del app
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="Loconomy API", lifespan=lifespan)
    readiness_probe = probe if probe is not None else check_database

    @app.get("/healthz", include_in_schema=False)
    async def liveness() -> dict[str, Literal["ok"]]:
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    async def readiness() -> JSONResponse:
        try:
            healthy = await readiness_probe()
        except (SQLAlchemyError, TimeoutError, OSError):
            healthy = False
        return JSONResponse(
            {"status": "ready" if healthy else "unavailable"},
            status_code=200 if healthy else 503,
            headers={"Cache-Control": "no-store"},
        )

    reader = region_reader if region_reader is not None else postgis_region_reader(engine)
    app.include_router(create_region_router(reader))
    app.include_router(create_observation_router(ObservationStore(engine)))
    return app


def create_api() -> FastAPI:
    return create_app(Settings())
