"""FastAPI endpoint tests. No network or OpenAI calls."""

from fastapi.testclient import TestClient


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "SentinelMCP-Auditor",
        "version": "1.0.0",
    }


def test_audit_rule_based(client: TestClient):
    response = client.post(
        "/audit",
        json={
            "activity_logs": "Agent-X: cost $500 in 1hr\nAgent-Y: API_KEY exposed in logs"
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["risk_score"] == 100
    assert body["agents_audited"] == ["Agent-X", "Agent-Y"]
    types = {v["type"] for v in body["violations"]}
    assert types == {"COST_SPIKE", "SECURITY"}
    assert all("severity" in v and "recommendation" in v for v in body["violations"])


def test_audit_clean_logs(client: TestClient):
    response = client.post(
        "/audit",
        json={
            "activity_logs": (
                "Agent-Assistant: Normal operation - 15 successful tool "
                "invocations, cost $2.30"
            )
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["risk_score"] == 0
    assert body["violations"] == []


def test_audit_use_ai_without_key_falls_back(client: TestClient):
    payload = {"activity_logs": "Agent-Y: API_KEY exposed in logs", "use_ai": True}
    ai_response = client.post("/audit", json=payload)
    rule_response = client.post(
        "/audit", json={"activity_logs": payload["activity_logs"]}
    )
    assert ai_response.status_code == 200
    assert ai_response.json() == rule_response.json()


def test_audit_requires_activity_logs(client: TestClient):
    response = client.post("/audit", json={})
    assert response.status_code == 422


def test_mock_data(client: TestClient):
    response = client.get("/mock-data")
    assert response.status_code == 200
    body = response.json()
    assert "logs" in body
    assert "Agent-A" in body["logs"]
    assert "Agent-E" in body["logs"]

    audit = client.post("/audit", json={"activity_logs": body["logs"]})
    assert audit.status_code == 200
    report = audit.json()
    types = {v["type"] for v in report["violations"]}
    assert {"COST_SPIKE", "SECURITY", "RATE_LIMIT", "ANOMALY"} <= types
    assert "Agent-E" in report["agents_audited"]
    agent_e = [v for v in report["violations"] if v["agent_id"] == "Agent-E"]
    assert agent_e == []


def test_ui_and_api_info(client: TestClient):
    ui = client.get("/")
    assert ui.status_code == 200
    assert "SentinelMCP" in ui.text

    info = client.get("/api")
    assert info.status_code == 200
    assert "/audit" in info.json()["endpoints"]
