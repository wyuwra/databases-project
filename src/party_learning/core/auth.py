import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import Request

from party_learning.core.config import get_settings

AUTH_COOKIE_NAME = "party_learning_auth"
HASH_ITERATIONS = 120_000


def hash_password(password: str, *, salt: str | None = None) -> str:
    password_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        password_salt.encode("utf-8"),
        HASH_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${HASH_ITERATIONS}${password_salt}${digest}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        algorithm, iterations_raw, salt, expected_digest = password_hash.split("$", 3)
    except ValueError:
        return False

    if algorithm != "pbkdf2_sha256":
        return False

    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        int(iterations_raw),
    ).hex()
    return hmac.compare_digest(digest, expected_digest)


def create_auth_cookie_value(
    *,
    account_id: int,
    learner_id: int,
    username: str,
    role: str,
) -> str:
    payload = {
        "account_id": account_id,
        "learner_id": learner_id,
        "username": username,
        "role": role,
        "issued_at": datetime.now(timezone.utc).isoformat(),
    }
    encoded_payload = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _sign(encoded_payload)
    return f"{encoded_payload}.{signature}"


def read_auth_cookie(request: Request) -> dict[str, Any] | None:
    value = request.cookies.get(AUTH_COOKIE_NAME)
    if not value or "." not in value:
        return None

    encoded_payload, signature = value.rsplit(".", 1)
    if not hmac.compare_digest(_sign(encoded_payload), signature):
        return None

    try:
        payload = json.loads(_b64decode(encoded_payload).decode("utf-8"))
    except Exception:
        return None

    required_keys = {"account_id", "learner_id", "username", "role"}
    if not required_keys.issubset(payload):
        return None
    return payload


def auth_context_processor(request: Request) -> dict[str, Any]:
    return {"current_account": read_auth_cookie(request)}


def _sign(value: str) -> str:
    secret = get_settings().secret_key.encode("utf-8")
    return hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)
