# Software Requirements Specification (SRS)
## AI Software Engineering Assistant Chatbot — Version 2 (v2)

- **Document ID:** `DOC-SRS`
- **Version:** 0.2.0
- **Status:** Approved
- **Date:** 2026-12-26
- **Baseline Code Reference:** `developer_v2` (`README_v2.md`, `pipeline.py`, `data_ingestion.py`)

### Revision History
| Version | Date | Author | Description |
| :--- | :--- | :--- | :--- |
| 0.1.0 | 2026-12-26 | AI Software Architect | Initial SRS from discovery and `developer_v2` code |
| 0.2.0 | 2026-12-26 | AI Software Architect | Approved baseline; added `FR-025` (Chat History Export/Re-attach), `FR-026` (Usage & Rate-Limit Display), `FR-027` (Image & Scanned-PDF Rejection); locked scope & parameter semantics |

---

## 1. Project Overview, Objectives, and Scope

### 1.1 Background
Version 1 (v1) of the AI Software Engineering Assistant Chatbot was built with Python, Panel, and the Groq API for single-turn/conversational Q&A. Version 2 (v2) evolves the assistant into a structured, RAG-enabled **AI Software Architect & Planning Assistant** built with **Streamlit** and **LlamaIndex**.

### 1.2 Vision & Objectives (v2)
1. Transform a user's project idea into a structured project plan and complete SDLC documentation (`SRS`, `HLD`, `TDD`, `LLD`, `Workflows`).
2. Enforce a **step-by-step approval workflow** (`Discovery` → `SRS` → `HLD` → `TDD` → `LLD` → `Workflows`).
3. Support **multi-provider Bring Your Own Key (BYOK)** LLM execution (**OpenAI**, **Groq**, **HuggingFace**) with UI model selection and live API usage/limit display.
4. Support **session-isolated multi-format document ingestion** via LlamaIndex + FAISS, rejecting images and scanned PDFs, while operating reliably with **zero uploaded documents**.
5. Keep state **in-memory per session** while providing **individual `.md` downloads**, **copyable Markdown chat responses**, and **downloadable/re-attachable chat history** across reloads.

### 1.3 Scope

#### In Scope
- Streamlit UI with sidebar provider/model selection, masked BYOK key input, `temperature` slider, and API usage/limit telemetry.
- Unified LLM gateway supporting **OpenAI**, **Groq**, and **HuggingFace**.
- Pipeline-level hyperparameters (`similarity_top_k`, `similarity_cutoff`, `top_p`, `max_tokens`).
- Session-scoped file upload, multi-format text extraction, explicit rejection of images & scanned PDFs, and FAISS vector indexing (`384`-dim HuggingFace embeddings).
- Zero-document graceful fallback mode.
- Gated 5-stage SDLC FSM (`SRS`, `HLD`, `TDD`, `LLD`, `Workflows`) after Discovery.
- Copyable Markdown in chat, individual `.md` file download per stage, and downloadable/re-attachable chat history bundle.

