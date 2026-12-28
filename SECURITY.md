# Security Policy

## Supported versions

This project is early-stage. Security fixes are applied on the default branch (`main`).

## Reporting a vulnerability

Please report security issues through GitHub private vulnerability reporting:

1. Open the repository on GitHub: https://github.com/incruder1/sentinel_mcp
2. Go to **Security → Report a vulnerability**
   (direct link: https://github.com/incruder1/sentinel_mcp/security/advisories/new)

Do not open a public issue for undisclosed vulnerabilities.

Include:

- A description of the issue and its impact
- Steps to reproduce
- Affected files or endpoints, if known

You should receive an acknowledgement through the GitHub advisory thread. Please give the maintainer a reasonable window to investigate before any public disclosure.

## Scope notes

SentinelMCP reads agent activity logs and returns a structured report. The optional LLM path sends log text to OpenAI when `OPENAI_API_KEY` is set and `use_ai=true`. Do not put production secrets in logs you submit to a public demo.
