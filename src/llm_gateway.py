from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

import litellm

ProviderName = Literal["openai", "groq", "huggingface"]

PROVIDER_MODELS: dict[ProviderName, list[str]] = {
    "openai": [
        "gpt-4o-mini",
        "gpt-4o",
        "gpt-4.1-mini",
        "gpt-4.1",
    ],
    "groq": [
        "llama-3.3-70b-versatile",
        "llama-3.1-8b-instant",
        "mixtral-8x7b-32768",
        "qwen/qwen3-32b",
    ],
    "huggingface": [
        "meta-llama/Llama-3.3-70B-Instruct",
        "Qwen/Qwen2.5-72B-Instruct",
        "mistralai/Mistral-7B-Instruct-v0.3",
    ],
}


class LLMGatewayError(Exception):
    """Base error raised by LLMGateway with redacted secret safety."""


class MissingAPIKeyError(LLMGatewayError):
    """Raised when a BYOK key is missing or empty."""


class LLMAuthenticationError(LLMGatewayError):
    """Raised when provider rejects the BYOK API key."""


class LLMRateLimitError(LLMGatewayError):
    """Raised when provider returns HTTP 429 rate-limit / quota exhaustion."""

    def __init__(self, message: str, retry_after: str | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class LLMModelNotFoundError(LLMGatewayError):
    """Raised when the chosen model ID is unavailable or invalid."""


class LLMContextLengthError(LLMGatewayError):
    """Raised when prompt exceeds provider model context length."""


@dataclass
class PipelineConfig:
    similarity_top_k: int = 5
    similarity_cutoff: float = 0.0
    top_p: float = 0.95
    max_tokens: int = 4096

    def __post_init__(self) -> None:
        if self.similarity_top_k < 1:
            raise ValueError("similarity_top_k must be >= 1.")
        if not (0.0 <= self.similarity_cutoff <= 1.0):
            raise ValueError("similarity_cutoff must be between 0.0 and 1.0.")
        if not (0.0 < self.top_p <= 1.0):
            raise ValueError("top_p must be in (0.0, 1.0].")
        if self.max_tokens < 1:
            raise ValueError("max_tokens must be >= 1.")


@dataclass
class LLMRequestConfig:
    provider: ProviderName
    model: str
    temperature: float = 0.3
    top_p: float = 0.95
    max_tokens: int = 4096


@dataclass
class RateLimitSnapshot:
    limit_requests: str | None = None
    remaining_requests: str | None = None
    limit_tokens: str | None = None
    remaining_tokens: str | None = None
    reset_requests: str | None = None
    reset_tokens: str | None = None
    updated_at: str = ""


@dataclass
class UsageSummary:
    total_requests: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    last_provider: str = ""
    last_model: str = ""
    rate_limits: RateLimitSnapshot = field(default_factory=RateLimitSnapshot)


class UsageQuotaTracker:
    """Tracks cumulative session token/request usage and provider rate-limit headers."""

    def __init__(self) -> None:
        self.summary = UsageSummary()

    def record(
        self,
        provider: str,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
        total_tokens: int,
        headers: dict[str, Any] | None = None,
    ) -> None:
        self.summary.total_requests += 1
        self.summary.prompt_tokens += max(0, int(prompt_tokens))
        self.summary.completion_tokens += max(0, int(completion_tokens))
        self.summary.total_tokens += max(0, int(total_tokens))
        self.summary.last_provider = provider
        self.summary.last_model = model

        norm_headers = {str(k).lower(): str(v) for k, v in (headers or {}).items() if v is not None}
        now_iso = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")

        self.summary.rate_limits = RateLimitSnapshot(
            limit_requests=norm_headers.get("x-ratelimit-limit-requests"),
            remaining_requests=norm_headers.get("x-ratelimit-remaining-requests"),
            limit_tokens=norm_headers.get("x-ratelimit-limit-tokens"),
            remaining_tokens=norm_headers.get("x-ratelimit-remaining-tokens"),
            reset_requests=norm_headers.get("x-ratelimit-reset-requests"),
            reset_tokens=norm_headers.get("x-ratelimit-reset-tokens"),
            updated_at=now_iso,
        )

    def get_summary(self) -> UsageSummary:
        return self.summary


def _redact_secret(text: str, secret: str) -> str:
    if secret and secret in text:
        return text.replace(secret, "***REDACTED***")
    return text


def _build_litellm_model(provider: ProviderName, model: str) -> str:
    clean_model = model.strip()
    prefix = f"{provider}/"
    if clean_model.startswith(prefix):
        return clean_model
    return f"{prefix}{clean_model}"


class LLMGateway:
    """Unified multi-provider BYOK gateway powered by LiteLLM."""

    def generate(
        self,
        messages: list[dict[str, str]],
        cfg: LLMRequestConfig,
        api_key: str,
        usage_tracker: UsageQuotaTracker | None = None,
    ) -> str:
        clean_key = (api_key or "").strip()
        if not clean_key:
            raise MissingAPIKeyError(
                f"Please enter your {cfg.provider.upper()} API key in the sidebar before sending a prompt."
            )

        if not cfg.model.strip():
            raise LLMModelNotFoundError("Please select or enter a valid model name.")

        litellm_model = _build_litellm_model(cfg.provider, cfg.model)
        temperature = max(0.0, min(1.0, float(cfg.temperature)))

        # Enable response header capture without mutating global os.environ for BYOK keys
        litellm.return_response_headers = True

        kwargs: dict[str, Any] = {
            "model": litellm_model,
            "messages": messages,
            "api_key": clean_key,
            "temperature": temperature,
            "top_p": float(cfg.top_p),
            "max_tokens": int(cfg.max_tokens),
            "drop_params": True,
        }

        try:
            response = litellm.completion(**kwargs)
        except litellm.AuthenticationError as exc:
            raise LLMAuthenticationError(
                f"Authentication failed for {cfg.provider} ({cfg.model}). Verify your BYOK API key."
            ) from exc
        except litellm.RateLimitError as exc:
            retry_after = None
            raw_resp = getattr(exc, "response", None)
            if raw_resp is not None and hasattr(raw_resp, "headers"):
                retry_after = raw_resp.headers.get("retry-after") or raw_resp.headers.get(
                    "x-ratelimit-reset-requests"
                )
            msg = f"Rate limit reached for {cfg.provider} ({cfg.model})."
            if retry_after:
                msg += f" Retry after: {retry_after}."
            raise LLMRateLimitError(msg, retry_after=retry_after) from exc
        except litellm.NotFoundError as exc:
            raise LLMModelNotFoundError(
                f"Model '{cfg.model}' was not found or is inaccessible on {cfg.provider}."
            ) from exc
        except litellm.ContextWindowExceededError as exc:
            raise LLMContextLengthError(
                f"Prompt exceeded the context window of {cfg.model}. Try resetting or attaching fewer chunks."
            ) from exc
        except Exception as exc:
            safe_msg = _redact_secret(str(exc), clean_key)
            raise LLMGatewayError(f"LLM request failed ({cfg.provider}): {safe_msg}") from exc

        content = ""
        choices = getattr(response, "choices", None) or []
        if choices:
            message = getattr(choices[0], "message", None)
            content = (getattr(message, "content", None) or "").strip()

        usage = getattr(response, "usage", None)
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage, "total_tokens", prompt_tokens + completion_tokens) or 0)

        hidden = getattr(response, "_hidden_params", None) or {}
        headers = hidden.get("additional_headers") if isinstance(hidden, dict) else None

        if usage_tracker is not None:
            usage_tracker.record(
                provider=cfg.provider,
                model=cfg.model,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                headers=headers if isinstance(headers, dict) else None,
            )

        return content