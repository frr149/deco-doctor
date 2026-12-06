from __future__ import annotations

import dataclasses
import datetime as dt
from pathlib import Path

from deco_doctor.history import History, Prior, detect
from deco_doctor.model import Severity, Snapshot
from deco_doctor.policy import Policy

NOW = dt.datetime(2025, 6, 1, 12, 0, 0)


def _prior_from(snapshot: Snapshot, last_seen: dt.datetime) -> Prior:
    return Prior(
        device_last_seen={c.mac: last_seen for c in snapshot.clients},
        device_names={c.mac: c.name for c in snapshot.clients},
        node_macs=frozenset(n.mac for n in snapshot.nodes),
        node_names={n.mac: n.name for n in snapshot.nodes},
        node_parent={n.mac: n.parent_mac for n in snapshot.nodes},
        seeded=True,
    )


def test_first_run_is_silent(problems: Snapshot, policy: Policy) -> None:
    assert detect(Prior(), problems, policy, NOW) == []


def test_new_device_flagged(problems: Snapshot, policy: Policy) -> None:
    prior = _prior_from(problems, NOW)
    # Drop one device from what we knew -> it should read as new.
    newcomer = problems.clients[0]
    prior = dataclasses.replace(
        prior,
        device_last_seen={m: t for m, t in prior.device_last_seen.items() if m != newcomer.mac},
        device_names={m: n for m, n in prior.device_names.items() if m != newcomer.mac},
    )
    findings = detect(prior, problems, policy, NOW)
    assert any(f.check == "history" and "New device" in f.title for f in findings)


def test_absent_device_flagged(problems: Snapshot, policy: Policy) -> None:
    long_ago = NOW - dt.timedelta(days=30)
    prior = _prior_from(problems, long_ago)
    # Add a known, named device that is NOT in the current snapshot.
    prior = dataclasses.replace(
        prior,
        device_last_seen={**prior.device_last_seen, "99:99:99:99:99:99": long_ago},
        device_names={**prior.device_names, "99:99:99:99:99:99": "old-tablet"},
    )
    findings = detect(prior, problems, policy, NOW)
    assert any("old-tablet" in f.title and "not seen" in f.title for f in findings)


def test_vanished_node_is_warning(problems: Snapshot, policy: Policy) -> None:
    prior = _prior_from(problems, NOW)
    prior = dataclasses.replace(
        prior,
        node_macs=prior.node_macs | {"AA:00:00:00:00:99"},
        node_names={**prior.node_names, "AA:00:00:00:00:99": "Basement"},
    )
    findings = detect(prior, problems, policy, NOW)
    gone = [f for f in findings if "Basement" in f.title]
    assert gone and gone[0].severity is Severity.WARN


def test_rehomed_node_flagged(problems: Snapshot, policy: Policy) -> None:
    prior = _prior_from(problems, NOW)
    kitchen = problems.node_by_mac("AA:00:00:00:00:02")
    assert kitchen is not None
    prior = dataclasses.replace(
        prior, node_parent={**prior.node_parent, kitchen.mac: "AA:00:00:00:00:FF"}
    )
    findings = detect(prior, problems, policy, NOW)
    assert any("re-homed" in f.title and kitchen.name in f.title for f in findings)


def test_store_roundtrip_and_upsert(problems: Snapshot, tmp_path: Path) -> None:
    store = History(tmp_path / "h.db")
    assert store.load_prior().seeded is False

    store.record(problems, NOW)
    prior = store.load_prior()
    assert prior.seeded is True
    assert len(prior.device_last_seen) == len(problems.clients)

    # Second run updates last_seen and bumps times_seen (no duplicate rows).
    later = NOW + dt.timedelta(days=1)
    store.record(problems, later)
    prior2 = store.load_prior()
    assert len(prior2.device_last_seen) == len(problems.clients)
    assert prior2.device_last_seen[problems.clients[0].mac] == later
