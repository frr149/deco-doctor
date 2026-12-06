from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import pytest

from deco_doctor.collect import RawCapture, parse_snapshot
from deco_doctor.model import Snapshot
from deco_doctor.policy import Policy

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> RawCapture:
    data: object = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return cast("RawCapture", data)


@pytest.fixture
def problems() -> Snapshot:
    return parse_snapshot(_load("mesh_problems.json"))


@pytest.fixture
def healthy() -> Snapshot:
    return parse_snapshot(_load("mesh_healthy.json"))


@pytest.fixture
def policy() -> Policy:
    return Policy(
        unmanaged_allowlist=frozenset({"server-01"}),
        unmanaged_owner_id="1",
        max_hops=1,
        expect_guest_disabled=True,
    )
