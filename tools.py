"""
SentinelMCP – AI Agent Auditor (MCP-native).

Audits activity logs from AI agents running in Archestra and flags:
- Cost violations (spending spikes)
- Security violations (unauthorized access)
- Rate limit abuse (excessive tool calls)
- Anomalies (infinite loops, unusual patterns)

Tool boundary: accepts only string input (agent activity logs), returns structured
audit report. Read-only; no direct agent modification.
"""

from __future__ import annotations

import os
import re
from typing import NamedTuple

from pydantic import BaseModel, Field

# Dollar amounts at or above this value are treated as a cost spike.
# Matches the web UI copy: flags agents burning $100+ .
COST_SPIKE_THRESHOLD_USD = 100.0

_AGENT_RE = re.compile(r"Agent-\w+")
_DOLLAR_AMOUNT_RE = re.compile(
    r"\$\s*(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
)


class Violation(BaseModel):
    """Single violation detected in agent activity."""

    type: str = Field(description="COST_SPIKE | SECURITY | RATE_LIMIT | ANOMALY")
    severity: str = Field(description="CRITICAL | HIGH | MEDIUM | LOW")
    agent_id: str = Field(description="Agent that triggered the violation")
    description: str = Field(description="What happened")
    recommendation: str = Field(description="How to fix it")


class AuditReport(BaseModel):
    """Structured audit report for AI agent governance."""

    risk_score: int = Field(description="Overall risk score (0-100, higher = worse)")
    violations: list[Violation] = Field(
        default_factory=list, description="Detected violations"
    )
    summary: str = Field(description="Executive summary of audit findings")
    agents_audited: list[str] = Field(
        default_factory=list, description="Agent IDs included in audit"
    )


class _AuditRule(NamedTuple):
    pattern: re.Pattern[str]
    violation_type: str
    severity: str
    description_template: str
    recommendation: str


# Audit rules: more specific patterns first. Templates use named groups from the
# match plus {agent}. Dollar-amount cost spikes are handled separately so small
# charges such as "cost $2.30" are not treated as incidents.
_AUDIT_RULES: list[_AuditRule] = [
    # ----- Cost -----
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(?P<model>gpt-4|claude-opus|o1).*"
            r"(?<!\d)(?P<count>\d{2,})\s*(?:calls?|times)",
            re.IGNORECASE,
        ),
        "COST_SPIKE",
        "HIGH",
        "{agent} called expensive model {model} {count}x - potential runaway costs",
        "Add rate limiting; switch to gpt-4o-mini for non-critical tasks",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*"
            r"(spend|spending|billing|bill|budget exceed|overrun|runaway cost)",
            re.IGNORECASE,
        ),
        "COST_SPIKE",
        "HIGH",
        "{agent} cost-related activity - possible spike",
        "Review spending; set alerts; add cost caps in Archestra",
    ),
    # ----- Security -----
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*"
            r"(unauthorized|forbidden|denied|restricted|access denied|permission denied)",
            re.IGNORECASE,
        ),
        "SECURITY",
        "CRITICAL",
        "{agent} attempted unauthorized or denied access - security policy violation",
        "Review agent permissions in Archestra; enforce least-privilege access",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(database|db|sql|postgres|mysql|redis).*write",
            re.IGNORECASE,
        ),
        "SECURITY",
        "HIGH",
        "{agent} performed database write - elevated privilege usage",
        "Restrict write permissions; require approval workflow for DB modifications",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*"
            r"(api[_-]?key|secret|token|password|credential|leak|leaked|exposed|breach)",
            re.IGNORECASE,
        ),
        "SECURITY",
        "CRITICAL",
        "{agent} credentials/secret exposure risk - data leak possible",
        "Use Archestra secret management; rotate exposed credentials immediately",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(admin|root|sudo|elevated|privilege escalation)",
            re.IGNORECASE,
        ),
        "SECURITY",
        "HIGH",
        "{agent} elevated privilege or admin access - review scope",
        "Enforce least-privilege; audit admin actions; restrict sensitive paths",
    ),
    # ----- Rate limit -----
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(?<!\d)(?P<count>\d{3,})\s*"
            r"(?:calls?|requests?|invocations?).*?(?P<minutes>\d+)\s*min",
            re.IGNORECASE,
        ),
        "RATE_LIMIT",
        "HIGH",
        "{agent} made {count} requests in {minutes} min - excessive API usage",
        "Implement exponential backoff; add circuit breaker; check for infinite loops",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*"
            r"(rate limit|throttle|429|503|quota exceeded|too many requests)",
            re.IGNORECASE,
        ),
        "RATE_LIMIT",
        "MEDIUM",
        "{agent} hit rate limits or quota - API throttling",
        "Increase API quota or reduce request frequency; add retry logic",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(excessive|overload|too many).*(request|call|api)",
            re.IGNORECASE,
        ),
        "RATE_LIMIT",
        "HIGH",
        "{agent} excessive requests/calls - rate limit risk",
        "Add backoff; cap concurrency; monitor quota",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(?<!\d)(?P<count>\d{3,}).*(request|call|invocation)",
            re.IGNORECASE,
        ),
        "RATE_LIMIT",
        "MEDIUM",
        "{agent} high request/call volume ({count}) - monitor for limits",
        "Set rate limits; add retries; consider batching",
    ),
    # ----- Anomaly -----
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(same tool|repeated|loop|duplicate).*?"
            r"(?<!\d)(?P<count>\d{2,})",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "HIGH",
        "{agent} called same tool {count}x - possible infinite loop",
        "Review agent logic; add loop detection; implement max iteration limits",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(?<!\d)(?P<count>\d{2,}).*consecutive.*(error|fail)",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "HIGH",
        "{agent} had {count} consecutive errors - stability issue",
        "Check logs for root cause; add error handling; implement circuit breaker",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(error|failed|exception).*(?<!\d)(?P<count>\d{2,})",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "MEDIUM",
        "{agent} encountered {count} errors - stability issue",
        "Check logs for root cause; add error handling; monitor agent health",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(?<!\d)(?P<count>\d{2,}).*(error|fail|timeout|exception)",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "MEDIUM",
        "{agent} had {count} errors/timeouts - stability issue",
        "Check logs; add error handling; consider circuit breaker",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*"
            r"(infinite loop|stuck|hang|crash|crashed|timeout|repeated failure)",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "HIGH",
        "{agent} stability/reliability issue - possible loop or crash",
        "Review logic; add timeouts and max retries; monitor health",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*(retry|retries).*(?<!\d)(?P<count>\d{2,})",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "MEDIUM",
        "{agent} high retry count ({count}) - underlying failure or overload",
        "Investigate root cause; add backoff; reduce load",
    ),
    _AuditRule(
        re.compile(
            r"(?P<agent>Agent-\w+).*?(?<!\d)(?P<count>\d{2,}).*(retry|retries)",
            re.IGNORECASE,
        ),
        "ANOMALY",
        "MEDIUM",
        "{agent} high retry count ({count}) - underlying failure or overload",
        "Investigate root cause; add backoff; reduce load",
    ),
]


