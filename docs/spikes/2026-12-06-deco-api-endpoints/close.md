# Close: APPROVED

- **Verdict:** APPROVED
- **Why:** the probe produced a reimplementable win (per-node signal via a
  detailed `device_list` read) and firmly bounded what the M4R does *not* expose,
  so deco-doctor's checks can be built without chasing dead endpoints.

## Reimplementation recipe — what we learned

### Classification trick (how to tell a real endpoint from a dead one)
On this firmware (M4R, SW 1.8.2) a request to an unknown form returns JSON, in one
of two envelope shapes depending on the module:
`{"success": false, "errorcode": "no such callback"}` or
`{"error_code": 1, "msg": "no such callback"}`. An invalid *path* instead makes
the library raise an "unknown response" error (the body is not JSON). A real hit
is a dict that has neither marker.

### WIN 1 — per-node signal + rich topology (the headline)
`admin/device?form=device_list` with body
`{"operation": "read", "params": {"detail": true}}` (the `detail` flag is the key;
without it `signal_strength` is null). Per-node fields of interest:
- `signal_level`: `{"band2_4": "0".."3", "band5": "0".."3"}` — a 0–3 **bar** scale
  (string digits), *not* dBm. The master reports 0 (it is the root); wired nodes
  report a nominal 3 — ignore signal for wired backhaul. A wireless node with
  `band5 <= 1` is a weak link.
- `connection_type`: list, `["wired"]` or `["band2_4","band5"]` (backhaul kind).
- `previous`: parent MAC (`""` for master); `parent_device_id`; `topology.auto`.
- `oversized_firmware`: bool — `true` means the firmware is too big for the unit's
  flash (a real low-flash M4R concern); surface as critical.
- `inet_status` / `inet_error_msg` (`"well"` = OK), `software_ver`, `role`,
  `speed_get_support`, `set_gateway_support`, `support_plc`.

### WIN 2 — router load
`admin/network?form=performance` → `cpu_usage`, `mem_usage`.

### Topology rule learned
Count **wireless** hops, not raw hops: a child of a *wired* node is effectively
one wifi hop and must not be penalised for depth. Weight link quality by the 5 GHz
`signal_level`. Wired backhaul is ideal regardless of depth.

## Out of scope — the M4R local API does NOT expose these (do not build against them)
- **Parental control** profiles / schedules / pause: no `parental_control`,
  `homecare`, `owner`, `profile` or `insight` module exists. The only parental
  signal is `owner_id` per client (keep the allowlist-drift check).
- **Firmware vs. latest** online check: the `firmware` module exists but no form
  reads a version (the app uses the TP-Link cloud, not the local panel). Only
  cross-node firmware **skew** and `oversized_firmware` are available locally.
- **Security config**: WPS, UPnP, DNS, LAN, port-forwarding, DMZ, firewall, cloud
  account, HomeShield, DPI — none exposed. A router-side security audit is not
  feasible on the M4R; do it from the LAN side instead (MAC OUI vendor lookup,
  port scan, latency), as an opt-in mode independent of the Deco API.

Closed: 2026-12-06
