"""MCP server wiring tests. Does not bind a port or call the network."""

from mcp_server import audit_agent_activity_tool, mcp


def test_mcp_tool_returns_audit_report():
    report = audit_agent_activity_tool("Agent-Y: API_KEY exposed in logs")
    assert report.violations[0].type == "SECURITY"
    assert report.risk_score > 0


def test_mcp_server_has_name():
    assert mcp.name == "SentinelMCP"
