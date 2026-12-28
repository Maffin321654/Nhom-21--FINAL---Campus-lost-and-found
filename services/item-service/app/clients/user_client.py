import logging

import httpx
from fastapi import HTTPException

from app.clients.http_retry import call as call_other

logger = logging.getLogger("item-service")


class UserServiceClient:
    """Read-only client. Item Service never opens the user database."""

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def get_user(self, user_id: int, authorization: str) -> dict:
        url = f"{self.base_url}/users/{user_id}"
        try:
            response = call_other(
                "user-service",
                lambda: httpx.get(
                    url, headers={"Authorization": authorization}, timeout=5.0
                ),
            )
        except httpx.RequestError as exc:
            logger.error("User Service unreachable: %s", exc)
            raise HTTPException(status_code=503, detail="User Service is unavailable")
        if response.status_code == 404:
            raise HTTPException(status_code=401, detail="Invalid user")
        if response.status_code == 401:
            raise HTTPException(status_code=401, detail="Invalid or expired token")
        if response.status_code >= 400:
            logger.error(
                "User Service error status=%s body=%s",
                response.status_code,
                response.text,
            )
            raise HTTPException(
                status_code=503, detail="User Service returned an error"
            )
        return response.json()
