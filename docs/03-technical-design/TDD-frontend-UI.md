# Technical Design Document (TDD): Streamlit UI & Export/Session Layer

- **Document ID:** `DOC-TDD-UI`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked HLD Components:** `CMP-UI`, `CMP-SES`
- **Linked Requirements:** `FR-001`–`FR-003`, `FR-006`, `FR-015`, `FR-019`–`FR-022`, `FR-025`–`FR-027`, `NFR-001`, `NFR-004`, `NFR-008`

## 1. Purpose & Responsibilities
Provides the single-page Streamlit web interface for provider/model/BYOK configuration, `temperature` tuning, live usage/rate-limit monitoring, multi-file document uploads (rejecting images/scanned PDFs), gated SDLC chat interaction, copyable Markdown artifacts, individual `.md` downloads, and portable chat-history export/re-attachment.

## 2. Internal Architecture & Layers

```mermaid
flowchart LR
    Sidebar[Sidebar Config & Quota Panel] --> State[(st.session_state)]
    Uploader[Doc & History Uploaders] --> Parser[CMP-PAR]
    Uploader --> SesMgr[CMP-SES]
    Chat[Chat Workspace & Gate Controls] --> Orc[CMP-ORC]
    State --> Exporter[Copyable MD + .md & History Downloaders]
```

1. **Presentation Layer (`app.py` / `ui/`):** Stateless Streamlit render functions triggered on each rerun.
2. **Session State Layer (`CMP-SES`):** Initializes and isolates per-browser `st.session_state` objects, handles JSON/MD history serialization and safe session restoration.
3. **Action Dispatch Layer:** Validates UI preconditions (non-empty BYOK key, valid file batch) before invoking backend engines.

## 3. Technologies & Libraries
- `streamlit` (`st.chat_message`, `st.chat_input`, `st.file_uploader`, `st.download_button`, `st.code`, `st.cache_resource`)
- Standard library `json`, `datetime`, `io`

## 4. Internal Subcomponents
- **Sidebar Configurator:** Provider radio/select (`OpenAI`, `Groq`, `HuggingFace`), dependent Model selectbox + custom model text override, masked BYOK `st.text_input(type="password")`, `temperature` slider (`0.0`–`1.0`, step `0.05`, default `0.3`).
- **API Usage & Limit Meter:** Displays session requests, prompt/completion/total tokens, and latest provider `Remaining Requests` / `Remaining Tokens` + reset window.
- **Document & History Panel:** File uploader for reference docs (`accept_multiple_files=True`) with per-file success/rejection badges; separate uploader to re-attach `session_history.json` (or `.md` transcript) and **Download Chat History** button.
- **SDLC Progress & Download Dock:** Stepper showing `DISCOVERY` → `SRS` → `HLD` → `TDD` → `LLD` → `WORKFLOWS` statuses + individual `st.download_button` per generated `.md` artifact.
- **Gated Chat Workspace:** Renders conversation turns; renders generated docs with an expandable **Copy Raw Markdown** (`st.code(..., language="markdown")`) block and explicit **Approve & Continue** / **Request Revisions** controls when a draft awaits sign-off.

## 5. Component Interactions & Data Processing
- On app rerun: `SessionManager.init_state()` ensures `orchestrator`, `rag_module`, `usage_tracker`, `messages`, `approved_docs`, and `api_keys` exist in `st.session_state`.
- File uploads track processed file hashes (`sha256`) in `st.session_state` so Streamlit reruns do not re-parse or duplicate-index already-ingested files.

## 6. Interface Boundaries
- **Inbound:** Browser events (`st.chat_input`, file bytes, button clicks).
- **Outbound:** Calls `DocumentParserValidator.parse_uploaded_files()`, `SDLCOrchestrator.handle_turn()`, `SDLCOrchestrator.approve_current_stage()`, `SessionHistoryManager.export_bundle()`.

## 7. Security & Error Handling
- BYOK input is masked and kept strictly in `st.session_state["api_keys"]`; stripped during `export_bundle()`.
- Empty key blocks `st.chat_input` dispatch with `st.warning("Enter an API key for the selected provider.")`.
- Image/scanned-PDF rejections surface via `st.error(...)` per offending filename without blocking valid uploads.

## 8. Performance & Scalability
- Caches singleton `HuggingFaceEmbedding` (`384`-dim) via `@st.cache_resource` (`NFR-003`), preventing multi-hundred-MB reloads across reruns or sessions.
- Wraps ingestion and LLM generation in `st.spinner(...)` (`NFR-004`).