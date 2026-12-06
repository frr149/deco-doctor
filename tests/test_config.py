"""Settings resolution: sane public defaults, and overrides for the user whose
network (or secret store) differs from the factory assumptions.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from deco_doctor.config import PasswordError, Settings

_DECO_ENV = (
    "DECO_HOST",
    "DECO_USER",
    "DECO_TIMEOUT",
    "DECO_OP_REF",
    "DECO_PASSWORD",
    "DECO_PASSWORD_FILE",
)


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _DECO_ENV:
        monkeypatch.delenv(name, raising=False)


def test_default_host_is_the_deco_factory_gateway(clean_env: None) -> None:
    # 192.168.68.1 is TP-Link Deco's factory gateway: a sane default for *any*
    # Deco user, not a leak of one particular network.
    assert Settings.from_env().host == "https://192.168.68.1"


def test_no_personal_secret_reference_is_shipped(clean_env: None) -> None:
    # The public build must not carry anyone's 1Password vault reference.
    assert Settings.from_env().op_ref == ""


def test_user_who_changed_their_gateway_overrides_host(
    clean_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Detection: the factory default simply fails to reach a relocated router
    # (the CLI reports "could not reach the router" and hints DECO_HOST).
    # Fix: point DECO_HOST at the real gateway -- no code change.
    monkeypatch.setenv("DECO_HOST", "https://10.0.0.1")
    assert Settings.from_env().host == "https://10.0.0.1"


def test_missing_password_fails_with_an_actionable_message(clean_env: None) -> None:
    settings = Settings(host="https://192.168.68.1", username="admin", timeout=45, op_ref="")
    with pytest.raises(PasswordError) as excinfo:
        settings.resolve_password()
    message = str(excinfo.value)
    assert "DECO_PASSWORD" in message and "DECO_OP_REF" in message


def test_password_from_env_wins(clean_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECO_PASSWORD", "hunter2")
    assert Settings.from_env().resolve_password() == "hunter2"


def test_password_from_file(
    clean_env: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    secret = tmp_path / "pw"
    secret.write_text("from-file\n", encoding="utf-8")
    monkeypatch.setenv("DECO_PASSWORD_FILE", str(secret))
    assert Settings.from_env().resolve_password() == "from-file"


def test_op_ref_override_is_carried(clean_env: None, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DECO_OP_REF", "op://Personal/My Deco/password")
    assert Settings.from_env().op_ref == "op://Personal/My Deco/password"
