from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.user import (
    LoginRequest,
    RegisterRequest,
    RegisterResponse,
    ResendOtpRequest,
    TokenResponse,
    UserPublic,
    VerifyOtpRequest,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=RegisterResponse, status_code=201)
async def register(
    user: RegisterRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return AuthService(db).register(user)


@router.post("/verify-otp", response_model=UserPublic)
async def verify_otp(
    body: VerifyOtpRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return AuthService(db).verify_otp(str(body.email), body.otp)


@router.post("/resend-otp", response_model=RegisterResponse)
async def resend_otp(
    body: ResendOtpRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return AuthService(db).resend_otp(str(body.email))


@router.post("/login", response_model=TokenResponse)
async def login(
    form: LoginRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return AuthService(db).login(form)
