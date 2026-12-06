"""Collecting a snapshot from the live router, and parsing a raw capture into
the typed model.

The two halves are kept apart on purpose:

* :func:`parse_snapshot` is pure. It turns a raw capture (decoded JSON, exactly
  as the router returns it) into a :class:`Snapshot`. Tests drive it with
  anonymized fixtures.
* :func:`fetch_raw` does the I/O: it opens one authenticated, read-only session
  and returns the same raw-capture shape. It is the only code that imports the
  TP-Link library.
"""

from __future__ import annotations

import contextlib
import datetime as dt
import json
import warnings
from typing import Any, cast

from . import _jsonutil as J
from .model import Client, Internet, Node, Snapshot, Wifi

# A raw capture is the decoded JSON we persist in fixtures and feed to the parser.
RawCapture = dict[str, object]


def _band(wire_type: str, connection_type: str) -> str:
    if wire_type == "wired":
        return "wired"
    if connection_type.startswith("band2"):
        return "2.4GHz"
    if connection_type.startswith("band5"):
        return "5GHz"
    if connection_type.startswith("band6"):
        return "6GHz"
    return "?"


def _parse_client(raw: dict[str, object]) -> Client:
    mac = J.normalize_mac(J.get_str(raw, "mac"))
    return Client(
        name=J.decode_name(J.get_str(raw, "name")),
        ip=J.get_str(raw, "ip"),
        mac=mac,
        band=_band(J.get_str(raw, "wire_type"), J.get_str(raw, "connection_type")),
        online=bool(J.get_bool(raw, "online")),
        random_mac=J.is_random_mac(mac),
        owner_id=J.get_str(raw, "owner_id"),
        kind=J.get_str(raw, "client_type", "?"),
    )


def _node_backhaul(raw: dict[str, object]) -> str:
    conn = J.as_list(raw.get("connection_type"))
    labels = [item for item in conn if isinstance(item, str)]
    if labels == ["wired"]:
        return "wired"
    if labels:
        return "wireless"
    # The master reports no connection_type (it is the root).
    return "wired" if J.get_str(raw, "role") == "master" else "?"


def _signal(raw: dict[str, object], band: str) -> int | None:
    """Read one band's 0-3 bar level from the ``signal_level`` object. The M4R
    reports the digits as strings ('0'..'3')."""
    level = J.as_dict(raw.get("signal_level"))
    text = J.get_str(level, band)
    if not text:
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _parse_node(raw: dict[str, object]) -> Node:
    return Node(
        name=J.get_str(raw, "nickname", "?"),
        mac=J.normalize_mac(J.get_str(raw, "mac")),
        ip=J.get_str(raw, "device_ip"),
        model=J.get_str(raw, "device_model", "?"),
        role=J.get_str(raw, "role", "slave"),
        parent_mac=J.normalize_mac(J.get_str(raw, "previous")),
        firmware=J.get_str(raw, "software_ver", "?"),
        hardware=J.get_str(raw, "hardware_ver", "?"),
        internet_status=J.get_str(raw, "inet_status", "?"),
        group_status=J.get_str(raw, "group_status", "?"),
        backhaul=_node_backhaul(raw),
        signal_2g=_signal(raw, "band2_4"),
        signal_5g=_signal(raw, "band5"),
        oversized_firmware=bool(J.get_bool(raw, "oversized_firmware")),
    )


def _parse_internet(status: dict[str, object]) -> Internet:
    return Internet(
        status=J.get_str(status, "internet_status", "?"),
        wan_ipv4=J.get_str(status, "wan_ipv4_addr"),
        gateway=J.get_str(status, "wan_ipv4_gateway"),
        conn_type=J.get_str(status, "conn_type"),
    )


def _parse_wifi(status: dict[str, object]) -> Wifi:
    return Wifi(
        host_2g=J.get_bool(status, "wifi_2g_enable"),
        host_5g=J.get_bool(status, "wifi_5g_enable"),
        guest_2g=J.get_bool(status, "guest_2g_enable"),
        guest_5g=J.get_bool(status, "guest_5g_enable"),
    )


def parse_snapshot(capture: RawCapture) -> Snapshot:
    """Turn a raw capture into a typed, immutable snapshot (pure)."""
    clients = tuple(
        _parse_client(c) for c in J.dicts(capture.get("client_list"))
    )
    nodes = tuple(_parse_node(n) for n in J.dicts(capture.get("device_list")))
    status = J.as_dict(capture.get("status"))
    return Snapshot(
        host=J.get_str(capture, "host", "?"),
        captured_at=J.get_str(capture, "captured_at"),
        clients=clients,
        nodes=nodes,
        internet=_parse_internet(status),
        wifi=_parse_wifi(status),
    )


def fetch_raw(host: str, password: str, username: str, timeout: int) -> RawCapture:
    """Open one read-only session and return a raw capture.

    This is the only function that talks to the router or imports the TP-Link
    client. It never writes to the device.
    """
    warnings.filterwarnings("ignore", message="Unverified HTTPS request")
    from tplinkrouterc6u.client.deco import TPLinkDecoClient

    # The library ships no type information; confine it to this function and
    # treat its surface as Any, then hand the plain dicts to the typed parser.
    client = cast(Any, TPLinkDecoClient)(
        host, password, username=username, verify_ssl=False, timeout=timeout
    )
    client.authorize()
    try:
        client_list = client.request(
            "admin/client?form=client_list",
            json.dumps({"operation": "read", "params": {"device_mac": "default"}}),
        )
        device_list = client.request(
            "admin/device?form=device_list",
            # 'detail' is what makes the firmware return per-node signal_level,
            # topology and oversized_firmware (see the endpoints spike).
            json.dumps({"operation": "read", "params": {"detail": True}}),
        )
        status = _collect_status(client)
    finally:
        with contextlib.suppress(Exception):
            client.logout()

    captured_at = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
    return {
        "host": host,
        "captured_at": captured_at,
        "client_list": J.as_dict(client_list).get("client_list", []),
        "device_list": J.as_dict(device_list).get("device_list", []),
        "status": status,
    }


def _collect_status(client: Any) -> dict[str, object]:
    """Read WAN and wifi flags via the library's typed Status object."""
    status_obj: Any = client.get_status()
    fields = (
        "internet_status",
        "wan_ipv4_addr",
        "wan_ipv4_gateway",
        "conn_type",
        "wifi_2g_enable",
        "wifi_5g_enable",
        "guest_2g_enable",
        "guest_5g_enable",
    )
    out: dict[str, object] = {}
    for name in fields:
        value: object = getattr(status_obj, name, None)
        if value is not None:
            out[name] = value if isinstance(value, bool) else str(value)
    return out
