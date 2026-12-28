"""
SentinelMCP - Pure MCP Server for Archestra Integration
Separate from the FastAPI REST server.

Uses Streamable HTTP on port 10001 at /mcp. Compatible with MCP Python SDK v1
(FastMCP) and v2 (MCPServer).
"""

from mcp.server.transport_security import TransportSecuritySettings

from tools import AuditReport, audit_agent_activity

try:
    from mcp.server.mcpserver import MCPServer as _MCPServer

    _MCP_SDK_V2 = True
except ImportError:  # MCP Python SDK v1
    from mcp.server.fastmcp import FastMCP as _MCPServer

    _MCP_SDK_V2 = False

# Relaxed security for local Docker / host.docker.internal connectivity.
transport_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=False,
    allowed_hosts=["*"],
    allowed_origins=["*"],
)

if _MCP_SDK_V2:
    mcp = _MCPServer("SentinelMCP", version="0.1.0")
else:
    mcp = _MCPServer(
        "SentinelMCP",
        transport_security=transport_security,
        host="0.0.0.0",
        port=10001,
    )


@mcp.tool()
def audit_agent_activity_tool(activity_logs: str) -> AuditReport:
    """
    Audit AI agent activity logs and return governance report.

    Analyzes agent activity and flags:
    - Cost violations (spending spikes)
    - Security violations (unauthorized access, credential leaks)
    - Rate limit abuse (excessive API calls)
    - Anomalies (infinite loops, repeated errors)

    Args:
        activity_logs: Raw activity logs from one or more AI agents

    Returns:
        Structured audit report with risk score, violations, and recommendations
    """
    return audit_agent_activity(activity_logs)


def run() -> None:
    """Start the MCP server on 0.0.0.0:10001 using Streamable HTTP."""
    print("Starting SentinelMCP server on 0.0.0.0:10001...")
    print("Transport: streamable-http at /mcp")
    print("Transport security: DNS rebinding protection disabled, all hosts allowed")
    if _MCP_SDK_V2:
        mcp.run(
            transport="streamable-http",
            host="0.0.0.0",
            port=10001,
            streamable_http_path="/mcp",
            transport_security=transport_security,
        )
    else:
        mcp.run(transport="streamable-http")


if __name__ == "__main__":
    run()
