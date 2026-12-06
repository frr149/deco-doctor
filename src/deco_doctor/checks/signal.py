"""Backhaul link-quality check.

The M4R reports a 0-3 bar ``signal_level`` per band for each node's link to its
parent (via the detailed device_list; see the endpoints spike). A node whose
*wireless* backhaul sits at the bottom of that scale is the mesh's bottleneck:
every node behind it shares that weak link.
"""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "signal"

_WEAK = 1  # 5 GHz bars <= this is a weak backhaul link


def run(snapshot: Snapshot, _policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    for node in snapshot.nodes:
        # Only wireless backhaul matters; wired and the master have no uplink signal.
        if node.role == "master" or node.backhaul != "wireless":
            continue
        level = node.signal_5g
        if level is None:
            continue
        if level <= _WEAK:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.WARN,
                    title=f"Node '{node.name}' has a weak 5 GHz backhaul ({level}/3)",
                    detail=(
                        "A weak backhaul throttles this node and everything behind "
                        "it. Bars run 0-3; 5 GHz carries the backhaul."
                    ),
                    action="Move it closer to its parent, or wire its backhaul.",
                    subject=node.name,
                )
            )
    return findings
