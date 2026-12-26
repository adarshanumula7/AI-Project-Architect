# High-Level Design (HLD)
## AI Software Engineering Assistant Chatbot — Version 2 (v2)

- **Document ID:** `DOC-HLD`
- **Version:** 0.2.0
- **Status:** Approved
- **Date:** 2026-12-26
- **Upstream Baseline:** `DOC-SRS` v0.2.0 (`Approved`)

### Revision History
| Version | Date | Author | Description |
| :--- | :--- | :--- | :--- |
| 0.1.0 | 2026-12-26 | AI Software Architect | Initial HLD with C4 L1/L2/L3 diagrams and Data Flow |
| 0.2.0 | 2026-12-26 | AI Software Architect | Approved baseline; fixed Markdown nesting & aligned component IDs with Phase 3 TDDs |

---

## 1. System Context & Boundaries

### 1.1 Architectural Purpose
Version 2 transforms an unstructured user project idea (and optional reference documents or restored chat history) into an approved 5-stage SDLC documentation suite (`SRS`, `HLD`, `TDD`, `LLD`, `Workflows`).

### 1.2 System Boundaries
- **Inside Boundary:** Streamlit web UI, in-process Python backend (`SDLC Orchestrator`, `Context Assembler`, `Document Parser`, `RAG Engine`, `LLM Gateway`, `Usage Tracker`, `Session Manager`), shared read-only `384`-dim `HuggingFaceEmbedding` model, and per-session in-memory `FAISS` indices.
- **Outside Boundary:** End user's browser and external LLM APIs (**OpenAI**, **Groq**, **HuggingFace Inference APIs**) accessed via session-only BYOK keys.

### 1.3 C4 Level 1 — System Context Diagram

```mermaid
C4Context
    title System Context Diagram — AI Software Engineering Assistant Chatbot (v2)

    Person(user, "End User / Builder", "Provides project idea, BYOK key, optional docs or saved chat history, and approves each SDLC gate.")

    System(chatbot, "AI Software Engineering Assistant (v2)", "Streamlit + LlamaIndex + LiteLLM application guiding ideas through gated SDLC stages (SRS, HLD, TDD, LLD, Workflows).")

    System_Ext(openai, "OpenAI API", "External LLM completion & rate-limit header provider (BYOK).")
    System_Ext(groq, "Groq API", "High-speed external LLM completion & rate-limit header provider (BYOK).")
    System_Ext(hf_api, "HuggingFace Inference API", "External open-model LLM completion provider (BYOK).")

    Rel(user, chatbot, "Submits idea, uploads docs/history, sets temperature, approves gates, downloads .md & chat history", "HTTPS / Browser")
    Rel(chatbot, openai, "Sends grounded SDLC prompts with user OpenAI key", "HTTPS / REST")
    Rel(chatbot, groq, "Sends grounded SDLC prompts with user Groq key", "HTTPS / REST")
    Rel(chatbot, hf_api, "Sends grounded SDLC prompts with user HF token", "HTTPS / REST")
```

---

## 2. Overall Architecture & Patterns

### 2.1 Architectural Style: Modular Monolith (Ports & Adapters)
The application runs as an in-process **Modular Monolith** inside a single Streamlit Python runtime:
- **Why Modular Monolith?** Zero database/auth (`SRS` Out-of-Scope), ephemeral in-memory FAISS (`BRL-006`), and simple single-container deployment. Clean Python interfaces allow extracting the backend into FastAPI in future versions without rewriting core logic.

### 2.2 Core Patterns
1. **Finite State Machine (FSM):** Enforces strict SDLC approval gates (`BRL-001`–`BRL-003`).
2. **Unified Gateway / Adapter (`LiteLLM`):** Normalizes OpenAI, Groq, and HuggingFace behind `LLMGateway`, collecting usage & HTTP rate-limit headers uniformly.
3. **Validation + Extraction Pipeline (`MarkItDown`):** Pre-blocks image extensions, extracts digital text, and rejects zero-text scanned PDFs (`FR-027`).
4. **Session-Isolated State + Process-Cached Embeddings:** `st.session_state` isolates FAISS/chat/keys per user while `@st.cache_resource` shares the read-only `384`-dim embedding model once per host.

---

## 3. C4 Level 2 — Container Diagram

