"""Shared, render-agnostic payload. The JSON and agent (TOON) views are just
two encodings of this structure, so they never drift apart."""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..toon import Json


def summary(findings: list[Finding]) -> dict[str, Json]:
    counts: dict[str, int] = {s.value: 0 for s in Severity}
    for finding in findings:
        counts[finding.severity.value] += 1
    return {
        "critical": counts[Severity.CRITICAL.value],
        "warn": counts[Severity.WARN.value],
        "info": counts[Severity.INFO.value],
    }


def to_payload(snapshot: Snapshot, findings: list[Finding]) -> dict[str, Json]:
    findings_rows: list[Json] = [
        {
            "severity": f.severity.value,
            "check": f.check,
            "subject": f.subject,
            "title": f.title,
            "action": f.action,
        }
        for f in findings
    ]
    node_rows: list[Json] = [
        {
            "name": n.name,
            "role": n.role,
            "parent": n.parent_mac,
            "backhaul": n.backhaul,
            "signal_5g": n.signal_5g,
            "firmware": n.firmware,
            "internet": n.internet_status,
        }
        for n in snapshot.nodes
    ]
    client_rows: list[Json] = [
        {
            "name": c.name,
            "ip": c.ip,
            "mac": c.mac,
            "band": c.band,
            "owner_id": c.owner_id,
            "random_mac": c.random_mac,
            "online": c.online,
        }
        for c in snapshot.clients
    ]
    return {
        "host": snapshot.host,
        "captured_at": snapshot.captured_at,
        "summary": summary(findings),
        "findings": findings_rows,
        "nodes": node_rows,
        "clients": client_rows,
    }


def exit_code(findings: list[Finding]) -> int:
    """0 = clean, 1 = warnings/info, 2 = at least one critical."""
    if any(f.severity is Severity.CRITICAL for f in findings):
        return 2
    return 1 if findings else 0
