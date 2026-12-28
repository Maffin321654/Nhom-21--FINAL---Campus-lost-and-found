"""Dev host for the browser.

This is not a business service. It only serves the HTML/CSS/JS
and forwards /proxy/{user|item|claim}/... so the browser can
call the backends on one origin.
"""

import logging
import os
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

logger = logging.getLogger("frontend")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)

ROOT = Path(__file__).resolve().parent
TARGETS = {
    "user": os.getenv("USER_SERVICE_URL", "http://127.0.0.1:8001"),
    "item": os.getenv("ITEM_SERVICE_URL", "http://127.0.0.1:8002"),
    "claim": os.getenv("CLAIM_SERVICE_URL", "http://127.0.0.1:8003"),
}

app = FastAPI(title="Frontend host", docs_url=None, redoc_url=None, openapi_url=None)


@app.api_route(
    "/proxy/{service}/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
)
async def proxy(service: str, path: str, request: Request):
    base = TARGETS.get(service)
    if base is None:
        return JSONResponse(status_code=404, content={"detail": "Unknown service"})
    url = f"{base}/{path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"
    headers = {}
    for key in ("authorization", "content-type", "accept", "x-service-key"):
        if key in request.headers:
            headers[key] = request.headers[key]
    body = await request.body()
    try:
        async with httpx.AsyncClient() as client:
            upstream = await client.request(
                request.method,
                url,
                headers=headers,
                content=body if body else None,
                timeout=20.0,
            )
    except httpx.RequestError as exc:
        logger.error("Proxy to %s failed: %s", url, exc)
        return JSONResponse(status_code=503, content={"detail": "Service unavailable"})
    excluded = {"content-encoding", "transfer-encoding", "content-length", "connection"}
    out_headers = {
        key: value
        for key, value in upstream.headers.items()
        if key.lower() not in excluded
    }
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=out_headers,
        media_type=upstream.headers.get("content-type"),
    )


app.mount("/", StaticFiles(directory=str(ROOT), html=True), name="static")
