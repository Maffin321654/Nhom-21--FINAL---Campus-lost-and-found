import logging

import httpx
from fastapi import HTTPException

from app.clients.http_retry import call as call_other

logger = logging.getLogger("claim-service")


class ItemServiceClient:
    """The only way Claim Service talks to items. No shared database."""

    def __init__(self, base_url: str, service_key: str):
        self.base_url = base_url.rstrip("/")
        self.service_key = service_key

    def get_item(self, item_id: int) -> dict:
        url = f"{self.base_url}/items/{item_id}"
        try:
            response = call_other("item-service", lambda: httpx.get(url, timeout=5.0))
        except httpx.RequestError as exc:
            logger.error("Item Service unreachable while reading item %s: %s", item_id, exc)
            raise HTTPException(status_code=503, detail="Item Service is unavailable")
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Item not found")
        if response.status_code >= 400:
            logger.error(
                "Item Service error status=%s body=%s",
                response.status_code,
                response.text,
            )
            raise HTTPException(status_code=503, detail="Item Service returned an error")
        return response.json()

    def resolve_item(self, item_id: int) -> dict:
        url = f"{self.base_url}/items/{item_id}/resolve"
        logger.info("Calling Item Service PUT /items/%s/resolve", item_id)
        try:
            response = call_other(
                "item-service",
                lambda: httpx.put(
                    url,
                    headers={"X-Service-Key": self.service_key},
                    timeout=5.0,
                ),
            )
        except httpx.RequestError as exc:
            logger.error("Item Service unreachable during resolve item %s: %s", item_id, exc)
            raise HTTPException(
                status_code=503,
                detail="Item Service is unavailable. Claim was not approved.",
            )
        if response.status_code == 404:
            raise HTTPException(status_code=404, detail="Item not found")
        if response.status_code == 409:
            detail = "Item could not be resolved"
            try:
                detail = response.json().get("detail", detail)
            except Exception:
                logger.error("Item Service 409 with a non-JSON body")
            raise HTTPException(status_code=409, detail=detail)
        if response.status_code >= 400:
            logger.error(
                "Item Service resolve failed status=%s body=%s",
                response.status_code,
                response.text,
            )
            raise HTTPException(
                status_code=503,
                detail="Item Service failed to resolve the item. Claim was not approved.",
            )
        return response.json()
