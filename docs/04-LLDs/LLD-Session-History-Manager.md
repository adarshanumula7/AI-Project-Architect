# Low-Level Design (LLD): Session & History Manager (`session_manager.py`)

- **Document ID:** `DOC-LLD-SES`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDDs:** `DOC-TDD-UI`, `DOC-TDD-ORC` | **Linked Reqs:** `FR-017`, `FR-025`, `BRL-005`, `BRL-006`

## 1. Module Purpose
Defines the canonical per-session state schema in `st.session_state`, guarantees BYOK key isolation/exclusion, and handles portable JSON/Markdown chat history export and session restoration.

## 2. Data Models (`dataclasses`)

```python
@dataclass
class ChatMessage:
    role: Literal["user", "assistant", "system"]
    content: str
    stage: str
    artifact_name: str | None = None
    artifact_markdown: str | None = None
    timestamp: str = ""

@dataclass
class SessionHistoryBundle:
    schema_version: str  # "1.0"
    exported_at: str
    current_stage: str
    awaiting_approval: bool
    project_idea: str
    messages: list[dict[str, Any]]
    draft_docs: dict[str, str]
    approved_docs: dict[str, str]
```

## 3. Class & Method Signatures
- `SessionHistoryManager.init_session(session_state: MutableMapping, embed_model: BaseEmbedding, pipeline_cfg: PipelineConfig) -> None`
- `SessionHistoryManager.export_json(session_state: Mapping) -> str` — serializes `SessionHistoryBundle` JSON; **never** reads `session_state["api_keys"]`.
- `SessionHistoryManager.export_markdown_transcript(session_state: Mapping) -> str` — formats chat turns cleanly into human-readable Markdown.
- `SessionHistoryManager.restore_from_json(raw_bytes: bytes, session_state: MutableMapping) -> RestoreResult` — validates `schema_version`, `current_stage` in `SDLCStage`, restores `messages`, `project_idea`, `draft_docs`, `approved_docs`, and syncs `orchestrator` state.

## 4. Validations & Exception Handling
- Raises `InvalidHistoryBundleError` if JSON is malformed, missing required keys, or `current_stage` is invalid.
- If user attaches a `.md`/`.txt` transcript instead of `.json`, routes text into `DataIngestionModule.ingest()` as reference context rather than crashing JSON restore.

## 5. Security Considerations
- Explicit field allowlist during `export_json()` ensures `api_keys` and raw file binaries can never be serialized into downloadable history files (`NFR-001`).