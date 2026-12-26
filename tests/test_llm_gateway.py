from __future__ import annotations

import pytest

from src.llm_gateway import (
    LLMGateway,
    LLMRequestConfig,
    MissingAPIKeyError,
    UsageQuotaTracker,
)


def test_missing_api_key_raises_before_network_call() -> None:
    gw = LLMGateway()
    cfg = LLMRequestConfig(provider="openai", model="gpt-4o-mini")
    with pytest.raises(MissingAPIKeyError):
        gw.generate([{"role": "user", "content": "hi"}], cfg, api_key="   ")


def test_gateway_records_tokens_and_rate_limit_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeMsg:
        content = "# SRS Output"

    class _FakeChoice:
        message = _FakeMsg()

    class _FakeUsage:
        prompt_tokens = 120
        completion_tokens = 80
        total_tokens = 200

    class _FakeResponse:
        choices = [_FakeChoice()]
        usage = _FakeUsage()
        _hidden_params = {
            "additional_headers": {
                "X-RateLimit-Limit-Requests": "14400",
                "X-RateLimit-Remaining-Requests": "14399",
                "X-RateLimit-Remaining-Tokens": "5800",
            }
        }

    captured: dict[str, object] = {}

    def _fake_completion(**kwargs: object) -> _FakeResponse:
        captured.update(kwargs)
        return _FakeResponse()

    monkeypatch.setattr("litellm.completion", _fake_completion)

    gw = LLMGateway()
    tracker = UsageQuotaTracker()
    cfg = LLMRequestConfig(provider="groq", model="llama-3.3-70b-versatile", temperature=0.25)

    text = gw.generate([{"role": "user", "content": "Plan app"}], cfg, "secret-key-123", tracker)
    assert text == "# SRS Output"
    assert captured["model"] == "groq/llama-3.3-70b-versatile"
    assert captured["api_key"] == "secret-key-123"

    summary = tracker.get_summary()
    assert summary.total_requests == 1
    assert summary.total_tokens == 200
    assert summary.rate_limits.remaining_requests == "14399"
    assert summary.rate_limits.remaining_tokens == "5800"