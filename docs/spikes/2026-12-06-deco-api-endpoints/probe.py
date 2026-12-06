# /// script
# requires-python = ">=3.10"
# dependencies = ["tplinkrouterc6u>=5.45"]
# ///
"""Disposable spike probe: classify Deco M4R local endpoints (read-only).

Classification per (path, body):
  DATA   -> JSON dict without {success:false}; a real hit. We record its keys.
  NOCB   -> {"success": false, "errorcode": "no such callback"}: path/module
            valid, form name wrong (keep digging this module).
  FALSE  -> {"success": false, ...other...}: endpoint exists but rejected args.
  NONJSON-> library raised "unknown response": path invalid / not JSON.
  ERR    -> other exception.

Nothing is written to the router. Personal data in hits is NOT printed; only the
structure (keys / list lengths) is shown, so this transcript stays shareable.
"""
from __future__ import annotations

import json
import subprocess
import warnings

from urllib3.exceptions import InsecureRequestWarning

warnings.simplefilter("ignore", InsecureRequestWarning)
from tplinkrouterc6u.client.deco import TPLinkDecoClient

READ = {"operation": "read"}

# (label, path, body)
CANDIDATES: list[tuple[str, str, dict[str, object]]] = [
    # --- parental control: hunt the real module/form ---
    ("pc.parental_control.list", "admin/parental_control?form=list", READ),
    ("pc.parental_control.profile", "admin/parental_control?form=profile", READ),
    ("pc.parental_control.switch", "admin/parental_control?form=switch", READ),
    ("pc.parental_control.settings", "admin/parental_control?form=settings", READ),
    ("pc.homecare.profiles", "admin/homecare?form=profiles", READ),
    ("pc.homecare.owner", "admin/homecare?form=owner", READ),
    ("pc.parent_ctrl.list", "admin/parent_ctrl?form=list", READ),
    ("pc.owner.list", "admin/owner?form=list", READ),
    ("pc.profile.list", "admin/profile?form=list", READ),
    ("pc.insight", "admin/insight?form=list", READ),
    ("pc.client.blocked", "admin/client?form=blocked", READ),
    ("pc.client.black_list", "admin/client?form=black_list", READ),
    ("pc.access_control", "admin/access_control?form=black_list", READ),
    # --- firmware: module confirmed valid (upgrade -> NOCB); find the read form ---
    ("fw.upgrade_info", "admin/firmware?form=upgrade_info", READ),
    ("fw.cloud", "admin/firmware?form=cloud", READ),
    ("fw.auto_update", "admin/firmware?form=auto_update", READ),
    ("fw.config", "admin/firmware?form=config", READ),
    ("fw.status", "admin/firmware?form=status", READ),
    ("fw.online", "admin/firmware?form=online", READ),
    ("fw.check", "admin/firmware?form=check", READ),
    ("fw.version", "admin/firmware?form=version", READ),
    # --- signal / backhaul / performance ---
    ("sig.network.performance", "admin/network?form=performance", READ),
    ("sig.wireless.statistics", "admin/wireless?form=statistics", READ),
    ("sig.wireless.station", "admin/wireless?form=station", READ),
    ("sig.device.backhaul", "admin/device?form=backhaul", READ),
    ("sig.mesh.topology", "admin/mesh?form=topology", READ),
    ("sig.device.list.detail", "admin/device?form=device_list",
     {"operation": "read", "params": {"detail": True}}),
    # --- security config ---
    ("sec.wireless.wps", "admin/wireless?form=wps", READ),
    ("sec.upnp", "admin/upnp?form=config", READ),
    ("sec.upnp.list", "admin/upnp?form=list", READ),
    ("sec.forwarding.virtual", "admin/forwarding?form=virtual_server", READ),
    ("sec.virtual_server", "admin/virtual_server?form=list", READ),
    ("sec.dmz", "admin/dmz?form=config", READ),
    ("sec.firewall", "admin/firewall?form=config", READ),
    ("sec.cloud.account", "admin/cloud?form=account", READ),
    ("sec.cloud.bind", "admin/cloud_account?form=info", READ),
    ("sec.network.dhcp", "admin/network?form=dhcp", READ),
    ("sec.network.lan", "admin/network?form=lan", READ),
    ("sec.network.dns", "admin/network?form=dns", READ),
    ("sec.wireless.guest", "admin/wireless?form=guest", READ),
    ("sec.quicksetup.timezone", "admin/time?form=setting", READ),
    ("sec.homeshield.status", "admin/homeshield?form=status", READ),
    ("sec.dpi.status", "admin/dpi?form=status", READ),
]


def classify(client: TPLinkDecoClient, path: str, body: dict[str, object]) -> str:
    try:
        r = client.request(path, json.dumps(body), ignore_errors=True)
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        if "unknown response" in msg:
            return "NONJSON"
        return f"ERR     {type(exc).__name__}: {msg[:50]}"
    if not isinstance(r, dict):
        return f"NODICT  {type(r).__name__}"
    if r.get("success") is False:
        code = r.get("errorcode")
        if code == "no such callback":
            return "NOCB    (module ok, form wrong)"
        return f"FALSE   errorcode={code!r}"
    keys = sorted(r.keys())
    shape = _shape(r)
    return f"DATA    keys={keys} {shape}"


def _shape(r: dict[str, object]) -> str:
    parts: list[str] = []
    for k, v in r.items():
        if isinstance(v, list):
            parts.append(f"{k}=[{len(v)}]")
            if v and isinstance(v[0], dict):
                parts.append(f"  {k}[0].keys={sorted(v[0].keys())}")
        elif isinstance(v, dict):
            parts.append(f"{k}={{{','.join(sorted(v.keys()))}}}")
    return " ".join(parts)


def main() -> None:
    pw = subprocess.run(
        ["op", "read", "op://Vault/Item/field"],
        capture_output=True, text=True, check=True,
    ).stdout.strip()
    c = TPLinkDecoClient("https://192.168.68.1", pw, username="admin",
                         verify_ssl=False, timeout=45)
    c.authorize()
    try:
        for label, path, body in CANDIDATES:
            result = classify(c, path, body)
            print(f"{label:34} {result}")
    finally:
        try:
            c.logout()
        except Exception:
            pass


if __name__ == "__main__":
    main()
