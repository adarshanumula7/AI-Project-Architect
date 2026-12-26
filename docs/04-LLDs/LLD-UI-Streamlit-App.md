# Low-Level Design (LLD): Streamlit Application (`app.py`)

- **Document ID:** `DOC-LLD-UI`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDD:** `DOC-TDD-UI` | **Linked Reqs:** `FR-001`–`FR-003`, `FR-006`, `FR-015`, `FR-019`–`FR-022`, `FR-025`–`FR-027`

## 1. Module Purpose
Entrypoint (`app.py`) coordinating Streamlit page layout, sidebar configuration, usage meter, file/history uploaders, chat rendering, copyable Markdown, approval buttons, and `.md` downloads.

## 2. Internal Functions & Interfaces
- `load_embedding_model() -> HuggingFaceEmbedding` — decorated with `@st.cache_resource(show_spinner="Loading embedding model...")`, loads `BAAI/bge-small-en-v1.5` (`384`-dim) once per worker.
- `render_sidebar(state: AppSessionState) -> SidebarConfig` — renders provider/model selectboxes, masked BYOK `st.text_input`, `temperature` slider (`0.0`–`1.0`, default `0.3`), SDLC stage progress badges, API usage/rate-limit metrics, and `Reset Session` button.
- `render_document_uploader(state: AppSessionState) -> None` — renders `st.file_uploader(accept_multiple_files=True)`, deduplicates by `(name, size, sha256)`, calls `DocumentParserValidator` + `DataIngestionModule.ingest()`, renders per-file errors (`st.error` for images/scanned PDFs).
- `render_history_controls(state: AppSessionState) -> None` — renders `Download Chat History (.json)` + `Download Transcript (.md)` and `Attach Previous Chat History (.json/.md)` uploader.
- `render_chat_and_gates(state: AppSessionState, cfg: SidebarConfig) -> None` — renders chat bubbles; for assistant messages containing an SDLC artifact, adds an `st.expander("Copy Raw Markdown")` containing `st.code(md, language="markdown")` and `st.download_button(...)`. When `state.awaiting_approval` is `True`, displays **Approve & Continue** button alongside chat input for revision feedback.

## 3. Data Structures
- `SidebarConfig(provider: str, model: str, api_key: str, temperature: float)`

## 4. Validations & Edge Cases
- Empty `api_key` disables/blocks prompt execution with an explicit warning.
- Re-uploading the exact same file in the same session skips re-indexing and informs the user.
- Reset button clears `st.session_state` cleanly while keeping the `@st.cache_resource` embedding model intact.

## 5. Sequence Diagram (UI Rerun Cycle)

```mermaid
sequenceDiagram
    participant U as User
    participant UI as app.py
    participant SES as SessionManager
    participant PAR as DocumentParser
    participant ORC as SDLCOrchestrator
    U->>UI: Interact (Upload / Prompt / Approve)
    UI->>SES: ensure_initialized(embed_model)
    alt File Uploaded
        UI->>PAR: parse_batch(files)
        PAR-->>UI: valid_docs + rejected_warnings
    end
    alt Prompt or Approve
        UI->>ORC: handle_action(...)
        ORC-->>UI: updated stage + artifact + usage
    end
    UI-->>U: Render chat, copyable MD, .md downloads, quota meter
```