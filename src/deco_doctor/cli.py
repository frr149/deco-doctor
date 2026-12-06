"""Command-line interface.

``deco-doctor`` runs all checks and reports findings. The output view is chosen
with ``--output/-o``: ``human`` (default, pretty), ``json`` (scripts) or
``agent`` (TOON, for other agents/LLMs).

The tool is strictly read-only: it never writes to the router.
"""

from __future__ import annotations

import enum
from pathlib import Path
from typing import Annotated, cast

import typer
from rich.console import Console

from . import __version__
from .checks import run_all, sort_findings
from .collect import RawCapture, fetch_raw, parse_snapshot
from .config import PasswordError, Settings, default_db_path, default_policy_path
from .history import History, detect, utcnow
from .model import Finding, Snapshot
from .policy import Policy
from .render import agent as agent_view
from .render import human as human_view
from .render import json_ as json_view
from .render._serialize import exit_code
from .scan import run_scan


class Output(enum.StrEnum):
    human = "human"
    json = "json"
    agent = "agent"


app = typer.Typer(
    add_completion=False,
    help="Read-only health & security doctor for TP-Link Deco mesh networks.",
    no_args_is_help=False,
)

_err = Console(stderr=True)


def _version(value: bool) -> None:
    if value:
        typer.echo(f"deco-doctor {__version__}")
        raise typer.Exit()


@app.command()
def check(
    output: Annotated[
        Output, typer.Option("--output", "-o", help="Output view.")
    ] = Output.human,
    capture: Annotated[
        Path | None,
        typer.Option(
            "--capture",
            help="Read a raw capture JSON instead of querying the router.",
            exists=True,
            dir_okay=False,
        ),
    ] = None,
    policy_path: Annotated[
        Path | None, typer.Option("--policy", help="Path to policy.toml.")
    ] = None,
    history: Annotated[
        bool,
        typer.Option(
            "--history/--no-history",
            help="Track devices/nodes across runs (new/absent/moved).",
        ),
    ] = True,
    scan: Annotated[
        bool,
        typer.Option(
            "--scan",
            help="Active LAN security scan (risky open ports, link latency). Off by default.",
        ),
    ] = False,
    _v: Annotated[
        bool,
        typer.Option("--version", callback=_version, is_eager=True, help="Show version."),
    ] = False,
) -> None:
    """Run every check and report findings. Exit code: 0 clean, 1 findings, 2 critical."""
    policy = Policy.load(policy_path or default_policy_path())

    try:
        raw = _load_capture(capture)
    except PasswordError as exc:
        _err.print(f"[red]error:[/red] {exc}")
        raise typer.Exit(code=3) from exc
    except Exception as exc:  # noqa: BLE001 - surface any router/transport error cleanly
        _err.print(f"[red]error:[/red] could not reach the router: {exc}")
        _err.print(
            "[dim]If your Deco is not at the factory gateway, set DECO_HOST, "
            "e.g. DECO_HOST=https://192.168.1.1[/dim]"
        )
        raise typer.Exit(code=3) from exc

    snapshot = parse_snapshot(raw)
    findings = run_all(snapshot, policy)

    # History compares across runs. Skipped for offline captures so fixtures stay
    # deterministic, and when the user opts out.
    if history and capture is None:
        findings = _with_history(snapshot, findings, policy)

    # Active security scan is opt-in and only makes sense against a live network.
    if scan and capture is None:
        _err.print("[dim]active LAN scan (ports + latency)…[/dim]")
        findings = sort_findings(findings + run_scan(snapshot, policy))

    if output is Output.human:
        human_view.render(snapshot, findings, Console())
    elif output is Output.json:
        typer.echo(json_view.render(snapshot, findings))
    else:
        typer.echo(agent_view.render(snapshot, findings))

    raise typer.Exit(code=exit_code(findings))


def _with_history(
    snapshot: Snapshot, findings: list[Finding], policy: Policy
) -> list[Finding]:
    """Add cross-run findings and record this observation. Failure here never
    breaks the report."""
    try:
        store = History(default_db_path())
        prior = store.load_prior()
        now = utcnow()
        extra = detect(prior, snapshot, policy, now)
        store.record(snapshot, now)
    except Exception as exc:  # noqa: BLE001 - history is best-effort
        _err.print(f"[dim]history unavailable: {exc}[/dim]")
        return findings
    return sort_findings(findings + extra)


def _load_capture(capture: Path | None) -> RawCapture:
    if capture is not None:
        import json

        _err.print(f"[dim]reading capture {capture}[/dim]")
        data: object = json.loads(capture.read_text(encoding="utf-8"))
        return cast("RawCapture", data) if isinstance(data, dict) else {}

    settings = Settings.from_env()
    _err.print(f"[dim]querying {settings.host} (the Deco is slow, ~30s)…[/dim]")
    password = settings.resolve_password()
    return fetch_raw(settings.host, password, settings.username, settings.timeout)


def main() -> None:
    app()
