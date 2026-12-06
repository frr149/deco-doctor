from __future__ import annotations

from deco_doctor.model import Snapshot


def test_counts(problems: Snapshot) -> None:
    assert len(problems.nodes) == 8
    assert len(problems.clients) == 3
    assert problems.master is not None
    assert problems.master.name == "Hub"


def test_base64_name_decoded(problems: Snapshot) -> None:
    names = {c.name for c in problems.clients}
    assert "server-01" in names
    assert "Alice phone" in names


def test_random_mac_detected(problems: Snapshot) -> None:
    plug = next(c for c in problems.clients if c.name == "smart-plug")
    assert plug.random_mac is True
    server = next(c for c in problems.clients if c.name == "server-01")
    assert server.random_mac is False


def test_backhaul(problems: Snapshot) -> None:
    office = problems.node_by_mac("AA:00:00:00:00:03")
    kitchen = problems.node_by_mac("AA:00:00:00:00:02")
    assert office is not None and office.backhaul == "wired"
    assert kitchen is not None and kitchen.backhaul == "wireless"


def test_internet_parsed(problems: Snapshot) -> None:
    assert problems.internet.status == "online"
    assert problems.internet.wan_ipv4 == "198.51.100.2"
    assert problems.wifi.guest_2g is True


def test_signal_level_parsed(problems: Snapshot) -> None:
    garage = problems.node_by_mac("AA:00:00:00:00:05")
    assert garage is not None
    assert garage.signal_5g == 1  # weak 5 GHz backhaul
    assert garage.oversized_firmware is False
