"""Wi-Fi exposure checks."""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "wifi"


def run(snapshot: Snapshot, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    if not policy.expect_guest_disabled:
        return findings

    guest_on = bool(snapshot.wifi.guest_2g) or bool(snapshot.wifi.guest_5g)
    if guest_on:
        bands = [
            name
            for name, on in (("2.4GHz", snapshot.wifi.guest_2g), ("5GHz", snapshot.wifi.guest_5g))
            if on
        ]
        findings.append(
            Finding(
                check=SLUG,
                severity=Severity.INFO,
                title="Guest Wi-Fi is enabled",
                detail="Active on: " + ", ".join(bands) + ".",
                action="Disable it if unused, or confirm client isolation is on.",
            )
        )
    return findings
