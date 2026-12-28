import logging

import httpx
from fastapi import HTTPException

from app.clients.http_retry import call as call_other

logger = logging.getLogger("item-service")


class ClaimServiceClient:
    """Item Service asks Claim Service to drop claims. It never opens claims.db."""

    def __init__(self, base_url: str, service_key: str):
        self.base_url = base_url.rstrip("/")
        self.service_key = service_key

    def delete_for_item(self, item_id: int) -> None:
        url = f"{self.base_url}/claims/item/{item_id}"
        logger.info("Calling Claim Service DELETE /claims/item/%s", item_id)
        try:
            response = call_other(
                "claim-service",
                lambda: httpx.delete(
                    url,
                    headers={"X-Service-Key": self.service_key},
                    timeout=5.0,
                ),
            )
        except httpx.RequestError as exc:
            logger.error("Claim Service unreachable while deleting claims for item %s: %s", item_id, exc)
            raise HTTPException(
                status_code=503,
                detail="Claim Service is unavailable. Item was not deleted.",
            )
        if response.status_code >= 400:
            logger.error(
                "Claim Service delete failed status=%s body=%s",
                response.status_code,
                response.text,
            )
            raise HTTPException(
                status_code=503,
                detail="Claim Service failed to remove claims. Item was not deleted.",
            )
