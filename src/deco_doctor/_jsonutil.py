"""Small helpers to read untyped JSON (``dict[str, object]``) safely.

The Deco API and our fixtures are plain decoded JSON, so every value arrives as
``object``. These helpers narrow values explicitly, which keeps the parsing code
strict-type-clean without a single ``# type: ignore``.
"""

from __future__ import annotations

import base64
import binascii
from typing import cast


def as_dict(value: object) -> dict[str, object]:
    return cast("dict[str, object]", value) if isinstance(value, dict) else {}


def as_list(value: object) -> list[object]:
    return cast("list[object]", value) if isinstance(value, list) else []


def dicts(value: object) -> list[dict[str, object]]:
    """Return ``value`` as a list of dicts, dropping anything that is not one."""
    return [
        cast("dict[str, object]", item)
        for item in as_list(value)
        if isinstance(item, dict)
    ]


def get_str(data: dict[str, object], key: str, default: str = "") -> str:
    value = data.get(key)
    if isinstance(value, str):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return default


def get_bool(data: dict[str, object], key: str) -> bool | None:
    value = data.get(key)
    return value if isinstance(value, bool) else None


def get_int(data: dict[str, object], key: str) -> int | None:
    value = data.get(key)
    if isinstance(value, bool):
        return None
    return value if isinstance(value, int) else None


def decode_name(raw: str) -> str:
    """Deco encodes client names as base64 UTF-8; fall back to the raw string."""
    if not raw:
        return "?"
    try:
        decoded = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        return raw
    try:
        text = decoded.decode("utf-8")
    except UnicodeDecodeError:
        return raw
    return text or "?"


def normalize_mac(mac: str) -> str:
    return mac.upper().replace("-", ":")


def is_random_mac(mac: str) -> bool:
    """True when the MAC is locally administered (bit 0x02 of the first octet)."""
    if not mac:
        return False
    first = normalize_mac(mac).split(":")[0]
    try:
        return bool(int(first, 16) & 0x02)
    except ValueError:
        return False