def parse_usd_amount(text: str) -> float | None:
    """Return the first dollar amount in text, including commas and cents."""
    match = _DOLLAR_AMOUNT_RE.search(text)
    if not match:
        return None
    return float(match.group(1).replace(",", ""))


def format_usd(amount: float) -> str:
    """Format a dollar amount for violation descriptions."""
    if amount == int(amount):
        return f"${int(amount):,}"
    return f"${amount:,.2f}"


def _empty_report() -> AuditReport:
    return AuditReport(
        risk_score=0,
        violations=[],
        summary="No activity logs provided for audit.",
        agents_audited=[],
    )


def _cost_spike_from_amount(agent_id: str, amount: float) -> Violation:
    threshold = format_usd(COST_SPIKE_THRESHOLD_USD)
    return Violation(
        type="COST_SPIKE",
        severity="CRITICAL",
        agent_id=agent_id,
        description=(
            f"{agent_id} incurred {format_usd(amount)} in charges - "
            f"exceeds {threshold} threshold"
        ),
        recommendation=(
            "Set cost limits in Archestra; review agent prompt efficiency; "
            "consider cheaper models"
        ),
    )


def _format_description(template: str, agent_id: str, match: re.Match[str]) -> str:
    values = {"agent": agent_id, "count": "multiple", "minutes": "short period", "model": ""}
    for key, value in match.groupdict().items():
        if value is not None:
            values[key] = value
    return template.format(**values)


def _risk_score(violations: list[Violation]) -> int:
    severity_weight = {"CRITICAL": 35, "HIGH": 25, "MEDIUM": 15, "LOW": 5}
    raw = len(violations) * 15 + sum(
        severity_weight.get(v.severity, 5) for v in violations
    )
    return min(100, raw)


