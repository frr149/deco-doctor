from __future__ import annotations

import json
from typing import cast

from deco_doctor.checks import run_all
from deco_doctor.model import Snapshot
from deco_doctor.policy import Policy
from deco_doctor.render import agent as agent_view
from deco_doctor.render import json_ as json_view
from deco_doctor.render._serialize import exit_code


def test_json_roundtrips(problems: Snapshot, policy: Policy) -> None:
    findings = run_all(problems, policy)
    parsed: object = json.loads(json_view.render(problems, findings))
    assert isinstance(parsed, dict)
    payload = cast("dict[str, object]", parsed)

    summary = payload["summary"]
    assert isinstance(summary, dict)
    assert cast("int", summary["critical"]) >= 1

    rows = payload["findings"]
    assert isinstance(rows, list)
    assert len(cast("list[object]", rows)) == len(findings)


def test_agent_is_toon_with_findings_table(problems: Snapshot, policy: Policy) -> None:
    findings = run_all(problems, policy)
    text = agent_view.render(problems, findings)
    assert "host: https://192.0.2.1" in text
    assert f"findings[{len(findings)}]{{severity,check,subject,title,action}}:" in text


def test_exit_codes(problems: Snapshot, healthy: Snapshot, policy: Policy) -> None:
    assert exit_code(run_all(healthy, policy)) == 0
    assert exit_code(run_all(problems, policy)) == 2
