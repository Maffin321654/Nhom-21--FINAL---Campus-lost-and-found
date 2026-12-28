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

from app.api.claims import router as claims_router
from app.core.config import settings
from app.db.session import Base, engine
from app.models.claim import Claim  # noqa: F401

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("claim-service")


def ensure_claim_guard() -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_claim_active "
                "ON claims (claimant_id, item_id) "
                "WHERE status IN ('PENDING', 'APPROVED')"
            )
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s database=%s", settings.SERVICE_NAME, settings.DB_PATH)
    Base.metadata.create_all(bind=engine)
    ensure_claim_guard()
    yield
    logger.info("Shutting down %s", settings.SERVICE_NAME)


app = FastAPI(
    title="Claim Service",
    version="1.0.0",
    description=(
        "Owns claim requests. When a claim is approved, this service calls "
        "Item Service over REST to mark the item RESOLVED. "
        "If that call fails, the approval is rolled back."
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


app.include_router(claims_router)


@app.get("/", include_in_schema=False)
def root():
    return {"service": settings.SERVICE_NAME, "docs": "/docs", "redoc": "/redoc"}


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": settings.SERVICE_NAME}
