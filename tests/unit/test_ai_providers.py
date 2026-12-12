"""Unit tests for multi-provider AI gateway abstraction, cost estimation and circuit breakers."""

from __future__ import annotations

from app.ai.providers import CircuitBreaker, ProviderRegistry


def test_provider_discovery_defaults_to_local_fallback(monkeypatch):
    for var in ("AWS_BEDROCK_REGION", "BEDROCK_MODEL_ID", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "OLLAMA_BASE_URL"):
        monkeypatch.delenv(var, raising=False)
    reg = ProviderRegistry()
    caps = {c.provider_id: c for c in reg.discover_capabilities()}
    assert caps["local"].configured is True
    assert caps["local"].mode == "local_fallback"
    assert caps["bedrock"].configured is False
    assert caps["openai_compatible"].configured is False
    assert caps["anthropic_compatible"].configured is False
    assert caps["ollama"].configured is False
    assert reg.select_provider("bedrock").provider_id == "local"


def test_circuit_breaker_opens_and_falls_back(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    reg = ProviderRegistry()
    assert reg.select_provider("ollama").provider_id == "ollama"

    cb = reg.get_breaker("ollama")
    for _ in range(cb.failure_threshold):
        cb.record_failure()
    assert cb.is_open() is True
    assert reg.select_provider("ollama").provider_id == "local"

    cb.record_success()
    assert cb.is_open() is False


def test_cost_estimation():
    reg = ProviderRegistry()
    assert reg.estimate_cost_usd("local", input_tokens=5000, output_tokens=1000) == 0.0
    cost = reg.estimate_cost_usd("bedrock", input_tokens=1000, output_tokens=1000)
    assert cost == 0.018
    assert CircuitBreaker().is_open() is False
