"""Agent view: the shared payload encoded as TOON. Compact and deterministic,
for consumption by other agents/LLMs (the same role lql's agent output plays)."""

from __future__ import annotations

from ..model import Finding, Snapshot
from ..toon import encode
from ._serialize import to_payload


def render(snapshot: Snapshot, findings: list[Finding]) -> str:
    return encode(to_payload(snapshot, findings))
