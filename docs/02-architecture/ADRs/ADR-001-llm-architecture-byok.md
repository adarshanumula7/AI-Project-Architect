# ADR-001: Unified LLM Gateway via LiteLLM with Session-Scoped BYOK & Quota Telemetry

- **Document ID:** `DOC-ADR-001`
- **Version:** 0.2.0
- **Status:** Approved
- **Date:** 2026-12-26
- **Linked Requirements:** `FR-001`–`FR-005`, `FR-022`–`FR-024`, `FR-026`, `NFR-001`

## Context
v2 requires switching between **OpenAI**, **Groq**, and **HuggingFace** models selected from the Streamlit UI using **BYOK** keys, passing `temperature` from UI and `top_p`/`max_tokens` from pipeline config, and showing **API usage + remaining rate limits**.

## Decision
Use **LiteLLM (`litellm`)** wrapped in `CMP-LLM` (`LLMGateway`), passing `api_key` explicitly per call and enabling `litellm.return_response_headers = True`.

## Rationale & Alternatives
- **Rejected — Three Separate Provider Packages:** Duplicates auth, error-mapping, and hides raw HTTP rate-limit headers.
- **Chosen — LiteLLM:** Single normalized interface across OpenAI, Groq, and HuggingFace; allows per-request `api_key` without mutating `os.environ` (essential in multi-session Streamlit); exposes `x-ratelimit-*` headers consistently alongside normalized `usage` token counts.

## Consequences
- **Positive:** Seamless provider switching, zero cross-session key leakage, live RPM/TPM/RPD visibility for OpenAI and Groq.
- **Mitigation:** When HuggingFace Inference Providers omit rate-limit headers, `CMP-USG` gracefully displays session token/request totals plus `"Limit headers not exposed by provider"`.