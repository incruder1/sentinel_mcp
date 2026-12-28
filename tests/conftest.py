"""Shared pytest fixtures. Tests never call OpenAI or the network."""

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture(autouse=True)
def _no_openai_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)
