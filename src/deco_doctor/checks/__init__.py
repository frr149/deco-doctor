"""Check registry.

Each check is a pure ``run(snapshot, policy) -> list[Finding]``. ``run_all``
executes them in a stable order and returns findings sorted most-serious first.
"""

from __future__ import annotations

from collections.abc import Callable

from ..model import Finding, Snapshot
from ..policy import Policy
from . import firmware, internet, mesh, optimize, parental, signal, wifi

Check = Callable[[Snapshot, Policy], list[Finding]]

CHECKS: tuple[Check, ...] = (
    internet.run,
    mesh.run,
    signal.run,
    parental.run,
    firmware.run,
    optimize.run,
    wifi.run,
)


def sort_findings(findings: list[Finding]) -> list[Finding]:
    """Most-serious first, then stable by check and title."""
    return sorted(findings, key=lambda f: (f.severity.rank, f.check, f.title))


def run_all(snapshot: Snapshot, policy: Policy) -> list[Finding]:
    findings: list[Finding] = []
    for check in CHECKS:
        findings.extend(check(snapshot, policy))
    return sort_findings(findings)
