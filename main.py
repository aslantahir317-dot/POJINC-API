from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
from typing import Any

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse

APP_NAME = "POJINC API"
SIGNING_SECRET = os.getenv("POJINC_SIGNING_SECRET", "")
ADMIN_KEY = os.getenv("POJINC_ADMIN_KEY", "")
UPSTREAM_BASE_URL = os.getenv("UPSTREAM_BASE_URL", "").rstrip("/")
UPSTREAM_API_KEY = os.getenv("UPSTREAM_API_KEY", "")
UPSTREAM_MODEL = os.getenv("UPSTREAM_MODEL", "")

app = FastAPI(title=APP_NAME, version="0.1.0")


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def create_api_key() -> str:
    if not SIGNING_SECRET:
        raise HTTPException(status_code=503, detail="POJINC_SIGNING_SECRET is not configured")
    token = secrets.token_urlsafe(32)
    signature = hmac.new(SIGNING_SECRET.encode(), token.encode(), hashlib.sha256).digest()
    return "pja_" + _b64(token.encode() + b"." + signature)


def valid_api_key(value: str) -> bool:
    if not SIGNING_SECRET or not value.startswith("pja_"):
        return False
    try:
        raw = _unb64(value[4:])
        token, signature = raw.rsplit(b".", 1)
        expected = hmac.new(SIGNING_SECRET.encode(), token, hashlib.sha256).digest()
        return hmac.compare_digest(signature, expected)
    except (ValueError, TypeError):
        return False


def require_api_key(authorization: str | None) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing Bearer API key")
    key = authorization[7:].strip()
    if not valid_api_key(key):
        raise HTTPException(status_code=401, detail="Invalid API key")


@app.get("/")
async def root() -> dict[str, str]:
    return {"name": APP_NAME, "status": "online", "docs": "/docs"}


@app.get("/health")
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "POJINC",
        "model_configured": str(bool(UPSTREAM_BASE_URL and UPSTREAM_MODEL)).lower(),
    }


@app.post("/admin/keys")
async def issue_key(x_admin_key: str | None = Header(default=None)) -> dict[str, str]:
    if not ADMIN_KEY or not x_admin_key or not hmac.compare_digest(x_admin_key, ADMIN_KEY):
        raise HTTPException(status_code=401, detail="Invalid admin key")
    return {
        "api_key": create_api_key(),
        "warning": "Copy this key now. It is not stored and cannot be recovered.",
    }


@app.get("/v1/models")
async def models(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    require_api_key(authorization)
    if not UPSTREAM_BASE_URL or not UPSTREAM_MODEL:
        return {"object": "list", "data": []}
    return {
        "object": "list",
        "data": [{"id": UPSTREAM_MODEL, "object": "model", "owned_by": "pojinc"}],
    }


@app.post("/v1/chat/completions")
async def chat_completions(
    request: Request,
    authorization: str | None = Header(default=None),
) -> JSONResponse:
    require_api_key(authorization)
    if not UPSTREAM_BASE_URL or not UPSTREAM_MODEL:
        raise HTTPException(
            status_code=503,
            detail="No model is connected yet. Configure UPSTREAM_BASE_URL and UPSTREAM_MODEL.",
        )

    try:
        payload = await request.json()
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Request body must be valid JSON")

    if not isinstance(payload, dict) or not isinstance(payload.get("messages"), list):
        raise HTTPException(status_code=400, detail="A messages array is required")

    payload["model"] = UPSTREAM_MODEL
    headers = {"Content-Type": "application/json"}
    if UPSTREAM_API_KEY:
        headers["Authorization"] = f"Bearer {UPSTREAM_API_KEY}"

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
            response = await client.post(
                f"{UPSTREAM_BASE_URL}/chat/completions",
                json=payload,
                headers=headers,
            )
        return JSONResponse(
            status_code=response.status_code,
            content=response.json() if response.content else {},
        )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="The model server timed out")
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Could not connect to the model server")
    except ValueError:
        raise HTTPException(status_code=502, detail="The model server returned invalid JSON")
