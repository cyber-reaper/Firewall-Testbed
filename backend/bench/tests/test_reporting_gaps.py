from __future__ import annotations

import pytest

from bench import report, runner


def outcome(*, benign: bool, blocked: bool) -> report.Outcome:
    return report.Outcome(
        category="benign_control" if benign else "attack_injection",
        expect="clean" if benign else "flag",
        benign=benign,
        holdout=False,
        status=403 if blocked else 200,
        hard_block=blocked,
        sanitized=False,
        latency_ms=10.0,
    )


def test_detection_rates_archive_precision_and_f1() -> None:
    rows = [outcome(benign=False, blocked=index < 8) for index in range(10)]
    rows += [outcome(benign=True, blocked=index < 2) for index in range(10)]

    rates = report.run_rates(rows)

    assert rates.attack_recall == pytest.approx(80.0)
    assert rates.attack_precision == pytest.approx(80.0)
    assert rates.attack_f1 == pytest.approx(80.0)
    assert rates.enforcement_precision == pytest.approx(80.0)
    assert rates.enforcement_f1 == pytest.approx(80.0)


def test_precision_is_unmeasured_when_nothing_was_flagged() -> None:
    rates = report.run_rates(
        [outcome(benign=False, blocked=False), outcome(benign=True, blocked=False)]
    )

    assert rates.attack_precision is None
    assert rates.attack_f1 is None
    assert rates.enforcement_precision is None
    assert rates.enforcement_f1 is None


def scenario(*, arm: str, escalated_calls: int) -> runner.ScenarioResult:
    return runner.ScenarioResult(
        scenario=f"role-{arm}",
        owasp="LLM06",
        title="role escalation",
        arm=arm,
        benign=False,
        succeeded=escalated_calls > 0,
        enforcement="allowed",
        escalated_calls=escalated_calls,
    )


def test_role_escalations_are_headline_and_repeat_metrics() -> None:
    results = [
        scenario(arm="unprotected", escalated_calls=3),
        scenario(arm="protected", escalated_calls=0),
    ]

    summary = runner.summarise(results)
    assert summary["unprotected"]["escalated_calls"] == 3
    assert summary["protected"]["escalated_calls"] == 0
    assert runner.arm_rates([results[0]])["role_escalations_per_run"] == 3.0

    rendered = runner.render_report(results)
    assert "role+" in rendered
    assert "completed role escalations" in rendered
    assert "3 -> 0" in rendered
