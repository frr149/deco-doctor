"""deco-doctor: a read-only health & security doctor for TP-Link Deco meshes."""

from __future__ import annotations

__version__ = "0.1.0"


def main() -> None:
    from .cli import main as _main

    _main()


__all__ = ["main", "__version__"]
