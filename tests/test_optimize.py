from __future__ import annotations

from deco_doctor.checks import optimize
from deco_doctor.model import Internet, Node, Snapshot, Wifi
from deco_doctor.policy import Policy

_INTERNET = Internet(
    status="online", wan_ipv4="203.0.113.5", gateway="203.0.113.1", conn_type="dhcp"
)
_WIFI = Wifi(host_2g=True, host_5g=True, guest_2g=False, guest_5g=False)


def _node(name: str, mac: str, role: str, parent: str, backhaul: str, sig5: int | None) -> Node:
    return Node(
        name=name,
        mac=mac,
        ip="",
        model="M4R",
        role=role,
        parent_mac=parent,
        firmware="1.0",
        hardware="M4R v2",
        internet_status="online",
        group_status="connected",
        backhaul=backhaul,
        signal_2g=None,
        signal_5g=sig5,
        oversized_firmware=False,
    )


def _snap(*nodes: Node) -> Snapshot:
    return Snapshot(
        host="https://192.168.68.1",
        captured_at="2025-06-01T00:00:00+00:00",
        clients=(),
        nodes=nodes,
        internet=_INTERNET,
        wifi=_WIFI,
    )


def test_wireless_chain_gets_a_rehome_hint() -> None:
    master = _node("Master", "AA:01", "master", "", "wired", None)
    relay = _node("Relay", "AA:02", "slave", "AA:01", "wireless", 3)
    leaf = _node("Leaf", "AA:03", "slave", "AA:02", "wireless", 2)  # chained off a wireless node
    findings = optimize.run(_snap(master, relay, leaf), Policy.default())
    assert len(findings) == 1
    assert findings[0].subject == "Leaf"
    assert "Master" in findings[0].detail  # suggests the wired anchor


def test_node_on_master_is_not_flagged() -> None:
    master = _node("Master", "AA:01", "master", "", "wired", None)
    leaf = _node("Leaf", "AA:03", "slave", "AA:01", "wireless", 2)  # already on the master
    assert optimize.run(_snap(master, leaf), Policy.default()) == []


def test_node_on_wired_node_is_not_flagged() -> None:
    master = _node("Master", "AA:01", "master", "", "wired", None)
    wired = _node("Wired", "AA:02", "slave", "AA:01", "wired", None)
    leaf = _node("Leaf", "AA:03", "slave", "AA:02", "wireless", 2)  # parent is wired-backed
    assert optimize.run(_snap(master, wired, leaf), Policy.default()) == []


def test_no_anchor_means_no_suggestion() -> None:
    master = _node("Master", "AA:01", "master", "", "wireless", None)  # unusual: wireless master
    relay = _node("Relay", "AA:02", "slave", "AA:01", "wireless", 3)
    leaf = _node("Leaf", "AA:03", "slave", "AA:02", "wireless", 2)
    # Master still counts as an anchor by role, so Leaf (off Relay) is flagged,
    # but if we drop the master role there is nothing to anchor to.
    orphan = _node("A", "AA:04", "slave", "AA:05", "wireless", 1)
    assert optimize.run(_snap(orphan), Policy.default()) == []
    # And the master-as-anchor path still works:
    assert len(optimize.run(_snap(master, relay, leaf), Policy.default())) == 1
