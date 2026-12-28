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

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.core.config import settings
from app.core.security import hash_password
from app.db.session import Base, SessionLocal, engine
from app.models.user import User

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("user-service")


def seed_admin() -> None:
    db = SessionLocal()
    try:
        existing = (
            db.query(User).filter(User.username == settings.ADMIN_USERNAME).first()
        )
        if existing:
            return
        admin = User(
            username=settings.ADMIN_USERNAME,
            email=settings.ADMIN_EMAIL.lower(),
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            role="ADMIN",
            is_verified=True,
        )
        db.add(admin)
        db.commit()
        logger.info("Seeded admin account username=%s", settings.ADMIN_USERNAME)
    finally:
        db.close()


def ensure_columns() -> None:
    """Old databases were created before OTP. New accounts stay unverified."""
    with engine.begin() as conn:
        rows = conn.execute(text("PRAGMA table_info(users)")).fetchall()
        names = {row[1] for row in rows}
        if "is_verified" not in names:
            conn.execute(
                text(
                    "ALTER TABLE users ADD COLUMN is_verified "
                    "INTEGER NOT NULL DEFAULT 1"
                )
            )
            logger.info("Added users.is_verified; existing accounts stay verified")


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info("Starting %s database=%s", settings.SERVICE_NAME, settings.DB_PATH)
    Base.metadata.create_all(bind=engine)
    ensure_columns()
    seed_admin()
    yield
    logger.info("Shutting down %s", settings.SERVICE_NAME)


app = FastAPI(
    title="User Service",
    version="1.0.0",
    description=(
        "Owns user accounts for Campus Lost & Found. "
        "Issues JWT access tokens. Does not read any other service database."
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


app.include_router(auth_router)
app.include_router(users_router)


@app.get("/", include_in_schema=False)
def root():
    return {"service": settings.SERVICE_NAME, "docs": "/docs", "redoc": "/redoc"}


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": settings.SERVICE_NAME}