```mermaid
C4Container
    title Container Diagram — AI Software Engineering Assistant Chatbot (v2)

    Person(user, "End User", "Interacts via web browser")

    System_Boundary(app_host, "Streamlit Application Runtime (Python Process)") {
        Container(ui, "Streamlit Web UI", "Python / Streamlit", "Sidebar controls (provider, model, BYOK, temperature, usage meter), file uploaders, gated chat, .md & history export/import.")
        Container(backend, "Core Planning & RAG Engine", "Python / LlamaIndex / LiteLLM", "Orchestrates SDLC FSM, parses docs, builds session FAISS indices, assembles prompts, invokes LLMs.")
        Container(embed_cache, "Shared Embedding Cache", "st.cache_resource / HuggingFaceEmbedding (384-dim)", "Singleton read-only sentence-transformer model loaded once in CPU RAM.")
        Container(session_mem, "Per-Session State Store", "st.session_state + In-Memory FAISS", "Isolated FAISS index, chat messages, BYOK key, usage metrics, and approved SDLC docs.")
    }

    System_Ext(ext_llm, "External LLM Providers", "OpenAI / Groq / HuggingFace APIs")

    Rel(user, ui, "Uses", "HTTPS")
    Rel(ui, backend, "Dispatches user actions, uploads, approvals", "In-process Python calls")
    Rel(backend, embed_cache, "Computes 384-dim embeddings", "In-process")
    Rel(backend, session_mem, "Reads/writes session state & FAISS vectors", "In-process RAM")
    Rel(backend, ext_llm, "Calls LLM completion + reads rate-limit headers", "HTTPS")
```

---

## 4. Major Technical Components & C4 Level 3 Diagram

### 4.1 C4 Level 3 — Component Diagram

```mermaid
C4Component
    title Component Diagram — Core Application Architecture

    Component(ui_comp, "CMP-UI: Streamlit UI & Export Controller", "Streamlit", "Sidebar config, usage panel, uploaders, gated chat, copyable MD, .md & history downloads.")
    Component(session_mgr, "CMP-SES: Session & History Manager", "Python", "Initializes st.session_state; serializes/restores portable JSON history bundles without keys.")
    Component(orchestrator, "CMP-ORC: SDLC Orchestrator", "Python FSM", "Enforces DISCOVERY -> SRS -> HLD -> TDD -> LLD -> WORKFLOWS gates & revision loops.")
    Component(prompt_ctx, "CMP-CTX: Prompt & Context Assembler", "Python", "Combines stage instructions, approved docs, RAG chunks, and chat history within token budget.")
    Component(doc_parser, "CMP-PAR: Document Parser & Validator", "MarkItDown + Guard", "Blocks images & scanned PDFs; extracts clean Markdown/text from digital documents.")
    Component(rag_module, "CMP-RAG: RAG & Ingestion Engine", "LlamaIndex + FAISS", "Refactored DataIngestionModule: chunks, embeds, stores session FAISS, bypasses when 0 docs.")
    Component(llm_gateway, "CMP-LLM: Unified LLM Gateway", "LiteLLM", "Routes OpenAI/Groq/HF with per-call BYOK key; maps params; captures tokens & rate-limit headers.")
    Component(usage_tracker, "CMP-USG: Usage & Quota Tracker", "Python", "Accumulates session tokens/requests + latest provider remaining RPM/TPM/RPD limits.")

    Rel(ui_comp, session_mgr, "Reads/writes state, exports/imports history")
    Rel(ui_comp, doc_parser, "Submits uploaded files for validation & parsing")
    Rel(doc_parser, rag_module, "Passes validated IngestionInput objects")
    Rel(ui_comp, orchestrator, "Sends user prompts, approvals, revision feedback")
    Rel(orchestrator, prompt_ctx, "Requests bounded stage prompt")
    Rel(prompt_ctx, rag_module, "Calls similarity_search(top_k, cutoff) if total_vectors > 0")
    Rel(orchestrator, llm_gateway, "Calls completion(messages, key, temp, top_p, max_tokens)")
    Rel(llm_gateway, usage_tracker, "Updates token usage & rate-limit telemetry")
    Rel(ui_comp, usage_tracker, "Reads usage & remaining limits for sidebar display")
```

### 4.2 Component Responsibilities (WHAT, WHY, HOW)

