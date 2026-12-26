# Technical Design Document (TDD): Unified LLM Gateway & Usage Tracker

- **Document ID:** `DOC-TDD-LLM`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked HLD Components:** `CMP-LLM`, `CMP-USG`
- **Linked Requirements:** `FR-001`–`FR-005`, `FR-022`–`FR-024`, `FR-026`, `NFR-001`

## 1. Purpose & Responsibilities
Replaces `MockLLM` and the incomplete `Pipeline` stub in `developer_v2/pipeline.py` with a unified **LiteLLM** gateway supporting **OpenAI**, **Groq**, and **HuggingFace** via per-call BYOK keys, safe parameter mapping (`temperature`, `top_p`, `max_tokens`), and real-time token + API rate-limit telemetry.

## 2. Internal Architecture & Layers

```mermaid
flowchart LR
    Orc[CMP-ORC] --> GW[LiteLLMGateway]
    GW --> Catalog[ProviderModelCatalog]
    GW --> Mapper[SafeParamMapper]
    GW --> LiteLLM[litellm.completion + return_response_headers]
    LiteLLM --> APIs[OpenAI / Groq / HuggingFace]
    APIs --> Headers[Usage + x-ratelimit-* Headers]
    Headers --> Tracker[UsageQuotaTracker]
```

## 3. Technologies & Libraries
- `litellm` (`litellm.completion`, `litellm.exceptions`)
- Standard library `dataclasses`, `datetime`

## 4. Internal Subcomponents
- **Provider Catalog:** Maps UI labels (`OpenAI`, `Groq`, `HuggingFace`) to LiteLLM model prefixes (`openai/...`, `groq/...`, `huggingface/...`) and default curated model lists + custom model ID support.
- **Safe Parameter Mapper (`FR-024`):** Normalizes `temperature` (`0.0`–`1.0`), `top_p` (`0.95`), `max_tokens` (`4096`), and drops unsupported kwargs per provider.
- **Header & Usage Extractor:** Reads `response.usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`) and `response._hidden_params["additional_headers"]` (`x-ratelimit-limit-requests`, `x-ratelimit-remaining-requests`, `x-ratelimit-limit-tokens`, `x-ratelimit-remaining-tokens`, `x-ratelimit-reset-requests`, `x-ratelimit-reset-tokens`).
- **`UsageQuotaTracker`:** Maintains session totals and latest provider rate-limit snapshot (`RateLimitSnapshot`).

## 5. Interface Boundaries
- `LLMGateway.generate(messages, config: LLMRequestConfig, api_key: str) -> LLMResponse`
- `UsageQuotaTracker.record(response_meta) -> None`
- `UsageQuotaTracker.get_summary() -> UsageSummary`

## 6. Security & Error Handling
- Never assigns `api_key` to `os.environ`; passes `api_key=api_key` directly per `litellm.completion()` call.
- Redacts any accidental key echo in exception strings before returning UI-safe domain errors:
  - `MissingAPIKeyError`
  - `LLMAuthenticationError` (401/403)
  - `LLMRateLimitError` (429, includes `retry_after` if present)
  - `LLMModelNotFoundError` (404)
  - `LLMContextLengthError` (400 context overflow)

## 7. Performance & Scalability
- Stateless gateway; thread-safe across concurrent Streamlit user sessions because zero keys or provider states are stored in module globals.