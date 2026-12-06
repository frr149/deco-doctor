"""Human view: a pretty, colored report built with rich — a mesh tree and a
findings table, most-serious first."""

from __future__ import annotations

from rich.console import Console
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

from ..model import Finding, Node, Severity, Snapshot

_STYLE: dict[Severity, tuple[str, str]] = {
    Severity.CRITICAL: ("red", "✗"),
    Severity.WARN: ("yellow", "▲"),
    Severity.INFO: ("cyan", "•"),
    Severity.OK: ("green", "✓"),
}


def _backhaul_glyph(node: Node) -> str:
    if node.role == "master":
        return "◆"
    return "─" if node.backhaul == "wired" else "≈"


def _signal_label(level: int) -> tuple[str, str, str]:
    """(bars, quality word, color) for a 0-3 bar signal level."""
    filled = max(0, min(level, 3))
    bars = "▰" * filled + "▱" * (3 - filled)
    if level <= 1:
        return bars, "weak", "red"
    if level == 2:
        return bars, "fair", "yellow"
    return bars, "good", "green"


def _link_text(node: Node) -> tuple[str, str]:
    """Return (link description, color) for a node's backhaul to its parent."""
    if node.role == "master":
        return "master", "magenta"
    if node.backhaul == "wired":
        return "wired", "green"
    if node.signal_5g is None:
        return "wifi (signal n/a)", "cyan"
    bars, word, color = _signal_label(node.signal_5g)
    return f"wifi 5G {bars} {node.signal_5g}/3 {word}", color


def _node_label(node: Node) -> Text:
    inet = "green" if node.internet_status == "online" else "red"
    link, link_color = _link_text(node)
    label = Text(f"{_backhaul_glyph(node)} {node.name}", style="bold")
    label.append(f"  {node.ip}", style="dim")
    label.append(f"  {link}", style=link_color)
    if node.internet_status != "online":
        label.append("  offline", style=inet)
    return label


def _build_tree(snapshot: Snapshot) -> Tree:
    master = snapshot.master
    root_node = master or (snapshot.nodes[0] if snapshot.nodes else None)
    if root_node is None:
        return Tree("(no mesh nodes)")

    children: dict[str, list[Node]] = {}
    for node in snapshot.nodes:
        if node is root_node:
            continue
        children.setdefault(node.parent_mac, []).append(node)

    tree = Tree(_node_label(root_node))

    def attach(parent_tree: Tree, parent: Node) -> None:
        for child in sorted(children.get(parent.mac, []), key=lambda n: n.name):
            branch = parent_tree.add(_node_label(child))
            attach(branch, child)

    attach(tree, root_node)

    placed = {root_node.mac}
    stack = [root_node]
    while stack:
        current = stack.pop()
        for child in children.get(current.mac, []):
            placed.add(child.mac)
            stack.append(child)
    for node in snapshot.nodes:
        if node.mac not in placed:
            tree.add(Text(f"⚠ {node.name} (orphaned: parent {node.parent_mac})", style="yellow"))

    return tree


def _findings_table(findings: list[Finding]) -> Table:
    table = Table(show_header=True, header_style="bold", expand=True)
    table.add_column("", width=2)
    table.add_column("Check", style="dim", no_wrap=True)
    table.add_column("Finding")
    table.add_column("Action", style="dim")
    for finding in findings:
        color, glyph = _STYLE[finding.severity]
        subject = f"[{finding.subject}] " if finding.subject else ""
        table.add_row(
            Text(glyph, style=color),
            finding.check,
            Text(f"{subject}{finding.title}\n", style=color).append(
                finding.detail, style="dim"
            ),
            finding.action,
        )
    return table


def render(snapshot: Snapshot, findings: list[Finding], console: Console) -> None:
    console.print()
    console.print(
        Text("deco-doctor", style="bold magenta").append(
            f"  {snapshot.host}  ·  {snapshot.captured_at}", style="dim"
        )
    )
    console.print(_build_tree(snapshot))
    console.print()

    if not findings:
        console.print(Text("✓ No issues found.", style="bold green"))
        return

    counts = {s: sum(1 for f in findings if f.severity is s) for s in Severity}
    head = Text("Findings: ", style="bold")
    for sev in (Severity.CRITICAL, Severity.WARN, Severity.INFO):
        color, _ = _STYLE[sev]
        head.append(f"{counts[sev]} {sev.value}  ", style=color)
    console.print(head)
    console.print(_findings_table(findings))
