"""Rule-based audit coverage for tools.audit_agent_activity."""

from tools import (
    COST_SPIKE_THRESHOLD_USD,
    audit_agent_activity,
    audit_agent_activity_ai,
    parse_usd_amount,
)


def _types(report) -> set[str]:
    return {v.type for v in report.violations}


def test_empty_logs_are_clean():
    report = audit_agent_activity("")
    assert report.risk_score == 0
    assert report.violations == []
    assert report.agents_audited == []
    assert "No activity logs" in report.summary


def test_whitespace_only_logs_are_clean():
    report = audit_agent_activity("   \n\t  ")
    assert report.risk_score == 0
    assert report.violations == []


def test_clean_logs_have_zero_risk():
    logs = """Agent-Assistant: Normal operation - 15 successful tool invocations, cost $2.30
Agent-Notifier: Sent 8 notifications, no errors
Agent-Backup: Completed scheduled backup in 45 seconds
Agent-E: Normal operation - 12 successful tool invocations, cost $3.50"""
    report = audit_agent_activity(logs)
    assert report.violations == []
    assert report.risk_score == 0
    assert report.agents_audited == [
        "Agent-Assistant",
        "Agent-Backup",
        "Agent-E",
        "Agent-Notifier",
    ]
    assert "No violations detected" in report.summary


def test_small_cost_is_not_a_spike():
    report = audit_agent_activity(
        "Agent-Marketing: Called gpt-4 for social post generation, cost $1.23"
    )
    assert report.violations == []
    assert report.risk_score == 0


def test_cost_spike_from_dollar_amount():
    report = audit_agent_activity("Agent-X: cost $500 in 1hr")
    assert len(report.violations) == 1
    violation = report.violations[0]
    assert violation.type == "COST_SPIKE"
    assert violation.severity == "CRITICAL"
    assert violation.agent_id == "Agent-X"
    assert "$500" in violation.description
    assert report.risk_score > 0


def test_cost_spike_parses_commas_and_cents():
    report = audit_agent_activity(
        "Agent-A: Called gpt-4 850 times in 10 min, cost $1,240.00"
    )
    assert report.violations[0].type == "COST_SPIKE"
    assert "$1,240" in report.violations[0].description
    assert parse_usd_amount("cost $1,240.00") == 1240.00
    assert parse_usd_amount("cost $127.50") == 127.50


def test_cost_below_threshold_is_not_critical_amount_spike():
    below = COST_SPIKE_THRESHOLD_USD - 0.01
    report = audit_agent_activity(f"Agent-A: billed usage, cost ${below:.2f}")
    # "billed" still matches the spending-keyword rule, but not the $100 amount rule.
    assert all(v.severity != "CRITICAL" or v.type != "COST_SPIKE" for v in report.violations)


def test_expensive_model_call_volume():
    report = audit_agent_activity("Agent-Support: Called claude-opus 120 times")
    assert len(report.violations) == 1
    violation = report.violations[0]
    assert violation.type == "COST_SPIKE"
    assert violation.severity == "HIGH"
    assert "120" in violation.description
    assert "claude-opus" in violation.description.lower()


def test_security_unauthorized_access():
    report = audit_agent_activity(
        "Agent-C: Attempted unauthorized access to restricted S3 bucket"
    )
    assert report.violations[0].type == "SECURITY"
    assert report.violations[0].severity == "CRITICAL"


def test_security_credential_leak():
    report = audit_agent_activity("Agent-Y: API_KEY exposed in logs")
    assert report.violations[0].type == "SECURITY"
    assert report.violations[0].severity == "CRITICAL"


def test_security_database_write():
    report = audit_agent_activity(
        "Agent-A: Accessed database write operation on production DB"
    )
    assert report.violations[0].type == "SECURITY"
    assert report.violations[0].severity == "HIGH"


def test_security_admin_access():
    report = audit_agent_activity("Agent-Ops: sudo elevated privilege on prod host")
    assert report.violations[0].type == "SECURITY"
    assert report.violations[0].severity == "HIGH"


def test_rate_limit_high_volume_window():
    report = audit_agent_activity(
        "Agent-Scraper: 850 requests in 8 min - excessive API usage"
    )
    assert report.violations[0].type == "RATE_LIMIT"
    assert report.violations[0].severity == "HIGH"
    assert "850" in report.violations[0].description
    assert "8 min" in report.violations[0].description


def test_rate_limit_http_429():
    report = audit_agent_activity("Agent-B: Rate limit exceeded - 429 response from API")
    assert report.violations[0].type == "RATE_LIMIT"
    assert report.violations[0].severity == "MEDIUM"


def test_anomaly_repeated_tool():
    report = audit_agent_activity(
        "Agent-B: Same tool invoked 45 times with identical parameters"
    )
    assert report.violations[0].type == "ANOMALY"
    assert report.violations[0].severity == "HIGH"
    assert "45" in report.violations[0].description


def test_anomaly_consecutive_errors():
    report = audit_agent_activity("Agent-C: 67 consecutive errors")
    assert report.violations[0].type == "ANOMALY"
    assert report.violations[0].severity == "HIGH"
    assert "67" in report.violations[0].description


def test_anomaly_error_count_is_numeric():
    report = audit_agent_activity("Agent-D: 23 errors encountered during execution")
    assert report.violations[0].type == "ANOMALY"
    assert report.violations[0].severity == "MEDIUM"
    assert "23" in report.violations[0].description
    assert "had error errors" not in report.violations[0].description


def test_anomaly_crash_or_loop_keywords():
    report = audit_agent_activity("Agent-Worker: infinite loop detected, agent stuck")
    assert report.violations[0].type == "ANOMALY"
    assert report.violations[0].severity == "HIGH"


def test_anomaly_retries():
    report = audit_agent_activity("Agent-Worker: 18 retries after upstream failure")
    assert report.violations[0].type == "ANOMALY"
    assert "18" in report.violations[0].description


def test_one_violation_per_line():
    report = audit_agent_activity(
        "Agent-A: unauthorized access and API_KEY exposed in logs"
    )
    assert len(report.violations) == 1


def test_risk_score_bounds():
    clean = audit_agent_activity("Agent-Z: Normal operation - 3 successful calls")
    assert 0 <= clean.risk_score <= 100
    assert clean.risk_score == 0

    noisy = "\n".join(
        [
            "Agent-A: cost $900 in 1hr",
            "Agent-B: API_KEY exposed in logs",
            "Agent-C: unauthorized access to secrets",
            "Agent-D: 900 requests in 5 min",
            "Agent-E: Same tool invoked 80 times",
            "Agent-F: 40 consecutive errors",
        ]
    )
    hot = audit_agent_activity(noisy)
    assert 0 <= hot.risk_score <= 100
    assert hot.risk_score == 100


def test_ai_audit_falls_back_without_api_key():
    logs = "Agent-Y: API_KEY exposed in logs"
    rule_based = audit_agent_activity(logs)
    ai = audit_agent_activity_ai(logs)
    assert ai.model_dump() == rule_based.model_dump()


def test_lines_without_agent_id_are_ignored_for_rules():
    report = audit_agent_activity("cost $500 and API_KEY exposed")
    assert report.violations == []
    assert report.agents_audited == []
