"""A small TOON (Token-Oriented Object Notation) encoder.

TOON is a compact, deterministic, LLM-friendly encoding of the JSON data model.
Uniform arrays of objects declare their length and fields once and then stream
rows, which is exactly the shape of a findings list. We implement the core
subset we emit rather than depend on a third-party package, mirroring how the
``lql`` tool ships its own encoder.

Reference: https://github.com/toon-format/spec
"""

from __future__ import annotations

from typing import TypeAlias, TypeGuard

Json: TypeAlias = "str | int | float | bool | None | list[Json] | dict[str, Json]"
Scalar: TypeAlias = "str | int | float | bool | None"

_INDENT = "  "
_DELIM = ","
# Only the active delimiter (comma) and structural/control characters force
# quoting; ':' and '|' are safe in comma-delimited scope, so URLs, IPs and MACs
# stay unquoted and compact.
_SPECIAL = set(',"\\\n\r\t')
_LITERALS = {"true", "false", "null"}


def encode(value: dict[str, Json]) -> str:
    """Encode a JSON-shaped object to TOON text (no trailing newline)."""
    return "\n".join(_object_lines(value, 0))


def _quote(text: str) -> str:
    needs = (
        text == ""
        or text != text.strip()
        or any(ch in _SPECIAL for ch in text)
        or text.lower() in _LITERALS
        or _looks_numeric(text)
    )
    if not needs:
        return text
    escaped = (
        text.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def _looks_numeric(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _scalar(value: Scalar) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return _quote(value)


def _is_scalar(value: Json) -> TypeGuard[Scalar]:
    return value is None or isinstance(value, (str, int, float, bool))


def _uniform_fields(rows: list[Json]) -> list[str] | None:
    """If every item is a dict with the same scalar-only keys, return the field
    order; otherwise None (caller falls back to an expanded list)."""
    if not rows or not all(isinstance(r, dict) for r in rows):
        return None
    first = rows[0]
    assert isinstance(first, dict)
    fields = list(first.keys())
    field_set = set(fields)
    for row in rows:
        assert isinstance(row, dict)
        if set(row.keys()) != field_set:
            return None
        if not all(_is_scalar(v) for v in row.values()):
            return None
    return fields


def _object_lines(obj: dict[str, Json], depth: int) -> list[str]:
    pad = _INDENT * depth
    lines: list[str] = []
    for key, value in obj.items():
        token = _quote(key)
        if isinstance(value, dict):
            if value:
                lines.append(f"{pad}{token}:")
                lines.extend(_object_lines(value, depth + 1))
            else:
                lines.append(f"{pad}{token}:")
        elif isinstance(value, list):
            lines.extend(_array_lines(token, value, depth))
        else:
            lines.append(f"{pad}{token}: {_scalar(value)}")
    return lines


def _array_lines(token: str, rows: list[Json], depth: int) -> list[str]:
    pad = _INDENT * depth
    if not rows:
        return [f"{pad}{token}[0]:"]

    if all(_is_scalar(r) for r in rows):
        inline = _DELIM.join(_scalar(r) for r in rows if _is_scalar(r))
        return [f"{pad}{token}[{len(rows)}]: {inline}"]

    fields = _uniform_fields(rows)
    if fields is not None:
        header = f"{pad}{token}[{len(rows)}]{{{_DELIM.join(fields)}}}:"
        lines = [header]
        row_pad = _INDENT * (depth + 1)
        for row in rows:
            assert isinstance(row, dict)
            cells = [_scalar_cell(row[name]) for name in fields]
            lines.append(row_pad + _DELIM.join(cells))
        return lines

    # Fallback: expanded list of heterogeneous items.
    lines = [f"{pad}{token}[{len(rows)}]:"]
    item_pad = _INDENT * (depth + 1)
    for row in rows:
        if isinstance(row, dict):
            lines.append(f"{item_pad}-")
            lines.extend(_object_lines(row, depth + 2))
        elif isinstance(row, list):
            lines.extend(_array_lines("-", row, depth + 1))
        else:
            lines.append(f"{item_pad}- {_scalar(row)}")
    return lines


def _scalar_cell(value: Json) -> str:
    assert _is_scalar(value)
    return _scalar(value)
