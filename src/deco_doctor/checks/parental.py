"""Parental-control misassignment check.

This is the check that would have caught the real incident that motivated the
tool: infrastructure and adult devices (a server, the admin's phone) silently
placed under a kids' parental-control profile, which cut their traffic and
hijacked their DNS.

We cannot yet read the profile schedule/pause state from the M4R (that needs the
reverse-engineering spike), but every client already carries an ``owner_id``
linking it to a profile. A device that must stay unmanaged (per the user's
allowlist) but carries a non-default ``owner_id`` is almost always a mistake.
"""

from __future__ import annotations

from ..model import Finding, Severity, Snapshot
from ..policy import Policy

SLUG = "parental"


def run(snapshot: Snapshot, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    for client in snapshot.clients:
        if not client.owner_id or client.owner_id == policy.unmanaged_owner_id:
            continue
        if policy.is_allowlisted(client.name, client.mac):
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.CRITICAL,
                    title=(
                        f"'{client.name}' is under a parental-control profile"
                    ),
                    detail=(
                        f"This device is on the unmanaged allowlist but carries "
                        f"owner_id={client.owner_id!r}. A restricted profile can "
                        f"cut its traffic and redirect its DNS."
                    ),
                    action=(
                        "Remove the device from the parental-control profile in "
                        "the Deco app."
                    ),
                    subject=client.name,
                )
            )
    return findings
