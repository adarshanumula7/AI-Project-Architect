# Low-Level Design (LLD): LiteLLM Gateway, Pipeline & Usage Tracker (`llm_gateway.py` & `pipeline.py`)

- **Document ID:** `DOC-LLD-LLM`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDD:** `DOC-TDD-LLM` | **Linked Reqs:** `FR-001`–`FR-005`, `FR-022`–`FR-024`, `FR-026`, `NFR-001`

## 1. Module Purpose
Implements unified OpenAI/Groq/HuggingFace completion via `LiteLLM`, per-call BYOK auth, safe hyperparameter mapping, live rate-limit header extraction, and completes `developer_v2/pipeline.py` (fixing the `HuggingFaceEmbedding` class-vs-instance bug and replacing `MockLLM`).

## 2. Data Models & Catalog

```python
PROVIDER_MODELS: dict[str, list[str]] = {
    "openai": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"],
    "groq": ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"],
    "huggingface": ["meta-llama/Llama-3.3-70B-Instruct", "Qwen/Qwen2.5-72B-Instruct"],
}

@dataclass
class PipelineConfig:
    similarity_top_k: int = 5
    similarity_cutoff: float = 0.0
    top_p: float = 0.95
    max_tokens: int = 4096

@dataclass
class LLMRequestConfig:
    provider: Literal["openai", "groq", "huggingface"]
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
    rate_limits: RateLimitSnapshot = field(default_factory=RateLimitSnapshot)
```

## 3. Class & Method Signatures
- `LLMGateway.generate(messages: list[dict[str, str]], cfg: LLMRequestConfig, api_key: str, usage_tracker: UsageQuotaTracker) -> str`:
  1. Validates `api_key.strip()` non-empty (else raises `MissingAPIKeyError`).
  2. Sets `litellm.return_response_headers = True` and builds `model_name = f"{cfg.provider}/{cfg.model}"` (avoiding double-prefix if already prefixed).
  3. Calls `litellm.completion(model=model_name, messages=messages, api_key=api_key, temperature=cfg.temperature, top_p=cfg.top_p, max_tokens=cfg.max_tokens)`.
  4. Extracts `usage` (`prompt_tokens`, `completion_tokens`, `total_tokens`) and `response._hidden_params.get("additional_headers", {})` case-insensitively for `x-ratelimit-*` headers, updating `usage_tracker`.
  5. Maps LiteLLM exceptions (`AuthenticationError`, `RateLimitError`, `NotFoundError`, `ContextWindowExceededError`) to clean domain errors with API key redacted.
- **`Pipeline` (`pipeline.py` refactored):**
  - `__init__(self, embed_model: BaseEmbedding, config: PipelineConfig | None = None)` — fixes `DataIngestionModule(embed_model=embed_model, embedding_dim=384)` (passing the **instance**, not class!) and wires `LLMGateway`, `PromptContextAssembler`, and `SDLCOrchestrator`.

## 4. Security
- Never passes `api_key` into `os.environ` or log messages.
- Strips `api_key` substring if any provider exception text echoes authorization headers.