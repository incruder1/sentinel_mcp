# SentinelMCP – AI Agent Auditor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![CI](https://github.com/incruder1/sentinel_mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/incruder1/sentinel_mcp/actions/workflows/ci.yml)

MCP-based governance for AI agents: audit activity logs for cost spikes, security issues, rate limits, and anomalies. Built for the **2 Fast 2 MCP** hackathon; integrates with **Archestra** as an MCP server.

**Status:** early-stage and actively maintained. The rule-based auditor, REST API, and MCP server work today; the [roadmap](#future-roadmap) items are not implemented yet.

**Live demo:** [sentinel-mcp-auditor.onrender.com](https://sentinel-mcp-auditor.onrender.com)  
**Repo:** [github.com/incruder1/sentinel_mcp](https://github.com/incruder1/sentinel_mcp)

---

## What it does

You send agent activity logs (plain text). SentinelMCP returns a structured report:

- **Risk score** (0–100)
- **Violations** with type (`COST_SPIKE`, `SECURITY`, `RATE_LIMIT`, `ANOMALY`), severity, description, and recommendation
- **Agents audited** and a short summary

It runs as a REST API and as an MCP server so Archestra, Cursor, Claude Code, or any MCP client can call the audit tool.

---

## Tech stack

- **Python 3.10+**, **FastAPI**, **Pydantic**, **Uvicorn**
- **MCP SDK** for the Streamable HTTP server (`mcp_server.py`)
- **OpenAI** (optional) for LLM-based audit when you set `OPENAI_API_KEY`

**Architecture:** Two entrypoints. `main.py` runs the web app and REST API (for example on Render). `mcp_server.py` runs the MCP server (locally, for Archestra or other MCP clients). Both use the same audit logic in `tools.py`. Audit is rule-based by default; optional `use_ai=true` uses an LLM for messier logs.

## Architecture

### Before SentinelMCP

```
Archestra Platform
  ├─ Agent A → calls gpt-4 500x → burns $450 💸
  ├─ Agent B → accesses prod DB → security risk 🔓
  └─ Agent C → infinite loop → nobody notices ♾️
```

### With SentinelMCP

```
┌────────────────────────────────────────────────────────────┐
│                  Archestra Control Plane                    │
│         Central execution • Permissions • Observability     │
└────────────────────────────────────────────────────────────┘
                             │
        ┌────────────────────┼────────────────────┐
        ▼                    ▼                    ▼
  ┌─────────┐          ┌─────────┐         ┌─────────┐
  │ Agent A │          │ Agent B │         │ Agent C │
  │ (App)   │          │ (App)   │         │ (App)   │
  └─────────┘          └─────────┘         └─────────┘
        │                    │                    │
        └────────────────────┼────────────────────┘
                             │ activity logs
                             ▼
                    ┌─────────────────┐
                    │  SentinelMCP    │
                    │    (Auditor)    │
                    └─────────────────┘
                             │
                             ▼
                  ┌─────────────────────┐
                  │   Audit Report      │
                  │ • Risk Score: 95/100│
                  │ • 3 CRITICAL issues │
                  │ • Recommendations   │
                  └─────────────────────┘
```

SentinelMCP is designed to sit beside an agent control plane as a governance layer: it reads activity logs and returns a report. It does not execute agent tools or change infrastructure.

---

## Security & Governance Features

| Feature | Implementation |
|---------|----------------|
| **Tool-level isolation** | SentinelMCP has ONE function: `audit_agent_activity()` |
| **Read-only** | Only reads logs; cannot modify agents or infrastructure |
| **Structured output** | Pydantic models; no free-form agent actions |
| **Multi-agent observability** | Tracks violations across all agents in one report |
| **Cost control** | Flags spending at or above $100, expensive-model call volume, and billing keywords |
| **Security enforcement** | Detects unauthorized access, credential leaks, DB writes, and admin/privilege use |
| **Archestra-native** | Designed as a control-plane component; also usable as a standalone API or MCP server |

---

## Quick Start

### Local

```bash
git clone https://github.com/incruder1/sentinel_mcp.git
cd sentinel_mcp
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Open **http://localhost:10000** for the UI, or call the API:

```bash
curl http://localhost:10000/health
curl -X POST http://localhost:10000/audit -H "Content-Type: application/json" \
  -d '{"activity_logs": "Agent-X: cost $500 in 1hr\nAgent-Y: API_KEY exposed in logs"}'
```

That request currently returns:

```json
{
  "risk_score": 100,
  "violations": [
    {
      "type": "COST_SPIKE",
      "severity": "CRITICAL",
      "agent_id": "Agent-X",
      "description": "Agent-X incurred $500 in charges - exceeds $100 threshold",
      "recommendation": "Set cost limits in Archestra; review agent prompt efficiency; consider cheaper models"
    },
    {
      "type": "SECURITY",
      "severity": "CRITICAL",
      "agent_id": "Agent-Y",
      "description": "Agent-Y credentials/secret exposure risk - data leak possible",
      "recommendation": "Use Archestra secret management; rotate exposed credentials immediately"
    }
  ],
  "summary": "⚠️ 2 violation(s) detected across 2 agent(s). 2 CRITICAL, 0 HIGH. Immediate action required.",
  "agents_audited": [
    "Agent-X",
    "Agent-Y"
  ]
}
```

More sample logs and generated reports are in [`examples/`](examples/).

**Quick demo (CLI):** With the server running, `python demo.py` runs several audit scenarios against the API. For the multi-agent orchestrator: `python orchestrator.py` (uses the same `/audit` endpoint).

### pip install (coming soon)

The package name `sentinelmcp-auditor` is reserved for this project and is **not published on PyPI yet**. Until it is, install from a git checkout as shown above.

When published, the intended commands are:

```bash
pip install sentinelmcp-auditor
sentinelmcp        # web app
sentinelmcp-mcp    # MCP server
```

Editable install from a checkout already works: `pip install -e .`

---

## Project structure

| Path | Purpose |
|------|---------|
| `main.py` | FastAPI app: web UI, `/audit`, `/health`, `/mock-data` |
| `mcp_server.py` | Standalone MCP server (Streamable HTTP, port 10001, path `/mcp`) |
| `tools.py` | Audit logic: rules + optional LLM audit |
| `static/index.html` | Frontend for live audit demo |
| `demo.py` | CLI script: runs preset scenarios against API |
| `orchestrator.py` | Runs mock agents and audits their output |
| `agents/*.py` | Mock agents used by orchestrator |
| `examples/` | Sample logs and the audit JSON they produce |
| `tests/` | Pytest suite |
| `render.yaml` | Render blueprint; `Dockerfile` for container deploy |

---

## MCP client setup

`mcp_server.py` starts the official MCP SDK server with **Streamable HTTP** (`transport="streamable-http"`). The endpoint is `http://localhost:10001/mcp`. The tool name is `audit_agent_activity_tool`.

Start the server:

```bash
python mcp_server.py
```

### Cursor

In Cursor MCP settings:

```json
{
  "mcpServers": {
    "sentinel": {
      "url": "http://localhost:10001/mcp"
    }
  }
}
```

### Claude Code

```bash
claude mcp add --transport http sentinel http://localhost:10001/mcp
```

### Archestra

1. Run the MCP server: `python mcp_server.py` (listens on port 10001).
2. In Archestra, add an MCP server with URL `http://host.docker.internal:10001/mcp` (or your host:`10001/mcp`). Transport: Streamable HTTP.
3. The `audit_agent_activity_tool` appears in the tool list; agents or the chat can call it with `activity_logs` and get an audit report.

See also [`mcp-server-config.json`](mcp-server-config.json).

---

## API

| Endpoint    | Method | Description |
|------------|--------|-------------|
| `/`        | GET    | Web UI      |
| `/health`  | GET    | Health check |
| `/audit`   | POST   | Body: `{ "activity_logs": "..." }`. Optional: `"use_ai": true` for LLM audit (needs `OPENAI_API_KEY`). |
| `/mock-data` | GET | Sample logs for testing |

`/health` returns `{"status": "ok", "service": "SentinelMCP-Auditor", "version": "1.0.0"}`.

---

## Violation types

Each log line is matched independently. The first matching rule wins, so a line produces at most one violation. Lines must include an agent id of the form `Agent-<name>` (for example `Agent-Marketing`).

| Type | Severity | What triggers it |
|------|----------|------------------|
| `COST_SPIKE` | CRITICAL | A dollar amount **≥ $100** on the line (`$127.50`, `$1,240.00`, …) |
| `COST_SPIKE` | HIGH | An expensive model (`gpt-4`, `claude-opus`, `o1`) with **10+** `calls` or `times` |
| `COST_SPIKE` | HIGH | Spending keywords: `spend`, `spending`, `billing`, `bill`, `budget exceed`, `overrun`, `runaway cost` |
| `SECURITY` | CRITICAL | `unauthorized`, `forbidden`, `denied`, `restricted`, `access denied`, `permission denied` |
| `SECURITY` | CRITICAL | Credential material: `api_key` / `api-key`, `secret`, `token`, `password`, `credential`, `leak`, `exposed`, `breach` |
| `SECURITY` | HIGH | A database/SQL/Redis mention followed later on the line by `write` |
| `SECURITY` | HIGH | `admin`, `root`, `sudo`, `elevated`, `privilege escalation` |
| `RATE_LIMIT` | HIGH | **100+** calls/requests/invocations in an N-minute window |
| `RATE_LIMIT` | HIGH | `excessive` / `overload` / `too many` together with `request`, `call`, or `api` |
| `RATE_LIMIT` | MEDIUM | `rate limit`, `throttle`, `429`, `503`, `quota exceeded`, `too many requests` |
| `RATE_LIMIT` | MEDIUM | **100+** requests/calls/invocations without a time window |
| `ANOMALY` | HIGH | `same tool`, `repeated`, `loop`, or `duplicate` with a count of **10+** |
| `ANOMALY` | HIGH | **10+** consecutive errors/failures |
| `ANOMALY` | HIGH | `infinite loop`, `stuck`, `hang`, `crash`, `timeout`, `repeated failure` |
| `ANOMALY` | MEDIUM | Error/failure/timeout/retry counts of **10+** |

Risk score starts from `15 × violation_count` plus 35 / 25 / 15 / 5 for CRITICAL / HIGH / MEDIUM / LOW, then is capped at 100. Clean logs score 0. Amounts under $100, such as `cost $2.30`, are not cost spikes.

---

## Deploy (Render)

Connect the repo to Render as a Web Service. Build: `pip install -r requirements.txt`. Start: `uvicorn main:app --host 0.0.0.0 --port $PORT`. Health path: `/health`. See `render.yaml` for a blueprint.

The MCP server is a separate process (`python mcp_server.py`) and is not mounted on the Render web app.

---

## Future Roadmap

- **Real-time streaming:** WebSocket endpoint for live audit feeds
- **Alert integration:** Slack/PagerDuty webhooks for CRITICAL violations
- **Historical analytics:** Track agent behavior over time, cost trends
- **Policy engine:** Custom audit rules per org (e.g., "flag if Agent-X spends >$100/day")
- **Auto-remediation:** Pause agents on CRITICAL violations (with approval workflow)

---

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, tests, and how to add an audit rule. Please follow the [security policy](SECURITY.md) for vulnerability reports.

## License

MIT © 2026 Dev Johri. See [LICENSE](LICENSE).
