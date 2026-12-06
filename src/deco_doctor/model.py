"""Typed data model for a Deco mesh snapshot and the findings derived from it.

Everything here is immutable and free of I/O so that checks can be pure
functions over a ``Snapshot`` and exercised with captured fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Severity(Enum):
    """Ordered finding severities. ``rank`` sorts most-serious first."""

    CRITICAL = "critical"
    WARN = "warn"
    INFO = "info"
    OK = "ok"

    @property
    def rank(self) -> int:
        order = {
            Severity.CRITICAL: 0,
            Severity.WARN: 1,
            Severity.INFO: 2,
            Severity.OK: 3,
        }
        return order[self]


@dataclass(frozen=True)
class Client:
    """A device seen on the LAN."""

    name: str
    ip: str
    mac: str
    band: str  # "wired", "2.4GHz", "5GHz", "6GHz" or "?"
    online: bool
    random_mac: bool
    # Parental-control profile the device is assigned to. The default/unmanaged
    # bucket is a well-known id (see Policy.unmanaged_owner_id); anything else
    # means the device is governed by a created profile.
    owner_id: str
    kind: str  # vendor/type hint reported by the router, e.g. "laptop"


@dataclass(frozen=True)
class Node:
    """A Deco unit in the mesh."""

    name: str
    mac: str
    ip: str
    model: str
    role: str  # "master" or "slave"
    parent_mac: str  # "" for the master
    firmware: str
    hardware: str
    internet_status: str  # "online" / "offline"
    group_status: str  # "connected" / ...
    backhaul: str  # "wired", "wireless" or "?"
    # Backhaul link quality to the parent, as a 0-3 bar level per band (the M4R
    # does not report dBm). None when not reported. Meaningless for wired/master.
    signal_2g: int | None
    signal_5g: int | None
    oversized_firmware: bool  # firmware too big for this unit's flash


@dataclass(frozen=True)
class Internet:
    """WAN / internet state of the whole network, as the master reports it."""

    status: str  # "online", "offline", "?" ...
    wan_ipv4: str
    gateway: str
    conn_type: str


@dataclass(frozen=True)
class Wifi:
    """Enable flags for the radios we care about (None = not reported)."""

    host_2g: bool | None
    host_5g: bool | None
    guest_2g: bool | None
    guest_5g: bool | None


@dataclass(frozen=True)
class Snapshot:
    """A single point-in-time, read-only observation of the mesh."""

    host: str
    captured_at: str  # ISO-8601 UTC
    clients: tuple[Client, ...]
    nodes: tuple[Node, ...]
    internet: Internet
    wifi: Wifi

    def node_by_mac(self, mac: str) -> Node | None:
        for node in self.nodes:
            if node.mac == mac:
                return node
        return None

    @property
    def master(self) -> Node | None:
        for node in self.nodes:
            if node.role == "master":
                return node
        return None


@dataclass(frozen=True)
class Finding:
    """One diagnostic result. ``check`` is the slug of the check that raised it."""

    check: str
    severity: Severity
    title: str  # what is wrong, one line
    detail: str  # why it matters
    action: str  # suggested remediation (never performed automatically)
    subject: str = ""  # the device/node it concerns, if any
