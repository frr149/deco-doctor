"""Firmware consistency check.

Checking against the latest available firmware needs an online lookup the M4R
does not expose over its local API (see the reverse-engineering spike). What we
can do reliably from one snapshot is spot *skew*: nodes of the same hardware
running different firmware, which points at a stalled or partial update.
"""

from __future__ import annotations

from collections import defaultdict

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "firmware"


def run(snapshot: Snapshot, _policy: Policy) -> list[Finding]:
    by_hw: dict[str, set[str]] = defaultdict(set)
    for node in snapshot.nodes:
        by_hw[f"{node.model} {node.hardware}"].add(node.firmware)

    findings: list[Finding] = []
    for hardware, versions in sorted(by_hw.items()):
        if len(versions) > 1:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.WARN,
                    title=f"Firmware skew across {hardware} nodes",
                    detail="Versions present: " + ", ".join(sorted(versions)) + ".",
                    action="Finish the update so every unit runs the same build.",
                    subject=hardware,
                )
            )

    for node in snapshot.nodes:
        if node.oversized_firmware:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.CRITICAL,
                    title=f"Node '{node.name}' reports an oversized firmware",
                    detail="The firmware is too big for this unit's flash.",
                    action="Check TP-Link for a flash-fit build; the unit may be EOL.",
                    subject=node.name,
                )
            )
    return findings