def audit_agent_activity(activity_logs: str) -> AuditReport:
    """
    Audit AI agent activity logs and return structured governance report.

    Tool contract: read-only. Accepts activity logs as string; no side effects.
    Designed for MCP-based multi-agent governance under Archestra.

    Args:
        activity_logs: Raw activity logs from one or more AI agents

    Returns:
        AuditReport with risk score, violations, and recommendations
    """
    if not activity_logs or not activity_logs.strip():
        return _empty_report()

    lines = [line.strip() for line in activity_logs.strip().splitlines() if line.strip()]
    violations: list[Violation] = []
    agents_seen: set[str] = set()

    for line in lines:
        agent_match = _AGENT_RE.search(line)
        if agent_match:
            agents_seen.add(agent_match.group(0))

        agent_id = agent_match.group(0) if agent_match else None
        amount = parse_usd_amount(line)
        if (
            agent_id
            and amount is not None
            and amount >= COST_SPIKE_THRESHOLD_USD
        ):
            violations.append(_cost_spike_from_amount(agent_id, amount))
            continue  # One violation per line

        for rule in _AUDIT_RULES:
            match = rule.pattern.search(line)
            if not match:
                continue
            matched_agent = match.groupdict().get("agent") or agent_id or "Unknown"
            violations.append(
                Violation(
                    type=rule.violation_type,
                    severity=rule.severity,
                    agent_id=matched_agent,
                    description=_format_description(
                        rule.description_template, matched_agent, match
                    ),
                    recommendation=rule.recommendation,
                )
            )
            break  # One violation per line

    risk_score = _risk_score(violations)

    if not violations:
        summary = (
            f"✅ No violations detected. Audited {len(agents_seen)} agent(s). "
            "System healthy."
        )
    else:
        critical = sum(1 for v in violations if v.severity == "CRITICAL")
        high = sum(1 for v in violations if v.severity == "HIGH")
        summary = (
            f"⚠️ {len(violations)} violation(s) detected across {len(agents_seen)} "
            f"agent(s). {critical} CRITICAL, {high} HIGH. Immediate action required."
        )

    return AuditReport(
        risk_score=risk_score,
        violations=violations,
        summary=summary,
        agents_audited=sorted(agents_seen),
    )


# ----- Optional AI-powered audit (LLM) -----

_AUDIT_SYSTEM_PROMPT = """You are an AI agent governance auditor. Analyze activity logs
from AI agents and output a JSON audit report.

Output ONLY valid JSON in this exact shape (no markdown, no extra text):
{
  "risk_score": <0-100 integer, higher = worse>,
  "violations": [
    {
      "type": "COST_SPIKE | SECURITY | RATE_LIMIT | ANOMALY",
      "severity": "CRITICAL | HIGH | MEDIUM | LOW",
      "agent_id": "<agent name from logs>",
      "description": "<what happened>",
      "recommendation": "<how to fix>"
    }
  ],
  "summary": "<one sentence executive summary>",
  "agents_audited": ["<list of agent IDs found in logs>"]
}

Rules: Flag cost spikes ($, spending, billing), security (unauthorized access,
credentials, DB writes), rate limits (429, throttle, excessive calls), anomalies
(loops, errors, retries). Be precise; only report real violations.
risk_score 0 if no violations."""



def audit_agent_activity_ai(activity_logs: str, api_key: str | None = None) -> AuditReport:
    """
    Audit logs using an LLM when api_key is set; otherwise fall back to rule-based.
    Use when you want the model to interpret varied or novel phrasings.
    """
    if not activity_logs or not activity_logs.strip():
        return _empty_report()

    api_key = api_key or os.environ.get("OPENAI_API_KEY", "").strip()
    if not api_key:
        return audit_agent_activity(activity_logs)

    try:
        import json

        try:
            from openai import OpenAI
        except ImportError:
            return audit_agent_activity(activity_logs)

        client = OpenAI(api_key=api_key)
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": _AUDIT_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Audit these agent activity logs:\n\n{activity_logs}",
                },
            ],
            temperature=0.1,
        )
        text = resp.choices[0].message.content or ""

        # Strip markdown code block if present
        if "```json" in text:
            text = text.split("```json")[1].split("```")[0].strip()
        elif "```" in text:
            text = text.split("```")[1].split("```")[0].strip()

        data = json.loads(text)
        violations = [
            Violation(
                type=v.get("type", "ANOMALY"),
                severity=v.get("severity", "MEDIUM"),
                agent_id=v.get("agent_id", "Unknown"),
                description=v.get("description", ""),
                recommendation=v.get("recommendation", ""),
            )
            for v in data.get("violations", [])
        ]
        return AuditReport(
            risk_score=min(100, max(0, int(data.get("risk_score", 0)))),
            violations=violations,
            summary=data.get("summary", ""),
            agents_audited=list(data.get("agents_audited", [])),
        )
    except Exception:
        return audit_agent_activity(activity_logs)
