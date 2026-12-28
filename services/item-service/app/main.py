import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sqlalchemy import text

from app.api.items import router as items_router
from app.core.config import settings
from app.db.session import Base, engine
from app.models.item import Item  # noqa: F401  (register model)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("item-service")


def ensure_columns() -> None:
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(items)")).fetchall()
        names = {row[1] for row in rows}
        if names and "version" not in names:
            conn.execute(
                text("ALTER TABLE items ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
            )
            logger.info("Added items.version for optimistic resolve")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s database=%s", settings.SERVICE_NAME, settings.DB_PATH)
    Base.metadata.create_all(bind=engine)
    ensure_columns()
    yield
    logger.info("Shutting down %s", settings.SERVICE_NAME)


app = FastAPI(
    title="Item Service",
    version="1.0.0",
    description=(
        "Owns LOST and FOUND posts. "
        "Item status becomes RESOLVED only when Claim Service calls "
        "PUT /items/{id}/resolve with the service key."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    if isinstance(exc, HTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.include_router(items_router)


@app.get("/", include_in_schema=False)
def root():
    return {"service": settings.SERVICE_NAME, "docs": "/docs", "redoc": "/redoc"}


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": settings.SERVICE_NAME}
