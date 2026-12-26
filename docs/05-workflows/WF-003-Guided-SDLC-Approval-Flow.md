# Workflow WF-003: Guided Step-by-Step SDLC Planning & Approval Gates

- **Workflow ID:** `WF-003`
- **Associated Requirements:** `BR-001`, `BRL-001`–`BRL-003`, `FR-012`–`FR-018`, `FR-021`, `NFR-006`
- **Purpose & Business Objective:** Enforce a disciplined, step-by-step approval workflow transforming a raw idea into 5 approved SDLC documents (`SRS` → `HLD` → `TDD` → `LLD` → `Workflows`).
- **Actors & Participating Components:** End User (`ROLE-001`), `CMP-UI`, `CMP-ORC` (`SDLCOrchestrator`), `CMP-CTX`, `CMP-RAG`, `CMP-LLM`, `CMP-SES`.
- **Preconditions & Trigger:** Valid BYOK key entered; user submits a project idea in `IDEA_INTAKE` state.

## Step-by-Step Execution Flow
1. **Idea Intake (`IDEA_INTAKE` → `DISCOVERY`):** User enters idea → orchestrator stores `project_idea` and asks clarifying discovery questions.
2. **Discovery → `SRS_DRAFT`:** User replies with answers (or `"proceed"`). `CMP-CTX` builds SRS prompt (+ optional RAG chunks) → `CMP-LLM` generates `SRS.md` → `awaiting_approval = True`.
3. **Approval Gate Loop (repeated for `SRS`, `HLD`, `TDD`, `LLD`, `WORKFLOWS`):**
   - **Frontend (`CMP-UI`):** Displays draft Markdown, copyable code view, `Download <Stage>.md` button, and **Approve & Continue** button.
   - **Branch A — Revision Requested (`BRL-002`):** User types feedback in chat → `CMP-ORC` stays on active stage, passes current draft + feedback to `CMP-LLM`, updates `draft_docs[stage]`.
   - **Branch B — Approved (`BRL-001`, `BRL-003`):** User clicks **Approve & Continue** → promotes `draft_docs[stage]` to `approved_docs[stage]`, advances `SDLCStage`, and generates the next stage's draft automatically (or marks `COMPLETED` after `Workflows`).
4. **Storage / State Operations:** All drafts, approved docs, and current stage stored in `st.session_state`.
5. **Validations & Exceptions:** Attempting stage transition when `awaiting_approval == False` raises `InvalidStateTransitionError`; LLM failure preserves current stage and previously approved docs intact.
6. **Expected Outputs & Postconditions:** All 5 SDLC documents approved and available in session state; follow-up Q&A enabled in `COMPLETED`.

```mermaid
sequenceDiagram
    participant U as User
    participant UI as CMP-UI
    participant ORC as CMP-ORC
    participant CTX as CMP-CTX
    participant LLM as CMP-LLM
    U->>UI: Submit project idea
    UI->>ORC: handle_user_input(idea)
    ORC->>LLM: Discovery questions prompt
    LLM-->>U: Clarifying questions (Stage: DISCOVERY)
    U->>UI: Answer questions
    UI->>ORC: handle_user_input(answers)
    ORC->>CTX: build_messages(SRS_DRAFT, rag_chunks)
    CTX->>LLM: Generate SRS.md
    LLM-->>UI: SRS Draft (awaiting_approval=True)
    loop Gate Review (SRS -> HLD -> TDD -> LLD -> Workflows)
        alt User sends revision text
            U->>UI: Revision feedback
            UI->>ORC: Regenerate active draft
            ORC-->>U: Updated draft (same stage)
        else User clicks Approve & Continue
            U->>UI: Click Approve
            UI->>ORC: approve_and_advance()
            ORC->>LLM: Generate next stage draft (using approved docs)
            LLM-->>U: Next stage draft
        end
    end
```