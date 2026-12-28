import logging
import smtplib
from email.message import EmailMessage

from fastapi import HTTPException, status

from app.core.config import settings

logger = logging.getLogger("user-service")


def smtp_configured() -> bool:
    return bool(settings.SMTP_USER and settings.SMTP_PASSWORD)


def send_otp_email(to_email: str, code: str) -> None:
    """Gửi mã 6 số vào Gmail của người đăng ký. Không ghi mã vào log."""
    message = EmailMessage()
    message["Subject"] = "Mã xác thực Campus Lost & Found"
    message["From"] = settings.SMTP_FROM or settings.SMTP_USER
    message["To"] = to_email
    message.set_content(
        "Xin chào,\n\n"
        f"Mã xác thực của bạn là: {code}\n"
        "Mã hết hạn sau 5 phút. Không gửi mã này cho người khác.\n\n"
        "Campus Lost & Found\n"
    )
    password = settings.SMTP_PASSWORD.replace(" ", "")
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            smtp.starttls()
            smtp.login(settings.SMTP_USER, password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.error("OTP email failed for %s: %s", to_email, type(exc).__name__)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Không gửi được email. Thử gửi mã mới sau một lát.",
        ) from exc
    logger.info("OTP email sent to %s", to_email)
