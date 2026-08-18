import base64
import binascii
import hashlib
import hmac
import json

from app.core.config import get_settings


def encode_cursor(values: dict[str, str]) -> str:
    payload = json.dumps(values, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(
        get_settings().secret_key.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).digest()
    return base64.urlsafe_b64encode(payload + signature).decode("ascii").rstrip("=")


def decode_cursor(cursor: str, required_keys: set[str]) -> dict[str, str]:
    try:
        padding = "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(cursor + padding)
        if len(raw) <= hashlib.sha256().digest_size:
            raise ValueError
        payload = raw[: -hashlib.sha256().digest_size]
        signature = raw[-hashlib.sha256().digest_size :]
        expected = hmac.new(
            get_settings().secret_key.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        values = json.loads(payload)
        if (
            not isinstance(values, dict)
            or set(values) != required_keys
            or not all(isinstance(value, str) for value in values.values())
        ):
            raise ValueError
        return values
    except (ValueError, TypeError, binascii.Error, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError("Invalid pagination cursor") from exc
