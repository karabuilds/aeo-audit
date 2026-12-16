"""Audit calls go to the official APIs, whatever base URL other tools set."""

from __future__ import annotations

import pytest

from aeo_audit.endpoints import DEFAULT_BASE_URLS, base_url


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
def test_sdk_base_url_variables_are_ignored(provider: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(f"{provider.upper()}_BASE_URL", "http://127.0.0.1:9/assistant-proxy")
    monkeypatch.delenv(f"AEO_{provider.upper()}_BASE_URL", raising=False)
    assert base_url(provider) == DEFAULT_BASE_URLS[provider]


def test_aeo_override_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9/assistant-proxy")
    monkeypatch.setenv("AEO_ANTHROPIC_BASE_URL", "https://gateway.example.com/anthropic")
    assert base_url("anthropic") == "https://gateway.example.com/anthropic"


def test_clients_get_the_official_url(monkeypatch: pytest.MonkeyPatch) -> None:
    from anthropic import Anthropic

    from aeo_audit.llm import ClaudeJSON

    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9/assistant-proxy")
    monkeypatch.delenv("AEO_ANTHROPIC_BASE_URL", raising=False)
    client = ClaudeJSON("test-key-not-real", "claude-haiku-5-5").client
    assert isinstance(client, Anthropic)
    assert str(client.base_url).rstrip("/") == "https://api.anthropic.com"
