# /// script
# requires-python = ">=3.10"
# dependencies = ["tplinkrouterc6u>=5.45"]
# ///
"""Spike probe 2: confirm per-node signal in the detailed device_list, and read
the error envelopes of the promising security endpoints to judge crackability.

Node nicknames are personal; we print structure and signal numbers only, mapping
names to N0..N7 so the transcript stays shareable.
"""
from __future__ import annotations

import json
import subprocess
import warnings

from urllib3.exceptions import InsecureRequestWarning

warnings.simplefilter("ignore", InsecureRequestWarning)
from tplinkrouterc6u.client.deco import TPLinkDecoClient


def main() -> None:
    pw = subprocess.run(
        ["op", "read", "op://Vault/Item/field"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    c = TPLinkDecoClient("https://192.168.68.1", pw, username="admin",
                         verify_ssl=False, timeout=45)
    c.authorize()
    try:
        print("=== device_list detail: per-node signal/topology ===")
        r = c.request(
            "admin/device?form=device_list",
            json.dumps({"operation": "read", "params": {"detail": True}}),
        ) or {}
        for i, d in enumerate(r.get("device_list", [])):
            print(json.dumps({
                "n": f"N{i}",
                "role": d.get("role"),
                "signal_level": d.get("signal_level"),
                "connection_type": d.get("connection_type"),
                "inet_status": d.get("inet_status"),
                "inet_error_msg": d.get("inet_error_msg"),
                "oversized_firmware": d.get("oversized_firmware"),
                "topology": d.get("topology"),
                "has_parent": bool(d.get("previous")),
            }, ensure_ascii=False))

        print("\n=== error envelopes of security endpoints ===")
        probes = [
            ("wireless.guest.read", "admin/wireless?form=guest", {"operation": "read"}),
            ("wireless.wps.read", "admin/wireless?form=wps", {"operation": "read"}),
            ("network.dns.read", "admin/network?form=dns", {"operation": "read"}),
            ("network.lan.read", "admin/network?form=lan", {"operation": "read"}),
            ("cloud.account.read", "admin/cloud?form=account", {"operation": "read"}),
            ("wireless.guest.get", "admin/wireless?form=guest", {"operation": "get"}),
            ("fw.cloud.get", "admin/firmware?form=cloud", {"operation": "get"}),
        ]
        for label, path, body in probes:
            try:
                rr = c.request(path, json.dumps(body), ignore_errors=True)
            except Exception as exc:  # noqa: BLE001
                print(f"{label:24} EXC {str(exc)[:60]}")
                continue
            print(f"{label:24} {json.dumps(rr, ensure_ascii=False)[:160]}")
    finally:
        try:
            c.logout()
        except Exception:
            pass


if __name__ == "__main__":
    main()
