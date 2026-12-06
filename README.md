# deco-doctor

**A read-only command-line health and security checker for TP-Link Deco mesh
Wi-Fi networks.**

`deco-doctor` is a CLI that diagnoses a TP-Link Deco mesh over its **local web
API** — no cloud, no TP-Link ID, no phone app. It takes one read-only snapshot
and tells you what is wrong: weak mesh backhaul, a node that dropped off, a
device pulled out of its parental-control profile, firmware skew, no internet, a
wireless chain worth shortening, risky open ports, and more. One command, three
outputs: a readable human report, JSON for scripts, and a compact agent view for
LLMs.

It never writes to the router. The only active behaviour is an opt-in LAN scan
(`--scan`), and even that only touches hosts already on your network.

> **In short:** a fast, local, scriptable way to monitor and troubleshoot a
> TP-Link Deco mesh from the terminal — mesh health, backhaul signal, parental
> controls, firmware and basic security — without the Deco app or the cloud.

## Supported devices

Developed and tested against the **Deco M4R**. It should work on any TP-Link
Deco unit that speaks the same local web API (for example the M4, M5, M9 Plus
and the X-series), subject to the per-model [limitations](#limitations) below —
the M4R, in particular, does not expose parental-control profiles or its
security configuration over that API.

## Install

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
# As a global tool (editable keeps it pointing at the checkout):
uv tool install --editable .

# Or run it from the repo without installing:
uv run deco-doctor
```

## Usage

```bash
deco-doctor                 # human report (default)
deco-doctor -o json         # JSON, for scripts
deco-doctor -o agent        # compact TOON, for LLMs
deco-doctor --scan          # + opt-in active LAN security scan
deco-doctor --no-history    # skip cross-run tracking for this run
deco-doctor --capture cap.json   # analyse a saved raw capture, offline
```

Exit code: `0` clean · `1` findings · `2` a critical finding · `3` could not
reach the router.

## Configuration

Everything has a sane default; override via environment variables.

| Variable             | Default                | Meaning                                        |
| -------------------- | ---------------------- | ---------------------------------------------- |
| `DECO_HOST`          | `https://192.168.68.1` | Router URL (Deco's factory gateway).           |
| `DECO_USER`          | `admin`                | Web-admin username.                            |
| `DECO_TIMEOUT`       | `45`                   | Request timeout, seconds.                      |
| `DECO_PASSWORD`      | —                      | Admin password, directly.                      |
| `DECO_PASSWORD_FILE` | —                      | Path to a file holding the password.           |
| `DECO_OP_REF`        | —                      | A 1Password `op://Vault/Item/field` reference. |

The password is resolved in that order (`DECO_PASSWORD` → `DECO_PASSWORD_FILE` →
`op read $DECO_OP_REF`). No password source configured → a clear error, nothing
is sent anywhere.

If your Deco is not at the factory gateway, point the tool at it:

```bash
DECO_HOST=https://192.168.1.1 deco-doctor
```

An optional policy file (`~/.config/deco-doctor/policy.toml`, or `--policy`)
tunes the checks: which devices are expected in the default (unmanaged)
parental-control bucket, how many wireless hops are acceptable, and how long a
device may be absent before it is reported.

## What it checks

| Check    | Looks for                                                             |
| -------- | --------------------------------------------------------------------- |
| internet | WAN offline, or connected with no address.                            |
| mesh     | Disconnected node, too many wireless hops, duplicate node names.      |
| signal   | A wireless-backhaul node with a weak link to its parent.              |
| parental | A device that drifted out of its expected parental-control profile.   |
| firmware | Firmware skew across identical units, or firmware too big for a unit. |
| optimize | A wireless chain that could be re-homed onto a wired-backed node.     |
| wifi     | Guest network left enabled.                                           |
| history  | New devices, long-absent known devices, vanished or re-homed nodes.   |
| scan     | (`--scan`) Risky open TCP ports and flaky links, probed from the LAN. |

History is tracked across runs in a small SQLite database under
`~/.local/state/deco-doctor/` (accessed only through the ORM, never raw SQL).

## Limitations

The Deco firmware exposes only part of its state over the local API. In
particular the consumer M4R does **not** expose its parental-control profiles,
the latest available firmware, or its security configuration (WPS / UPnP / port
forwarding / DNS). `deco-doctor` works around this where it can — parental
drift is inferred from each device's profile id, and security posture is audited
from the LAN with `--scan` — but it cannot report what the router does not share.

## Development

```bash
just            # list recipes
just check      # ruff + basedpyright (strict) + pytest + opengrep
just sbom       # regenerate sbom.json (CycloneDX)
```

Type checking is basedpyright in strict mode with zero `# type: ignore`. The
`.opengrep/` rules forbid raw SQL strings and stringly-typed columns.

## License

MIT — see [LICENSE](LICENSE). A CycloneDX software bill of materials for the
runtime dependencies is shipped as [`sbom.json`](sbom.json).
