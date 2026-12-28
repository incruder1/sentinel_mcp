# Contributing

Thanks for helping improve SentinelMCP. This is an early-stage project; focused bug reports, tests, and audit-rule improvements are the most useful contributions.

## Setup

```bash
git clone https://github.com/incruder1/sentinel_mcp.git
cd sentinel_mcp
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e ".[dev]"
```

`requirements.txt` is what the Render deploy installs. Keep it working if you change runtime dependencies.

## Run the app

```bash
python main.py                 # web UI + REST API on port 10000 (or $PORT)
python mcp_server.py           # MCP server on port 10001 at /mcp
```

## Tests and lint

```bash
ruff check .
pytest
```

Tests must not call the network or OpenAI. Rule-based audit tests live in `tests/test_audit_rules.py`; API tests use FastAPI `TestClient`.

If you change audit behaviour, regenerate example output:

```bash
python - <<'PY'
import json
from pathlib import Path
from tools import audit_agent_activity
for path in sorted(Path("examples/logs").glob("*.txt")):
    report = audit_agent_activity(path.read_text())
    Path("examples/output", path.stem + ".json").write_text(
        json.dumps(report.model_dump(), indent=2, ensure_ascii=False) + "\n"
    )
PY
```

## How to add an audit rule

1. Open `tools.py` and find `_AUDIT_RULES`.
2. Insert a rule tuple. More specific patterns should come first; the auditor records **one violation per log line**.
3. Use named groups. Include `(?P<agent>Agent-\w+)` and any values the description needs (`count`, `model`, `minutes`). Prefix numeric groups with `(?<!\d)` so `120` is not captured as `20`.
4. Choose a type (`COST_SPIKE`, `SECURITY`, `RATE_LIMIT`, `ANOMALY`) and severity (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`).
5. Add a pytest case in `tests/test_audit_rules.py` that shows the line that should match and a nearby clean line that should not.
6. Update the audit rules table in `README.md` if the trigger or severity changed.
7. Run `ruff check .` and `pytest`.

Dollar-amount cost spikes are handled separately from `_AUDIT_RULES`. Amounts are parsed by `parse_usd_amount()` and flagged only when they are at least `COST_SPIKE_THRESHOLD_USD` (currently 100).

Lines must contain an agent id matching `Agent-\w+` (for example `Agent-Marketing`) or they are ignored by the rule engine.

## Pull requests

- Keep the Render start command (`uvicorn main:app --host 0.0.0.0 --port $PORT`) and `/health` working.
- Do not mount the MCP server inside the FastAPI app; that previously broke `/` and `/health` on Render.
- Describe the behaviour change and the tests you added.
