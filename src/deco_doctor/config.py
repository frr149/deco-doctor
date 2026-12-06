"""Runtime settings: how to reach the router and where the password comes from.

Nothing secret is stored here. The password is resolved at call time, in order:
1. ``$DECO_PASSWORD``            (direct value)
2. ``$DECO_PASSWORD_FILE``       (path to a 0600 file)
3. ``op read $DECO_OP_REF``      (1Password CLI, if DECO_OP_REF is set)

``DECO_OP_REF`` has no built-in default on purpose: this tool ships without
anyone's vault reference. Set it (or DECO_PASSWORD / DECO_PASSWORD_FILE) yourself.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


class PasswordError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    host: str
    username: str
    timeout: int
    op_ref: str

    @staticmethod
    def from_env() -> Settings:
        return Settings(
            host=os.environ.get("DECO_HOST", "https://192.168.68.1"),
            username=os.environ.get("DECO_USER", "admin"),
            timeout=int(os.environ.get("DECO_TIMEOUT", "45")),
            op_ref=os.environ.get("DECO_OP_REF", ""),
        )

    def resolve_password(self) -> str:
        direct = os.environ.get("DECO_PASSWORD")
        if direct:
            return direct

        file_path = os.environ.get("DECO_PASSWORD_FILE")
        if file_path and Path(file_path).is_file():
            return Path(file_path).read_text(encoding="utf-8").strip()

        if not self.op_ref:
            raise PasswordError(
                "No password available. Set one of: DECO_PASSWORD (direct value), "
                "DECO_PASSWORD_FILE (path to a file), or DECO_OP_REF "
                "(a 1Password 'op://Vault/Item/field' reference)."
            )

        try:
            result = subprocess.run(
                ["op", "read", self.op_ref],
                capture_output=True,
                text=True,
                check=True,
            )
        except FileNotFoundError as exc:
            raise PasswordError(
                "No password: set DECO_PASSWORD or DECO_PASSWORD_FILE, or install "
                "the 1Password CLI ('op')."
            ) from exc
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.strip() or str(exc)
            raise PasswordError(f"'op read' failed: {detail}") from exc
        return result.stdout.strip()


def default_policy_path() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME")
    root = Path(base) if base else Path.home() / ".config"
    return root / "deco-doctor" / "policy.toml"


def default_db_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    return root / "deco-doctor" / "history.db"
