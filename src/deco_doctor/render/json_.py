"""JSON view: the shared payload, pretty-printed. For scripts."""

from __future__ import annotations

import json

from ..model import Finding, Snapshot
from ._serialize import to_payload


def render(snapshot: Snapshot, findings: list[Finding]) -> str:
    return json.dumps(to_payload(snapshot, findings), indent=2, ensure_ascii=False)
