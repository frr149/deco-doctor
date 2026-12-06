from __future__ import annotations

from deco_doctor.model import Severity
from deco_doctor.scan import PingResult, latency_findings, port_findings


def test_telnet_is_critical() -> None:
    findings = port_findings("cam-01", (23,))
    assert len(findings) == 1
    assert findings[0].severity is Severity.CRITICAL
    assert "telnet" in findings[0].title


def test_only_risky_ports_reported() -> None:
    # 22 (ssh) and 443 (https) are not in the risky set.
    assert port_findings("host", (22, 443)) == []


def test_ftp_warns_but_smb_is_informational() -> None:
    findings = {f.title: f.severity for f in port_findings("nas", (21, 445))}
    assert any("ftp" in t and s is Severity.WARN for t, s in findings.items())
    assert any("smb" in t and s is Severity.INFO for t, s in findings.items())


def test_latency_clean_link_is_silent() -> None:
    assert latency_findings("Office", "wired", PingResult(loss_pct=0.0, avg_ms=4.0)) == []


def test_latency_high_loss_flagged() -> None:
    findings = latency_findings("Attic", "wireless", PingResult(loss_pct=40.0, avg_ms=8.0))
    assert findings and findings[0].severity is Severity.WARN


def test_latency_high_rtt_flagged() -> None:
    findings = latency_findings("Attic", "wireless", PingResult(loss_pct=0.0, avg_ms=250.0))
    assert findings and "avg 250 ms" in findings[0].title


def test_latency_no_result_is_silent() -> None:
    assert latency_findings("Attic", "wireless", None) == []
