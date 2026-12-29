import base64
import hashlib
import logging
import threading
import time
from collections import defaultdict
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request

from app.config import settings

logger = logging.getLogger("marketmind.security")

_ENC_PREFIX = "enc:v1:"


def _fernet_instance() -> Fernet:
    raw_key = settings.LLM_ENCRYPTION_KEY
    if raw_key:
        try:
            # Accept direct 32-byte urlsafe base64 Fernet key if provided
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            digest = hashlib.sha256(f"marketmind-llm-custom:{raw_key}".encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))
    digest = hashlib.sha256(f"marketmind-llm-v1:{settings.SECRET_KEY}".encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt_secret(plaintext: str) -> str:
    value = (plaintext or "").strip()
    if not value:
        return ""
    if value.startswith(_ENC_PREFIX):
        return value
    token = _fernet_instance().encrypt(value.encode("utf-8")).decode("utf-8")
    return f"{_ENC_PREFIX}{token}"


def decrypt_secret(stored: Optional[str]) -> str:
    value = (stored or "").strip()
    if not value:
        return ""
    if not value.startswith(_ENC_PREFIX):
        # Backward compatibility for legacy unencrypted rows
        return value
    ciphertext = value[len(_ENC_PREFIX):]
    try:
        return _fernet_instance().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        logger.warning("Stored encrypted LLM API key could not be decrypted with the active key.")
        return ""


def mask_secret(stored: Optional[str]) -> str:
    plaintext = decrypt_secret(stored)
    if not plaintext:
        return ""
    if len(plaintext) <= 4:
        return "••••"
    return f"••••{plaintext[-4:]}"


class RateLimiter:
    """Thread-safe in-memory sliding-window rate limiter."""

    def __init__(self):
        self._lock = threading.Lock()
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str, max_attempts: int, window_seconds: int, message: str) -> None:
        if max_attempts <= 0:
            return
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            recent = [t for t in self._hits.get(key, []) if t > cutoff]
            self._hits[key] = recent
            if len(recent) >= max_attempts:
                retry_after = max(1, int(window_seconds - (now - recent[0])))
                raise HTTPException(
                    status_code=429,
                    detail=message,
                    headers={"Retry-After": str(retry_after)},
                )

    def record(self, key: str, window_seconds: int) -> None:
        now = time.time()
        cutoff = now - window_seconds
        with self._lock:
            recent = [t for t in self._hits.get(key, []) if t > cutoff]
            recent.append(now)
            self._hits[key] = recent

    def clear(self, key: str) -> None:
        with self._lock:
            self._hits.pop(key, None)

    def reset_all(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = RateLimiter()


def get_client_ip(request: Optional[Request]) -> str:
    if request is None:
        return "unknown"
    if settings.TRUST_PROXY_HEADERS:
        fwd = request.headers.get("x-forwarded-for", "").strip()
        if fwd:
            return fwd.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"
