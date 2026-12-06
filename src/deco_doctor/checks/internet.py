"""Internet / WAN reachability checks."""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "internet"

_OK_STATUS = {"online", "connected"}


def run(snapshot: Snapshot, _policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    net = snapshot.internet

    if net.status and net.status not in _OK_STATUS and net.status != "?":
        findings.append(
            Finding(
                check=SLUG,
                severity=Severity.CRITICAL,
                title="The network has no internet connection",
                detail=f"Master reports internet_status={net.status!r}.",
                action="Check the modem/ONT and the WAN link on the master.",
            )
        )
    elif net.status in _OK_STATUS and not net.wan_ipv4:
        findings.append(
            Finding(
                check=SLUG,
                severity=Severity.WARN,
                title="WAN reports connected but has no IPv4 address",
                detail="The uplink may be mid-renewal or misconfigured.",
                action="Verify the WAN dial-up/DHCP settings on the master.",
            )
        )

    return findings