| Component ID | Component | Linked Req(s) | WHAT & WHY | HOW It Interacts |
| :--- | :--- | :--- | :--- | :--- |
| `CMP-UI` | Streamlit UI & Export Controller | `FR-001`–`FR-003`, `FR-006`, `FR-015`, `FR-019`–`FR-022`, `FR-025`–`FR-027` | Renders controls, uploaders, usage panel, gated chat, copyable MD, and `.md`/history buttons. | Delegates actions to `CMP-SES`, `CMP-PAR`, `CMP-ORC`; reads `CMP-USG`. |
| `CMP-SES` | Session & History Manager | `BRL-005`, `BRL-006`, `FR-017`, `FR-025` | Owns `st.session_state` schema; exports/restores JSON history bundles excluding BYOK keys. | Read/written by `CMP-UI` and `CMP-ORC`. |
| `CMP-PAR` | Document Parser & Validator | `FR-007`, `FR-027`, `NFR-005` | Rejects image files & scanned PDFs; extracts clean text from supported digital files via `MarkItDown`. | Receives uploaded bytes from `CMP-UI`; passes `IngestionInput` to `CMP-RAG`. |
| `CMP-RAG` | RAG & Ingestion Engine | `FR-008`–`FR-011`, `FR-023`, `NFR-003` | Refactored `DataIngestionModule`: uses cached `384`-dim embeddings, session FAISS, cosine normalization, and 0-doc bypass. | Called by `CMP-PAR` (`ingest`) and `CMP-CTX` (`similarity_search`). |
| `CMP-ORC` | SDLC Orchestrator | `FR-012`–`FR-018`, `BRL-001`–`BRL-003` | Runs the strict 5-stage SDLC FSM (`SRS`→`HLD`→`TDD`→`LLD`→`Workflows`) and revision loops. | Orchestrates `CMP-CTX`, `CMP-LLM`, and `CMP-SES`. |
| `CMP-CTX` | Prompt & Context Assembler | `FR-010`, `FR-011`, `FR-017`, `NFR-006` | Builds stage prompts combining instructions, approved upstream docs, RAG chunks, and bounded chat history. | Queries `CMP-RAG` (when vectors > 0) and reads `CMP-SES`. |
| `CMP-LLM` | Unified LLM Gateway | `FR-004`, `FR-005`, `FR-022`–`FR-024`, `NFR-001` | Wraps `LiteLLM` (replacing `MockLLM`), injects per-call BYOK key, filters unsupported params, captures headers. | Called by `CMP-ORC`; writes telemetry to `CMP-USG`. |
| `CMP-USG` | Usage & Quota Tracker | `FR-026` | Tracks session prompt/completion/total tokens, request count, and latest `x-ratelimit-*` headers. | Updated by `CMP-LLM`; rendered by `CMP-UI`. |

---

## 5. End-to-End Data Flow

```mermaid
flowchart TD
    U[End User] -->|1. Select Provider, Model, BYOK Key, Temp| UI[CMP-UI: Streamlit UI]
    U -->|2a. Upload Reference Files| PAR[CMP-PAR: Document Parser & Validator]
    PAR -->|Image or Scanned PDF| WARN[UI Error: Images / Scanned PDFs Not Accepted]
    PAR -->|Valid Extracted Text| RAG[CMP-RAG: Session FAISS Engine]

    U -->|2b. Optional: Attach Saved Chat History JSON| SES[CMP-SES: Session & History Manager]
    SES -->|Restore Messages, Approved Docs, Stage| STATE[(st.session_state)]

    U -->|3. Idea / Feedback / Approve| ORC[CMP-ORC: SDLC Orchestrator]
    ORC -->|Read Stage & Approved Docs| STATE
    ORC -->|Assemble Prompt| CTX[CMP-CTX: Context Assembler]
    CTX -->|If total_vectors > 0: retrieve top_k| RAG
    CTX -->|If total_vectors == 0: skip RAG| CTX

    ORC -->|Messages + BYOK Key + Temp + top_p + max_tokens| LLM[CMP-LLM: LiteLLM Gateway]
    LLM -->|HTTPS Request| EXT[OpenAI / Groq / HuggingFace API]
    EXT -->|Completion + Token Usage + Rate-Limit Headers| LLM
    LLM -->|Record Usage & Limits| USG[CMP-USG: Usage Tracker]
    LLM -->|Markdown Output| ORC
    ORC -->|Save Draft & Await Approval| STATE
    STATE -->|Render Copyable MD + .md Download + History Download + Quota Meter| UI
```

---

## 6. External Integrations, Security & Deployment

### 6.1 External APIs
- **LiteLLM** (`litellm.completion(..., api_key=key, return_response_headers=True)`) routes to `openai/<model>`, `groq/<model>`, and `huggingface/<model>`.
- **OpenAI & Groq** return `x-ratelimit-limit-requests`, `x-ratelimit-remaining-requests`, `x-ratelimit-limit-tokens`, `x-ratelimit-remaining-tokens`, and reset headers. **HuggingFace** may omit some headers; `CMP-USG` displays `N/A` cleanly where absent.

### 6.2 Security & Isolation
- **BYOK Safety:** Keys are never written to `os.environ`, disk, logs, or exported `.json`/`.md` files.
- **Session Isolation:** `DataIngestionModule` lives inside `st.session_state`; only the stateless `384`-dim `HuggingFaceEmbedding` instance uses `@st.cache_resource`. Global `llama_index.core.Settings` mutation is removed from `DataIngestionModule.__init__` to prevent cross-session race conditions.

### 6.3 Deployment & Reliability
- Single-container deployment (Streamlit Community Cloud / Hugging Face Spaces / Docker).
- Handles `429` rate limits gracefully with retry/reset countdown messaging without losing approved SDLC artifacts.