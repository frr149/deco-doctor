"""Opt-in, LAN-side security & reachability scan (``--scan``).

The M4R does not expose its security config over the local API (see the
endpoints spike), so the only way to audit posture is from the LAN. This is the
one part of the tool that is *active*: it opens short TCP connections to your own
devices and pings your own nodes. It is off by default and only ever targets the
hosts already present in the snapshot (your own network).

The probes (TCP connect, ping) are isolated; the classifiers that turn results
into findings are pure and tested.
"""

from __future__ import annotations

import re
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .model import Finding, Severity, Snapshot
from .policy import Policy

SLUG = "scan"

# Ports worth surfacing on a home device, graded to avoid alarm fatigue:
# CRITICAL = remote-takeover vectors; WARN = cleartext/camera; INFO = commonly
# legitimate (Mac/NAS file sharing, dev servers), just confirm it is intended.
RISKY_PORTS: dict[int, tuple[str, Severity]] = {
    23: ("telnet", Severity.CRITICAL),
    2323: ("telnet-alt", Severity.CRITICAL),
    7547: ("TR-069/CWMP remote management", Severity.CRITICAL),
    21: ("ftp", Severity.WARN),
    554: ("rtsp (camera)", Severity.WARN),
    445: ("smb", Severity.INFO),
    8080: ("http-admin", Severity.INFO),
}

_CONNECT_TIMEOUT = 0.6  # seconds per TCP probe
_LOSS_WARN = 20.0  # percent packet loss
_LATENCY_WARN_MS = 100.0


@dataclass(frozen=True)
class PingResult:
    loss_pct: float
    avg_ms: float | None


# ---- pure classifiers -------------------------------------------------------


def port_findings(label: str, open_ports: tuple[int, ...]) -> list[Finding]:
    findings: list[Finding] = []
    for port in sorted(open_ports):
        if port not in RISKY_PORTS:
            continue
        name, severity = RISKY_PORTS[port]
        findings.append(
            Finding(
                check=SLUG,
                severity=severity,
                title=f"'{label}' exposes {name} (port {port})",
                detail="An open management/legacy port is a common attack vector.",
                action=f"Close port {port} on the device or isolate it.",
                subject=label,
            )
        )
    return findings


def latency_findings(name: str, backhaul: str, ping: PingResult | None) -> list[Finding]:
    if ping is None:
        return []
    if ping.loss_pct < _LOSS_WARN and (ping.avg_ms is None or ping.avg_ms < _LATENCY_WARN_MS):
        return []
    avg = f"{ping.avg_ms:.0f} ms" if ping.avg_ms is not None else "n/a"
    return [
        Finding(
            check=SLUG,
            severity=Severity.WARN,
            title=f"Node '{name}' has a flaky link ({ping.loss_pct:.0f}% loss, avg {avg})",
            detail=f"High loss/latency on a {backhaul} backhaul degrades everything behind it.",
            action="Check the backhaul; move the node closer or wire it.",
            subject=name,
        )
    ]


# ---- active probes (I/O) ----------------------------------------------------


def probe_ports(
    ip: str, ports: tuple[int, ...], timeout: float = _CONNECT_TIMEOUT
) -> tuple[int, ...]:
    open_ports: list[int] = []
    for port in ports:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        try:
            if sock.connect_ex((ip, port)) == 0:
                open_ports.append(port)
        except OSError:
            pass
        finally:
            sock.close()
    return tuple(open_ports)


def ping(ip: str, count: int = 3) -> PingResult | None:
    try:
        proc = subprocess.run(
            ["ping", "-c", str(count), ip],
            capture_output=True,
            text=True,
            timeout=count * 2 + 3,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    out = proc.stdout
    loss_match = re.search(r"([\d.]+)%\s*packet loss", out)
    if loss_match is None:
        return None
    avg_match = re.search(r"=\s*[\d.]+/([\d.]+)/", out)
    avg = float(avg_match.group(1)) if avg_match else None
    return PingResult(loss_pct=float(loss_match.group(1)), avg_ms=avg)


# ---- orchestration ----------------------------------------------------------


def run_scan(snapshot: Snapshot, _policy: Policy) -> list[Finding]:
    """Active scan of the hosts in the snapshot. Caller gates this behind --scan."""
    ports = tuple(RISKY_PORTS)
    targets: dict[str, str] = {}  # ip -> label
    for node in snapshot.nodes:
        if node.ip:
            targets[node.ip] = node.name
    for client in snapshot.clients:
        if client.online and client.ip and client.ip not in targets:
            targets[client.ip] = client.name

    def _probe(ip: str) -> tuple[int, ...]:
        return probe_ports(ip, ports)

    findings: list[Finding] = []
    target_ips = list(targets)
    with ThreadPoolExecutor(max_workers=32) as pool:
        results = list(pool.map(_probe, target_ips))
    for ip, open_ports in zip(target_ips, results, strict=True):
        findings.extend(port_findings(targets[ip], open_ports))

    for node in snapshot.nodes:
        if not node.ip:
            continue
        findings.extend(latency_findings(node.name, node.backhaul, ping(node.ip)))

    return findings
