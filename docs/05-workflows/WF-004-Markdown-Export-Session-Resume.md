# Workflow WF-004: Copyable Markdown, `.md` Download & Chat History Export/Resume

- **Workflow ID:** `WF-004`
- **Associated Requirements:** `BR-004`, `BRL-005`, `FR-019`, `FR-020`, `FR-025`, `NFR-001`
- **Purpose & Business Objective:** Ensure users can copy Markdown directly from chat, download individual `.md` files, and export/re-attach chat history to survive in-memory browser reloads.
- **Actors & Participating Components:** End User (`ROLE-001`), `CMP-UI`, `CMP-SES` (`SessionHistoryManager`), `CMP-RAG` (fallback if `.md`/`.txt` transcript attached).
- **Preconditions & Trigger:** At least one chat message or generated document exists (export), OR user opens a fresh session with a prior history file (resume).

## Step-by-Step Execution Flow
1. **Copy in Chat (`FR-019`):** Whenever an assistant turn produces an SDLC artifact, `CMP-UI` renders the formatted Markdown AND an expandable `st.code(artifact_md, language="markdown")` block providing Streamlit's built-in one-click copy icon.
2. **Individual `.md` Download (`FR-020`):** `CMP-UI` renders `st.download_button(label=f"Download {filename}", data=md_str, file_name=filename, mime="text/markdown")` for every generated stage (`SRS.md`, `HLD.md`, `TDD.md`, `LLD.md`, `Workflows.md`).
3. **Chat History Export (`FR-025`):**
   - `CMP-SES.export_json()` serializes `current_stage`, `awaiting_approval`, `project_idea`, `messages`, `draft_docs`, `approved_docs` into `session_history_<timestamp>.json`—**strictly stripping `api_keys`**.
   - Optional `chat_history_<timestamp>.md` download provides a human-readable transcript.
4. **Session Resume in New Browser Session (`FR-025`):**
   - User uploads `session_history.json` into the **Attach Previous Chat History** control.
   - **Branch A (`.json` bundle):** `CMP-SES.restore_from_json()` validates schema and restores messages, approved docs, active draft, and `current_stage` directly into `st.session_state` (user only re-enters BYOK key to continue).
   - **Branch B (`.md`/`.txt` transcript):** `CMP-PAR` + `CMP-RAG` ingests the transcript into the new session's FAISS index as searchable context.
5. **Validations & Exceptions:** Corrupt/tampered `.json` shows `"Invalid chat history bundle"` without crashing the new session.
6. **Expected Outputs & Postconditions:** User seamlessly copies/downloads `.md` artifacts and recovers SDLC progress across tab reloads without server-side databases or key leaks.

```mermaid
flowchart LR
    State[(st.session_state)] --> ChatCopy[st.code Copyable Markdown]
    State --> DocDL[Individual .md st.download_button]
    State -->|Strip api_keys| HistExp[Download session_history.json / .md]
    HistExp -->|Browser Reload / New Session| Attach[Attach History Uploader]
    Attach --> IsJSON{Valid JSON Bundle?}
    IsJSON -- Yes --> Restore[Restore Messages, Approved Docs & Exact SDLC Stage]
    IsJSON -- No, MD/TXT --> IngestRAG[Ingest into New Session FAISS Index]
    IsJSON -- Corrupt JSON --> Warn[UI Error: Invalid History File]
```