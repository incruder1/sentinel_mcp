# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project uses [Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-28

### Added

- MIT license
- `pyproject.toml` packaging as `sentinelmcp-auditor` with console scripts `sentinelmcp` and `sentinelmcp-mcp`
- Pytest suite for rule-based audit, FastAPI endpoints, MCP tool wiring, and example fixtures
- GitHub Actions CI for Ruff and pytest on Python 3.10–3.12
- Contributor, security, changelog, issue, and pull request templates
- Sample logs and generated audit output under `examples/`

### Fixed

- Cost detection no longer treats every dollar amount as a CRITICAL spike; amounts below $100, including ordinary per-call costs, are ignored unless another rule matches
- Dollar amounts with commas or cents (`$1,240.00`, `$127.50`) are parsed in full
- Anomaly descriptions use the numeric error/retry count instead of a nearby word
- Count capture no longer drops a leading digit (`120` reported as `20`)
- `mcp_server.py` runs on MCP Python SDK v2 (`MCPServer`) as well as v1 (`FastMCP`)
- Violation descriptions no longer repeat the `Agent` prefix (`Agent Agent-X`)

### Notes

- The live HTTP `/health` payload still reports version `1.0.0` so the existing Render service stays compatible
