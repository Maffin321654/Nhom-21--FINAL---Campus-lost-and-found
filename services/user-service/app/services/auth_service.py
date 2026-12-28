import logging
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    generate_otp,
    hash_otp,
    hash_password,
    verify_otp,
    verify_password,
)
from app.core.mail import send_otp_email, smtp_configured
from app.models.user import OtpCode, User
from app.repositories.user_repository import UserRepository
from app.schemas.user import LoginRequest, RegisterRequest, RegisterResponse

logger = logging.getLogger("user-service")

OTP_MINUTES = 5


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def register(self, data: RegisterRequest) -> RegisterResponse:
        username = data.username.strip()
        email = str(data.email).lower().strip()
        if self.repo.get_by_username(username):
            raise HTTPException(status.HTTP_409_CONFLICT, "Username already exists")
        if self.repo.get_by_email(email):
            raise HTTPException(status.HTTP_409_CONFLICT, "Email already exists")
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(data.password),
            role="USER",
            is_verified=False,
        )
        self.db.add(user)
        self.db.flush()
        code = self._issue_otp(user)
        shown = self._deliver(user, code)
        logger.info("Registered user id=%s username=%s", user.id, user.username)
        return RegisterResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            role=user.role,
            is_verified=False,
            created_at=user.created_at,
            otp_required=True,
            demo_otp=shown,
            expires_in_seconds=OTP_MINUTES * 60,
        )

    def verify_otp(self, email: str, otp: str) -> User:
        user = self.repo.get_by_email(str(email).lower().strip())
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
        if user.is_verified:
            return user
        now = datetime.utcnow()
        row = (
            self.db.query(OtpCode)
            .filter(
                OtpCode.user_id == user.id,
                OtpCode.used.is_(False),
                OtpCode.expires_at > now,
            )
            .order_by(OtpCode.id.desc())
            .first()
        )
        if row is None or not verify_otp(otp, row.code_hash):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Invalid or expired OTP")
        row.used = True
        user.is_verified = True
        self.db.commit()
        self.db.refresh(user)
        logger.info("OTP verified user id=%s", user.id)
        return user

    def resend_otp(self, email: str) -> RegisterResponse:
        user = self.repo.get_by_email(str(email).lower().strip())
        if user is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
        if user.is_verified:
            raise HTTPException(status.HTTP_409_CONFLICT, "Account is already verified")
        code = self._issue_otp(user)
        shown = self._deliver(user, code)
        return RegisterResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            role=user.role,
            is_verified=False,
            created_at=user.created_at,
            otp_required=True,
            demo_otp=shown,
            expires_in_seconds=OTP_MINUTES * 60,
        )

    def login(self, data: LoginRequest) -> dict:
        identity = data.username.strip()
        user = self.repo.get_by_username(identity)
        if user is None and "@" in identity:
            user = self.repo.get_by_email(identity.lower())
        if user is None or not verify_password(data.password, user.password_hash):
            logger.info("Failed login for identity=%s", identity)
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED, "Invalid username or password"
            )
        if not user.is_verified:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Account is not verified. Enter the OTP first.",
            )
        token = create_access_token(
            user_id=user.id, username=user.username, role=user.role
        )
        logger.info("User logged in id=%s username=%s", user.id, user.username)
        return {"access_token": token, "token_type": "bearer", "user": user}

    def _issue_otp(self, user: User) -> str:
        code = generate_otp()
        now = datetime.utcnow()
        (
            self.db.query(OtpCode)
            .filter(OtpCode.user_id == user.id, OtpCode.used.is_(False))
            .update({OtpCode.used: True}, synchronize_session=False)
        )
        self.db.add(
            OtpCode(
                user_id=user.id,
                code_hash=hash_otp(code),
                expires_at=now + timedelta(minutes=OTP_MINUTES),
                used=False,
                created_at=now,
            )
        )
        self.db.commit()
        logger.info("OTP issued user_id=%s", user.id)
        return code

    def _deliver(self, user: User, code: str) -> str | None:
        if not smtp_configured():
            return code
        send_otp_email(user.email, code)
        return None
