"""Keep examples/output in sync with the rule-based auditor."""

import json
from pathlib import Path

from tools import audit_agent_activity

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_example_outputs_match_auditor():
    logs_dir = EXAMPLES / "logs"
    output_dir = EXAMPLES / "output"
    log_files = sorted(logs_dir.glob("*.txt"))
    assert log_files, "expected sample logs in examples/logs"
    for log_path in log_files:
        expected_path = output_dir / f"{log_path.stem}.json"
        assert expected_path.exists(), f"missing {expected_path}"
        actual = audit_agent_activity(log_path.read_text()).model_dump()
        expected = json.loads(expected_path.read_text())
        assert actual == expected, f"stale example output for {log_path.name}"
