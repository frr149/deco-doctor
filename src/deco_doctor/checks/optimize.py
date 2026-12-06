"""Topology optimization hints (heuristic, INFO-only).

The M4R reports the *current* backhaul quality of each node, not the RSSI a node
would get from a *different* parent, so the truly optimal tree cannot be
computed from the API. What we can do honestly and cheaply: spot a node on a
*wireless chain* -- wireless off a parent that is itself not wired-backed -- when
a wired-backed anchor (the master or any wired node) exists to re-home onto.
Re-homing cuts a wireless hop; whether the node is physically in range of the
anchor is the user's call, so this never rises above INFO.
"""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "optimize"


def _is_anchor(snapshot: Snapshot, mac: str) -> bool:
    """A good parent: the master, or a node on a wired backhaul."""
    node = snapshot.node_by_mac(mac)
    if node is None:
        return False
    return node.role == "master" or node.backhaul == "wired"


def run(snapshot: Snapshot, _policy: Policy) -> list[Finding]:
    anchors = [n for n in snapshot.nodes if n.role == "master" or n.backhaul == "wired"]
    if not anchors:
        return []  # nothing better to suggest
    anchor_names = ", ".join(sorted(n.name for n in anchors))

    findings: list[Finding] = []
    for node in snapshot.nodes:
        if node.backhaul != "wireless" or not node.parent_mac:
            continue
        if _is_anchor(snapshot, node.parent_mac):
            continue  # already hanging off a wired-backed / master parent
        parent = snapshot.node_by_mac(node.parent_mac)
        parent_name = parent.name if parent is not None else node.parent_mac
        findings.append(
            Finding(
                check=SLUG,
                severity=Severity.INFO,
                title=f"Node '{node.name}' could cut a wireless hop",
                detail=(
                    f"It is wireless off '{parent_name}', which is not wired-backed. "
                    f"If it is within range of a wired-backed unit ({anchor_names}), "
                    "re-homing there shortens the wireless path and its failure chain."
                ),
                action="If reachable, relocate it near a wired unit or wire its backhaul.",
                subject=node.name,
            )
        )
    return findings
