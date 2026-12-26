# ADR-003: Gated SDLC State Machine & Portable Chat History Export/Import

- **Document ID:** `DOC-ADR-003`
- **Version:** 0.2.0
- **Status:** Approved
- **Date:** 2026-12-26
- **Linked Requirements:** `FR-012`–`FR-021`, `FR-025`, `BRL-001`–`BRL-003`

## Context
State lives in `st.session_state` and is lost on reload. Users need strict step-by-step approval across the 5 SDLC deliverables and a way to download chat history and re-attach it in a subsequent session.

## Decision 1: Finite State Machine (FSM)

```mermaid
stateDiagram-v2
    [*] --> IDEA_INTAKE
    IDEA_INTAKE --> DISCOVERY: Submit project idea
    DISCOVERY --> SRS_DRAFT: Clarifications complete
    SRS_DRAFT --> SRS_DRAFT: Request Revisions
    SRS_DRAFT --> HLD_DRAFT: Approve SRS
    HLD_DRAFT --> HLD_DRAFT: Request Revisions
    HLD_DRAFT --> TDD_DRAFT: Approve HLD
    TDD_DRAFT --> TDD_DRAFT: Request Revisions
    TDD_DRAFT --> LLD_DRAFT: Approve TDD
    LLD_DRAFT --> LLD_DRAFT: Request Revisions
    LLD_DRAFT --> WORKFLOWS_DRAFT: Approve LLD
    WORKFLOWS_DRAFT --> WORKFLOWS_DRAFT: Request Revisions
    WORKFLOWS_DRAFT --> COMPLETED: Approve Workflows
```

## Decision 2: Portable JSON Session Bundle (`FR-025`)
- Export `session_history_<timestamp>.json` containing `schema_version`, `current_stage`, `project_idea`, `messages`, and `approved_docs` (`SRS`, `HLD`, `TDD`, `LLD`, `WORKFLOWS`)—strictly excluding `api_keys`.
- Also offer an optional human-readable `chat_history.md` export.
- Re-attaching a `.json` bundle in a new session restores full chat + exact SDLC gate; attaching a plain `.md`/`.txt` transcript indexes it into session FAISS as reference context.