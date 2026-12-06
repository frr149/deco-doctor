"""User policy: the small amount of local, personal configuration the checks
need in order to tell "expected" from "suspicious".

The policy is deliberately kept out of the shipped code and fixtures: it names
real devices, so it lives in a local TOML file the user owns. A permissive
default is used when no file is present.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast


@dataclass(frozen=True)
class Policy:
    # Device names or MACs that must never fall under a parental-control
    # profile (routers, servers, the admin's own phone). Matched case-insensitively
    # against both the client name and its MAC.
    unmanaged_allowlist: frozenset[str] = field(default_factory=frozenset)
    # The owner_id value that means "not governed by any profile". On the M4R the
    # default/owner bucket is "1".
    unmanaged_owner_id: str = "1"
    # Warn when a node sits more than this many *wireless* hops from the master
    # (wired links do not count).
    max_hops: int = 1
    # If True, an enabled guest network is reported as a finding.
    expect_guest_disabled: bool = True
    # A known, named device absent for at least this many days is reported.
    absent_after_days: int = 14

    @staticmethod
    def default() -> Policy:
        return Policy()

    @staticmethod
    def load(path: Path) -> Policy:
        """Load a policy from TOML, falling back to defaults for missing keys."""
        if not path.is_file():
            return Policy.default()
        with path.open("rb") as handle:
            raw: dict[str, object] = tomllib.load(handle)

        base = Policy.default()
        allow = raw.get("unmanaged_allowlist")
        if isinstance(allow, list):
            items = cast("list[object]", allow)
            allowlist = frozenset(str(item).strip().lower() for item in items)
        else:
            allowlist = base.unmanaged_allowlist
        owner = raw.get("unmanaged_owner_id", base.unmanaged_owner_id)
        max_hops = raw.get("max_hops", base.max_hops)
        guest = raw.get("expect_guest_disabled", base.expect_guest_disabled)
        absent = raw.get("absent_after_days", base.absent_after_days)
        return Policy(
            unmanaged_allowlist=allowlist,
            unmanaged_owner_id=str(owner),
            max_hops=max_hops if isinstance(max_hops, int) else base.max_hops,
            expect_guest_disabled=(
                guest if isinstance(guest, bool) else base.expect_guest_disabled
            ),
            absent_after_days=(
                absent if isinstance(absent, int) else base.absent_after_days
            ),
        )

    def is_allowlisted(self, name: str, mac: str) -> bool:
        return (
            name.strip().lower() in self.unmanaged_allowlist
            or mac.strip().lower() in self.unmanaged_allowlist
        )
