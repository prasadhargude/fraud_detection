"""
Security, Authentication, RBAC, Rate Limiting & Log Redaction (Phase 6H)
Implements environment-configured Bearer JWT (HS256) and API-Key authentication,
role-based access control (viewer < analyst < admin), WebSocket auth checks,
and sliding-window rate limiting on expensive endpoints.
"""
import os
import hmac
import time
import json
import base64
import hashlib
import threading
from collections import deque
from dataclasses import dataclass
from typing import Dict, Optional, Tuple, Deque
from fastapi import Request, HTTPException, WebSocket, Depends, status

from ..config import settings
from ..audit.logger import audit_logger

ROLE_HIERARCHY = {
    "viewer": 1,
    "analyst": 2,
    "admin": 3,
}


@dataclass(frozen=True)
class Principal:
    subject: str
    role: str
    auth_type: str


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def create_jwt(subject: str, role: str, secret: str, ttl_seconds: int = 3600) -> str:
    """Creates a signed HS256 JWT token using a caller-provided secret."""
    if not secret:
        raise ValueError("JWT secret must not be empty.")
    header = {"alg": "HS256", "typ": "JWT"}
    now = int(time.time())
    payload = {
        "sub": subject,
        "role": role.lower(),
        "iat": now,
        "exp": now + ttl_seconds,
    }
    h_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8"))
    p_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    return f"{h_b64}.{p_b64}.{_b64url_encode(sig)}"


def verify_jwt(token: str, secret: str) -> Dict[str, object]:
    """Verifies an HS256 JWT signature and expiration."""
    if not secret:
        raise ValueError("Server JWT secret is not configured.")
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Malformed JWT token.")
    h_b64, p_b64, s_b64 = parts
    signing_input = f"{h_b64}.{p_b64}".encode("ascii")
    expected_sig = hmac.new(secret.encode("utf-8"), signing_input, hashlib.sha256).digest()
    actual_sig = _b64url_decode(s_b64)
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid JWT signature.")
    payload = json.loads(_b64url_decode(p_b64).decode("utf-8"))
    exp = payload.get("exp")
    if exp is not None and int(exp) < int(time.time()):
        raise ValueError("JWT token has expired.")
    return payload


def is_auth_required() -> bool:
    return os.getenv("FRAUD_AUTH_REQUIRED", str(settings.auth_required)).lower() in ("1", "true", "yes")


def _get_jwt_secret() -> str:
    return os.getenv("FRAUD_JWT_SECRET", settings.jwt_secret)


def authenticate_credentials(
    authorization: Optional[str],
    api_key: Optional[str],
) -> Principal:
    """
    Validates supplied credentials or applies explicit local development mode if auth_required is False.
    Always validates credentials if provided, preventing spoofed or malformed tokens even in dev mode.
    """
    if api_key:
        configured_keys = settings.get_api_keys()
        for valid_key, role in configured_keys.items():
            if hmac.compare_digest(api_key, valid_key):
                return Principal(subject=f"apikey:{role}", role=role, auth_type="api_key")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if authorization:
        if not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid Authorization header scheme. Expected Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = authorization[7:].strip()
        try:
            payload = verify_jwt(token, _get_jwt_secret())
            role = str(payload.get("role", "viewer")).lower()
            if role not in ROLE_HIERARCHY:
                role = "viewer"
            return Principal(subject=str(payload.get("sub", "jwt_user")), role=role, auth_type="jwt")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Authentication failed: {exc}",
                headers={"WWW-Authenticate": "Bearer"},
            )

    if is_auth_required():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide Authorization: Bearer <token> or X-API-Key header.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return Principal(subject="local_dev", role="admin", auth_type="local_dev")


def get_current_principal(request: Request) -> Principal:
    return authenticate_credentials(
        authorization=request.headers.get("authorization"),
        api_key=request.headers.get("x-api-key"),
    )


def require_role(min_role: str):
    """Dependency factory enforcing RBAC role hierarchy."""
    min_level = ROLE_HIERARCHY.get(min_role.lower(), 1)

    def _checker(principal: Principal = Depends(get_current_principal)) -> Principal:
        user_level = ROLE_HIERARCHY.get(principal.role.lower(), 0)
        if user_level < min_level:
            audit_logger.warning(
                f"RBAC denied: subject={principal.subject} role={principal.role} required={min_role}"
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Role '{min_role}' or higher is required.",
            )
        return principal

    return _checker


async def verify_websocket_principal(websocket: WebSocket) -> Optional[Principal]:
    """Authenticates WebSocket connections via query token/api_key or headers."""
    auth_header = websocket.headers.get("authorization")
    api_key = websocket.headers.get("x-api-key") or websocket.query_params.get("api_key")
    token_param = websocket.query_params.get("token")
    if not auth_header and token_param:
        auth_header = f"Bearer {token_param}"

    try:
        return authenticate_credentials(authorization=auth_header, api_key=api_key)
    except HTTPException:
        await websocket.close(code=1008, reason="Unauthorized WebSocket connection")
        return None


def redact_sensitive_headers(headers: Dict[str, str]) -> Dict[str, str]:
    """Redacts secrets before structured logging."""
    sensitive = {"authorization", "x-api-key", "cookie", "set-cookie"}
    return {
        k: ("[REDACTED]" if k.lower() in sensitive else v)
        for k, v in headers.items()
    }


class SlidingWindowRateLimiter:
    """Thread-safe sliding-window rate limiter keyed by client IP and route bucket."""

    def __init__(self):
        self._buckets: Dict[Tuple[str, str], Deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, client_ip: str, bucket: str, limit_per_minute: int) -> Tuple[bool, int]:
        if limit_per_minute <= 0:
            return True, 0
        now = time.monotonic()
        cutoff = now - 60.0
        key = (client_ip, bucket)
        with self._lock:
            dq = self._buckets.get(key)
            if dq is None:
                dq = deque()
                self._buckets[key] = dq
            while dq and dq[0] < cutoff:
                dq.popleft()
            if len(dq) >= limit_per_minute:
                retry_after = max(1, int(60 - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self):
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()

