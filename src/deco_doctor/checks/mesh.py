"""Mesh health and topology checks."""

from __future__ import annotations

from collections import Counter

from ..model import Finding, Node, Severity, Snapshot
from ..policy import Policy

SLUG = "mesh"


def _wifi_hops(node: Node, by_mac: dict[str, Node]) -> int | None:
    """Number of *wireless* hops from ``node`` up to the master. Wired links do
    not count: a child of a wired node is one wifi hop deep, and a fully wired
    chain is zero. 0 for the master, None if the chain is broken or loops."""
    if node.role == "master":
        return 0
    seen: set[str] = set()
    current = node
    wifi = 0
    while current.role != "master":
        if current.mac in seen or not current.parent_mac:
            return None
        seen.add(current.mac)
        if current.backhaul == "wireless":
            wifi += 1
        parent = by_mac.get(current.parent_mac)
        if parent is None:
            return None
        current = parent
    return wifi


def run(snapshot: Snapshot, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    nodes = snapshot.nodes
    if not nodes:
        return findings
    by_mac = {node.mac: node for node in nodes}

    for node in nodes:
        if node.internet_status == "offline" or node.group_status not in (
            "connected",
            "?",
        ):
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.CRITICAL,
                    title=f"Node '{node.name}' is disconnected",
                    detail=(
                        f"inet_status={node.internet_status!r}, "
                        f"group_status={node.group_status!r}."
                    ),
                    action="Power-cycle the unit and check its backhaul link.",
                    subject=node.name,
                )
            )

    for node in nodes:
        hops = _wifi_hops(node, by_mac)
        if hops is None:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.WARN,
                    title=f"Node '{node.name}' has no valid path to the master",
                    detail="Its parent link is missing or forms a loop.",
                    action="Re-add the unit to the mesh.",
                    subject=node.name,
                )
            )
        elif hops > policy.max_hops:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.WARN,
                    title=f"Node '{node.name}' is {hops} wireless hops from the master",
                    detail=(
                        "Each wireless hop roughly halves backhaul throughput and "
                        f"adds latency (limit is {policy.max_hops}). Wired links "
                        "don't count."
                    ),
                    action="Move it closer or wire a link on its path to the master.",
                    subject=node.name,
                )
            )

    duplicates = [name for name, count in Counter(n.name for n in nodes).items() if count > 1]
    for name in sorted(duplicates):
        findings.append(
            Finding(
                check=SLUG,
                severity=Severity.INFO,
                title=f"{name!r} is used by more than one node",
                detail="Duplicate names make diagnostics and the app ambiguous.",
                action="Give each unit a unique name.",
                subject=name,
            )
        )

    return findings
