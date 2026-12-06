"""Cross-run history: new devices, long-absent devices, and mesh changes.

The persistent store is a SQLite file, but accessed only through the SQLAlchemy
ORM — never raw SQL (enforced by the opengrep rules). The diff logic
(:func:`detect`) is a pure function over a :class:`Prior` snapshot of what we knew
and the current :class:`Snapshot`, so it is tested without a database.

Timestamps are stored as naive UTC for simplicity and compared as such.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .model import Finding, Severity, Snapshot
from .policy import Policy

SLUG = "history"


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class DeviceRow(Base):
    __tablename__ = "devices"

    mac: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(default="")
    first_seen: Mapped[dt.datetime]
    last_seen: Mapped[dt.datetime]
    times_seen: Mapped[int] = mapped_column(default=0)
    last_ip: Mapped[str] = mapped_column(default="")
    last_owner_id: Mapped[str] = mapped_column(default="")
    random_mac: Mapped[bool] = mapped_column(default=False)


class NodeRow(Base):
    __tablename__ = "nodes"

    mac: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(default="")
    first_seen: Mapped[dt.datetime]
    last_seen: Mapped[dt.datetime]
    last_parent: Mapped[str] = mapped_column(default="")
    last_signal_5g: Mapped[int | None] = mapped_column(default=None)


@dataclass(frozen=True)
class Prior:
    """What the store knew before this run."""

    device_last_seen: dict[str, dt.datetime] = field(default_factory=dict)
    device_names: dict[str, str] = field(default_factory=dict)
    node_macs: frozenset[str] = frozenset()
    node_names: dict[str, str] = field(default_factory=dict)
    node_parent: dict[str, str] = field(default_factory=dict)
    seeded: bool = False  # False when the store was empty (first run)


def detect(prior: Prior, snapshot: Snapshot, policy: Policy, now: dt.datetime) -> list[Finding]:
    """Compare what we knew (``prior``) with ``snapshot``. Pure."""
    findings: list[Finding] = []
    if not prior.seeded:
        # First run: nothing to compare against, just let the caller seed.
        return findings

    current_client_macs = {c.mac for c in snapshot.clients}
    for client in snapshot.clients:
        if client.mac not in prior.device_last_seen:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.INFO,
                    title=f"New device '{client.name}' ({client.mac})",
                    detail="First time this MAC is seen on the network.",
                    action="Confirm it is yours; if not, investigate.",
                    subject=client.name,
                )
            )

    for mac, last_seen in prior.device_last_seen.items():
        if mac in current_client_macs:
            continue
        name = prior.device_names.get(mac, "")
        days = (now - last_seen).days
        if name and name != "?" and days >= policy.absent_after_days:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.INFO,
                    title=f"'{name}' not seen for {days} days",
                    detail="A previously known device has been absent.",
                    action="Expected? If it was lost or retired, note it.",
                    subject=name,
                )
            )

    current_node_macs = {n.mac for n in snapshot.nodes}
    for mac in prior.node_macs:
        if mac not in current_node_macs:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.WARN,
                    title=f"Node '{prior.node_names.get(mac, mac)}' is gone",
                    detail="A mesh unit present before is no longer reporting.",
                    action="Check whether the unit is powered and online.",
                    subject=prior.node_names.get(mac, mac),
                )
            )

    for node in snapshot.nodes:
        old_parent = prior.node_parent.get(node.mac)
        if old_parent is not None and old_parent != node.parent_mac:
            findings.append(
                Finding(
                    check=SLUG,
                    severity=Severity.INFO,
                    title=f"Node '{node.name}' re-homed to a new parent",
                    detail=f"Parent changed from {old_parent or '(none)'} to "
                    f"{node.parent_mac or '(none)'}.",
                    action="Normal if you moved it; otherwise the mesh is unstable.",
                    subject=node.name,
                )
            )

    return findings


class History:
    """SQLite-backed store, accessed only through the ORM."""

    def __init__(self, db_path: Path | str) -> None:
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._engine = create_engine(f"sqlite:///{db_path}")
        Base.metadata.create_all(self._engine)

    def load_prior(self) -> Prior:
        with Session(self._engine) as session:
            devices = list(session.execute(select(DeviceRow)).scalars())
            nodes = list(session.execute(select(NodeRow)).scalars())
        return Prior(
            device_last_seen={d.mac: d.last_seen for d in devices},
            device_names={d.mac: d.name for d in devices},
            node_macs=frozenset(n.mac for n in nodes),
            node_names={n.mac: n.name for n in nodes},
            node_parent={n.mac: n.last_parent for n in nodes},
            seeded=bool(devices or nodes),
        )

    def record(self, snapshot: Snapshot, now: dt.datetime) -> None:
        with Session(self._engine) as session:
            for client in snapshot.clients:
                row = session.get(DeviceRow, client.mac)
                if row is None:
                    session.add(
                        DeviceRow(
                            mac=client.mac,
                            name=client.name,
                            first_seen=now,
                            last_seen=now,
                            times_seen=1,
                            last_ip=client.ip,
                            last_owner_id=client.owner_id,
                            random_mac=client.random_mac,
                        )
                    )
                else:
                    row.name = client.name
                    row.last_seen = now
                    row.times_seen += 1
                    row.last_ip = client.ip
                    row.last_owner_id = client.owner_id
                    row.random_mac = client.random_mac
            for node in snapshot.nodes:
                nrow = session.get(NodeRow, node.mac)
                if nrow is None:
                    session.add(
                        NodeRow(
                            mac=node.mac,
                            name=node.name,
                            first_seen=now,
                            last_seen=now,
                            last_parent=node.parent_mac,
                            last_signal_5g=node.signal_5g,
                        )
                    )
                else:
                    nrow.name = node.name
                    nrow.last_seen = now
                    nrow.last_parent = node.parent_mac
                    nrow.last_signal_5g = node.signal_5g
            session.commit()
