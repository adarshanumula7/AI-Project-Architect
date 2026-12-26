# Workflow WF-001: Provider Selection, BYOK Validation & Usage/Rate-Limit Tracking

- **Workflow ID:** `WF-001`
- **Associated Requirements:** `BR-002`, `BR-005`, `BRL-004`, `BRL-005`, `FR-001`–`FR-005`, `FR-022`–`FR-024`, `FR-026`, `NFR-001`
- **Purpose & Business Objective:** Enable users to switch between OpenAI, Groq, and HuggingFace using personal BYOK keys, tune `temperature` in UI (with pipeline `top_p`/`max_tokens`), and monitor session usage + remaining API limits.
- **Actors & Participating Components:** End User (`ROLE-001`), `CMP-UI`, `CMP-SES`, `CMP-LLM` (`LLMGateway`), `CMP-USG` (`UsageQuotaTracker`), External Provider APIs.
- **Preconditions & Trigger:** Active Streamlit session; user opens sidebar configuration or triggers an LLM call.

## Step-by-Step Execution Flow
1. **Frontend Interactions (`CMP-UI`):** User selects `provider` (`openai`/`groq`/`huggingface`), picks `model` (or custom ID), enters masked `api_key`, and sets `temperature` (`0.0`–`1.0`).
2. **Session Storage (`CMP-SES`):** `st.session_state["api_keys"][provider]` stores the key in RAM only (`BRL-005`).
3. **Pre-Flight Validation (`CMP-LLM`):** When an action invokes `LLMGateway.generate()`, gateway checks `api_key.strip() != ""`; if empty, aborts before HTTP call (`BRL-004`).
4. **Backend Logic & Parameter Mapping:** Gateway constructs `provider/model`, reads `top_p=0.95` and `max_tokens=4096` from `PipelineConfig`, and `temperature` from `SidebarConfig`.
5. **External API Interaction:** Calls `litellm.completion(..., api_key=api_key, return_response_headers=True)`.
6. **Storage / State Updates (`CMP-USG`):** Extracts token counts (`prompt_tokens`, `completion_tokens`, `total_tokens`) and case-insensitive `x-ratelimit-*` headers into `UsageSummary` in `st.session_state`.
7. **Decision Branches & Exceptions:**
   - `401/403` → UI shows `"Authentication failed for <provider>. Verify your API key."`
   - `429` → UI shows `"Rate limit reached"` + `reset_requests`/`retry_after` without wiping session docs.
   - HuggingFace header omitted → Usage meter shows session totals + `"Provider limits: N/A (not returned in header)"`.
8. **Expected Outputs & Postconditions:** Assistant returns completion; sidebar usage panel updates live; zero key leakage.

```mermaid
sequenceDiagram
    participant U as User
    participant UI as CMP-UI
    participant LLM as CMP-LLM (LiteLLM)
    participant API as OpenAI/Groq/HF
    participant USG as CMP-USG
    U->>UI: Select provider, model, BYOK key, temperature
    U->>UI: Trigger SDLC generation
    alt Key is empty
        UI-->>U: Block call & show MissingAPIKey warning
    else Key present
        UI->>LLM: generate(messages, cfg, api_key)
        LLM->>API: HTTPS completion (per-call key)
        alt HTTP 200 OK
            API-->>LLM: Text + usage + x-ratelimit-* headers
            LLM->>USG: record(tokens, rate_limits)
            LLM-->>UI: Markdown text
            UI-->>U: Render output + updated Usage & Quota meter
        else HTTP 401/429
            API-->>LLM: Error
            LLM-->>UI: Redacted domain error (with reset time on 429)
        end
    end
```