#### Out of Scope (Confirmed)
- User authentication / login accounts.
- Database / persistent server-side project storage across browser reloads.
- Source code generation (v2 produces planning & architecture/design documentation only).
- Multi-user real-time collaboration.
- API billing / payment processing (only usage & API rate-limit visibility for the user's BYOK key).

---

## 2. Stakeholders and User Roles

| Role ID | Role Name | Description |
| :--- | :--- | :--- |
| `ROLE-001` | **End User / Builder** | Enters idea, selects provider/model, supplies BYOK key, optionally uploads reference files or previous chat history, approves SDLC stages, copies/downloads `.md` docs. |
| `ROLE-002` | **System Maintainer** | Tunes pipeline defaults (`similarity_top_k`, `similarity_cutoff`, `top_p`, `max_tokens`), manages model catalogs, and deploys the Streamlit app. |

---

## 3. Business Requirements & Business Rules

### 3.1 Business Requirements
| ID | Title | Description | Priority |
| :--- | :--- | :--- | :--- |
| `BR-001` | Guided Idea-to-Plan Transformation | Convert a raw software idea into a 5-stage SDLC documentation suite with mandatory user review gates. | Must Have |
| `BR-002` | BYOK Multi-Provider AI & Quota Visibility | Support OpenAI, Groq, and HuggingFace via user-supplied API keys and display session usage + API rate limits. | Must Have |
| `BR-003` | Session-Safe RAG with Zero-Doc Continuity | Ground generation in user-uploaded text documents per session, reject unsupported images/scanned PDFs, and operate seamlessly when zero docs are uploaded. | Must Have |
| `BR-004` | Portable Outputs & Session Continuity | Provide copyable Markdown in chat, individual `.md` downloads, and downloadable/re-attachable chat history for manual session resumption. | Must Have |
| `BR-005` | Tunable Generation & Retrieval Controls | Expose `temperature` in UI and configure `similarity_top_k`, `similarity_cutoff`, `top_p`, and `max_tokens` in the pipeline. | Should Have |

### 3.2 Business Rules
| ID | Rule | Linked BR |
| :--- | :--- | :--- |
| `BRL-001` | **Strict Gate Progression:** Downstream SDLC stages MUST NOT execute until the active stage is explicitly approved by the user. | `BR-001` |
| `BRL-002` | **Revision Loop:** Requesting revisions keeps the user in the current stage and incorporates feedback into the updated draft. | `BR-001` |
| `BRL-003` | **Upstream Authority:** Approved documents become immutable reference context for downstream stages (unless the user resets the session). | `BR-001` |
| `BRL-004` | **Zero-Key Block:** No LLM request may execute without a non-empty BYOK API key for the active provider. | `BR-002` |
| `BRL-005` | **Key Ephemerality:** API keys reside strictly in `st.session_state` RAM and MUST NEVER be written to disk, logs, exports, or chat history bundles. | `BR-002` |
| `BRL-006` | **Session Isolation:** Uploaded files, FAISS vectors, chat history, and generated docs are isolated per session (`st.session_state`). | `BR-003` |
| `BRL-007` | **Zero-Document Continuity:** When `total_vectors == 0`, RAG retrieval is bypassed cleanly with zero errors. | `BR-003` |
| `BRL-008` | **No Images / No Scanned PDFs:** Image files and image-only PDFs MUST be rejected with an explicit frontend notice. | `BR-003` |

---

## 4. Functional Requirements

### 4.1 Provider Selection, Model Catalog, BYOK & Usage (`BR-002`, `BR-005`)
| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| `FR-001` | Provider Selection | UI lets the user choose **OpenAI**, **Groq**, or **HuggingFace**. | Must Have |
| `FR-002` | Model Selection | UI lets the user select a model for the active provider (curated preset list + optional custom model ID). | Must Have |
| `FR-003` | BYOK API Key Input | UI renders a masked password input for the provider's API key stored solely in session RAM. | Must Have |
| `FR-004` | Key & API Error Handling | System validates non-empty key before dispatch and surfaces clear non-leaky errors on 401/403/404/429 failures. | Must Have |
| `FR-005` | Unified LLM Gateway | Backend routes all completions through one unified provider-agnostic library (`LiteLLM`). | Must Have |
| `FR-022` | UI `temperature` Control | Sidebar slider sets `temperature` (`0.0`–`1.0`, default `0.3`). | Must Have |
| `FR-023` | Pipeline Hyperparameters | Pipeline configures retrieval `similarity_top_k` (default `5`), `similarity_cutoff` (default `0.0`), LLM `top_p` (default `0.95`), and `max_tokens` (default `4096`). | Must Have |
| `FR-024` | Safe Parameter Mapping | Gateway strips/adapts provider-incompatible parameters before calling the external API. | Must Have |
| `FR-026` | Usage & Rate-Limit Display | UI tracks session requests/tokens (`prompt`, `completion`, `total`) and displays live API remaining requests/tokens & reset windows from provider headers (or `N/A` if unexposed by provider). | Must Have |

### 4.2 Document Upload, Validation & Session RAG (`BR-003`)
| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| `FR-006` | Session Multi-File Upload | UI accepts multiple uploaded reference files scoped to the active session. | Must Have |
| `FR-007` | Multi-Format Text Extraction | Parser extracts text from digital text-bearing formats (`.pdf`, `.docx`, `.pptx`, `.xlsx`, `.csv`, `.html`, `.json`, `.yaml`, `.txt`, `.md`, source code files). | Must Have |
| `FR-008` | Session-Scoped FAISS Indexing | Extracted text is chunked (`SentenceSplitter`), embedded (`384`-dim `HuggingFaceEmbedding`), and indexed in a session-local `FaissVectorStore`. | Must Have |
| `FR-009` | Incremental Upload & Deduplication | Additional files can be uploaded mid-session without wiping prior indexed files; empty/duplicate files trigger clear status notices. | Should Have |
| `FR-010` | Retrieval Grounding | When `total_vectors > 0`, pipeline retrieves up to `similarity_top_k` chunks (filtered by `similarity_cutoff`) and injects them into the stage prompt. | Must Have |
| `FR-011` | Zero-Document Bypass | When `total_vectors == 0`, retrieval is skipped cleanly without raising `RuntimeError`. | Must Have |
| `FR-027` | Reject Images & Scanned PDFs | Uploader & parser reject image files (`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.tiff`, `.webp`, `.svg`) and PDFs yielding `< 20` non-whitespace extracted chars, displaying an explicit frontend warning. | Must Have |

### 4.3 Guided SDLC Workflow & Approval Gates (`BR-001`)
| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| `FR-012` | Project Idea Intake | User submits a natural-language project idea to initiate the workflow. | Must Have |
| `FR-013` | 5-Stage SDLC FSM | System tracks state across: `IDEA_INTAKE` → `DISCOVERY` → `SRS_DRAFT` → `HLD_DRAFT` → `TDD_DRAFT` → `LLD_DRAFT` → `WORKFLOWS_DRAFT` → `COMPLETED`. | Must Have |
| `FR-014` | Discovery Clarification | System asks targeted clarifying questions before drafting `SRS.md` (unless user confirms proceeding with explicit assumptions). | Must Have |
| `FR-015` | Explicit Approval Gate | Each draft (`SRS`, `HLD`, `TDD`, `LLD`, `Workflows`) requires explicit user action: **Approve & Continue** or **Request Revisions**. | Must Have |
| `FR-016` | Revision Loop | Submitting feedback regenerates/refines only the active stage while keeping prior approved artifacts intact. | Must Have |
| `FR-017` | Context Carryover & Reset | Approved stage outputs feed downstream prompts; user can click **Reset Session** to start fresh. | Must Have |

### 4.4 Export, Copy & Session Resume (`BR-004`)
| ID | Requirement | Description | Priority |
| :--- | :--- | :--- | :--- |
| `FR-018` | Structured Markdown Artifacts | Generated artifacts include unique IDs, tables, and Mermaid diagrams (`C4`, flowcharts, sequence, state) where applicable. | Must Have |
| `FR-019` | Copyable Chat Response | Every generated document appears in chat with rendered Markdown AND a copyable raw Markdown view. | Must Have |
| `FR-020` | Individual `.md` Downloads | UI provides individual download buttons (`SRS.md`, `HLD.md`, `TDD.md`, `LLD.md`, `Workflows.md`) once generated. | Must Have |
| `FR-021` | Stage Progress Tracker | Sidebar/header displays current stage and per-document approval status. | Should Have |
| `FR-025` | Chat History Download & Re-Attach | UI provides a **Download Chat History** button (`.json` session bundle + optional `.md` transcript, strictly without API keys) and an **Attach Previous Chat History** uploader in a new session to restore conversation & SDLC progress. | Must Have |

---

## 5. Non-Functional Requirements

| ID | Category | Requirement | Target |
| :--- | :--- | :--- | :--- |
| `NFR-001` | Security (BYOK) | Keys stored only in `st.session_state`; never set in `os.environ`, logs, exports, or error traces. | 0 secret leaks |
| `NFR-002` | Session Isolation | FAISS index, documents, chat, and usage stats strictly isolated per Streamlit session. | 100% isolation |
| `NFR-003` | Startup & RAM Efficiency | 384-dim `HuggingFaceEmbedding` loaded once via `@st.cache_resource` (no eager import-time load or per-session reload). | 1x model instance per process |
| `NFR-004` | Interactive Feedback | Upload extraction, embedding, and LLM calls display progress indicators (`st.spinner`). | Non-blocking UI feedback |
| `NFR-005` | Fault Tolerance | Bad/corrupt/scanned files warn per-file without crashing valid files or losing session progress. | 0 unhandled upload crashes |
| `NFR-006` | Context-Window Budgeting | Prompt assembler enforces token budgeting across upstream docs, RAG chunks, and chat history. | Graceful truncation / summary carryover |
| `NFR-007` | Modularity | UI, FSM Orchestrator, Parser, RAG, and LLM Gateway decoupled cleanly from `pipeline.py` / `data_ingestion.py`. | Clean module boundaries |
| `NFR-008` | Usability | End-to-end flow usable with zero CLI/setup steps. | Intuitive Streamlit layout |

---

## 6. User Stories & Use Cases

### 6.1 User Stories
| ID | Story | Linked FRs |
| :--- | :--- | :--- |
| `US-001` | As a user, I want to select OpenAI, Groq, or HuggingFace, pick a model, enter my BYOK key, and monitor my API usage limits so I stay within my quota. | `FR-001`–`FR-005`, `FR-026` |
| `US-002` | As a user, I want to upload digital PDF/DOCX/MD/code docs per session and see a clear rejection notice if I accidentally upload an image or scanned PDF. | `FR-006`–`FR-010`, `FR-027` |
| `US-003` | As a user, I want to start planning from only an idea prompt when I have zero documents to upload. | `FR-011`, `FR-012` |
| `US-004` | As a user, I want the bot to enforce step-by-step approval across Discovery → SRS → HLD → TDD → LLD → Workflows so designs stay aligned. | `FR-013`–`FR-017` |
| `US-005` | As a user, I want to tune `temperature` in the UI while relying on `similarity_top_k`, `similarity_cutoff`, `top_p`, and `max_tokens` in the pipeline. | `FR-022`–`FR-024` |
| `US-006` | As a user, I want to copy Markdown from chat, download individual `.md` files, and export/re-attach chat history if my browser reloads. | `FR-018`–`FR-021`, `FR-025` |

### 6.2 Core Use Cases
- **`UC-001` (Zero-Document Guided Planning):** User sets provider/model/key/temperature → enters idea with 0 uploads → RAG bypassed (`FR-011`) → completes Discovery → iteratively generates & approves `SRS.md`, `HLD.md`, `TDD.md`, `LLD.md`, `Workflows.md` → copies & downloads `.md` files.
- **`UC-002` (Multi-Format Upload & Rejection Guard):** User uploads `spec.pdf`, `notes.docx`, `photo.png`, and `scan.pdf` → UI rejects `photo.png` immediately and rejects `scan.pdf` after `0`-text extraction (`FR-027`), indexing `spec.pdf` and `notes.docx` into session FAISS (`FR-008`).
- **`UC-003` (Session Reload Recovery):** Before closing tab, user downloads `session_history.json` (`FR-025`) → opens new tab → attaches `session_history.json` → restores chat messages, approved docs, and active SDLC stage without re-running prior stages.

---

## 7. Acceptance Criteria

| AC ID | Linked Req(s) | Verification Criteria |
| :--- | :--- | :--- |
| `AC-001` | `FR-001`–`FR-005` | Switching OpenAI/Groq/HuggingFace and models works with valid BYOK keys; invalid key shows non-leaky error. |
| `AC-002` | `FR-003`, `NFR-001` | Server logs, exports, and downloaded history files contain zero occurrences of user API keys. |
| `AC-003` | `FR-022`–`FR-024` | Changing `temperature` affects output; pipeline applies `similarity_top_k`, `similarity_cutoff`, `top_p`, `max_tokens` safely across all providers. |
| `AC-004` | `FR-011`, `FR-012` | Submitting an idea with 0 uploaded files succeeds cleanly without FAISS errors. |
| `AC-005` | `FR-006`–`FR-008` | Digital `.pdf`, `.docx`, `.md`, `.txt`, `.py` upload and increase session `total_vectors > 0`. |
| `AC-006` | `FR-008`, `BRL-006` | Two concurrent browser tabs with different uploads retrieve strictly isolated chunks. |
| `AC-007` | `FR-007`, `NFR-005` | Corrupt files warn per-file while valid files in the same batch still index. |
| `AC-008` | `FR-010`, `FR-011` | Grounded mode injects top-`k` chunks; zero-doc mode omits retrieval context cleanly. |
| `AC-009` | `FR-013`, `FR-015` | Stage transitions block until **Approve & Continue** is clicked. |
| `AC-010` | `FR-016`, `FR-017` | Revision feedback updates only the active stage artifact and preserves earlier approved artifacts. |
| `AC-011` | `FR-018`–`FR-020` | Each completed stage renders copyable Markdown in chat and enables an individual `.md` download button. |
| `AC-012` | `FR-026` | After an LLM call, UI updates session token/request counters and remaining API rate-limit values (or `N/A` if header absent). |
| `AC-013` | `FR-027` | Uploading `.png`/`.jpg` or an image-only PDF shows explicit frontend rejection notice and adds `0` vectors. |
| `AC-014` | `FR-025` | Downloaded `session_history.json` contains chat + approved stages without API keys. |
| `AC-015` | `FR-025` | Uploading `session_history.json` in a new session restores messages, approved docs, and exact SDLC stage. |