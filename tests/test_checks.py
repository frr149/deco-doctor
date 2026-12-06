from __future__ import annotations

import dataclasses

from deco_doctor.checks import run_all
from deco_doctor.model import Severity, Snapshot
from deco_doctor.policy import Policy


def test_healthy_has_no_findings(healthy: Snapshot, policy: Policy) -> None:
    assert run_all(healthy, policy) == []


def test_problems_trigger_expected_checks(problems: Snapshot, policy: Policy) -> None:
    findings = run_all(problems, policy)
    by_check: dict[str, list[str]] = {}
    for f in findings:
        by_check.setdefault(f.check, []).append(f.title)

    # The parental misassignment is the critical one (the real incident).
    parental = [f for f in findings if f.check == "parental"]
    assert len(parental) == 1
    assert parental[0].severity is Severity.CRITICAL
    assert "server-01" in parental[0].title

    assert "mesh" in by_check  # offline node + 2-hop node + duplicate name
    assert "firmware" in by_check  # version skew
    assert "wifi" in by_check  # guest enabled


def test_findings_sorted_most_serious_first(problems: Snapshot, policy: Policy) -> None:
    ranks = [f.severity.rank for f in run_all(problems, policy)]
    assert ranks == sorted(ranks)


def test_two_hop_node_flagged(problems: Snapshot, policy: Policy) -> None:
    titles = [f.title for f in run_all(problems, policy)]
    assert any("Attic" in t and "hops" in t for t in titles)


def test_offline_node_is_critical(problems: Snapshot, policy: Policy) -> None:
    crit = [f for f in run_all(problems, policy) if f.severity is Severity.CRITICAL]
    assert any("Studio" in f.title for f in crit)


def test_allowlist_respected(problems: Snapshot) -> None:
    # With server-01 NOT allowlisted, the parental finding disappears.
    permissive = Policy(unmanaged_allowlist=frozenset())
    parental = [f for f in run_all(problems, permissive) if f.check == "parental"]
    assert parental == []


def test_weak_5g_backhaul_flagged(problems: Snapshot, policy: Policy) -> None:
    signal = [f for f in run_all(problems, policy) if f.check == "signal"]
    assert any("Garage" in f.title for f in signal)


def test_wired_node_not_penalised_for_hops(problems: Snapshot, policy: Policy) -> None:
    hops = [f for f in run_all(problems, policy) if "hops" in f.title]
    assert all("Office" not in f.title for f in hops)  # Office is wired off master


def test_oversized_firmware_is_critical(problems: Snapshot, policy: Policy) -> None:
    bad_nodes = tuple(
        dataclasses.replace(n, oversized_firmware=(n.name == "Garage"))
        for n in problems.nodes
    )
    snap = dataclasses.replace(problems, nodes=bad_nodes)
    crit = [f for f in run_all(snap, policy) if f.severity is Severity.CRITICAL]
    assert any("oversized" in f.title.lower() and "Garage" in f.title for f in crit)
