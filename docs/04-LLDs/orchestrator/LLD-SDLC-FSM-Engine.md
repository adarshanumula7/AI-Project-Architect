# Low-Level Design (LLD): SDLC FSM Engine (`orchestrator.py`)

- **Document ID:** `DOC-LLD-FSM`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDD:** `DOC-TDD-ORC` | **Linked Reqs:** `FR-012`–`FR-018`, `BRL-001`–`BRL-003`

## 1. Module Purpose
Implements the strict Finite State Machine enforcing Discovery → `SRS` → `HLD` → `TDD` → `LLD` → `Workflows` progression, approval gates, and revision loops.

## 2. Data Structures & Stage Mapping

```python
class SDLCStage(str, Enum):
    IDEA_INTAKE = "IDEA_INTAKE"
    DISCOVERY = "DISCOVERY"
    SRS_DRAFT = "SRS_DRAFT"
    HLD_DRAFT = "HLD_DRAFT"
    TDD_DRAFT = "TDD_DRAFT"
    LLD_DRAFT = "LLD_DRAFT"
    WORKFLOWS_DRAFT = "WORKFLOWS_DRAFT"
    COMPLETED = "COMPLETED"

STAGE_TO_FILENAME: dict[SDLCStage, str] = {
    SDLCStage.SRS_DRAFT: "SRS.md",
    SDLCStage.HLD_DRAFT: "HLD.md",
    SDLCStage.TDD_DRAFT: "TDD.md",
    SDLCStage.LLD_DRAFT: "LLD.md",
    SDLCStage.WORKFLOWS_DRAFT: "Workflows.md",
}
```

## 3. Class & Method Signatures
- `SDLCOrchestrator.__init__(context_assembler: PromptContextAssembler, llm_gateway: LLMGateway)`
- `handle_user_input(user_text: str, state: AppSessionState, req_cfg: LLMRequestConfig, api_key: str) -> OrchestratorOutput`:
  - `IDEA_INTAKE`: saves `project_idea`, moves to `DISCOVERY`, asks 5–8 clarifying questions.
  - `DISCOVERY`: evaluates clarifications (or user's `"proceed"` confirmation), moves to `SRS_DRAFT`, generates `SRS.md`, sets `awaiting_approval = True`.
  - Any `*_DRAFT` while `awaiting_approval=True`: treats `user_text` as **revision feedback**, regenerates active artifact incorporating feedback (`BRL-002`).
  - `COMPLETED`: answers follow-up questions grounded in approved docs without altering approved artifacts.
- `approve_and_advance(state: AppSessionState, req_cfg: LLMRequestConfig, api_key: str) -> OrchestratorOutput`:
  - Verifies `state.awaiting_approval` and `current_stage in STAGE_TO_FILENAME` (else raises `InvalidStateTransitionError`).
  - Promotes `draft_docs[stage]` → `approved_docs[stage]`.
  - Advances to next `SDLCStage`; if not `COMPLETED`, immediately generates next stage draft and keeps `awaiting_approval = True`.

## 4. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> IDEA_INTAKE
    IDEA_INTAKE --> DISCOVERY: handle_user_input(idea)
    DISCOVERY --> SRS_DRAFT: handle_user_input(answers)
    SRS_DRAFT --> SRS_DRAFT: revision feedback
    SRS_DRAFT --> HLD_DRAFT: approve_and_advance()
    HLD_DRAFT --> HLD_DRAFT: revision feedback
    HLD_DRAFT --> TDD_DRAFT: approve_and_advance()
    TDD_DRAFT --> TDD_DRAFT: revision feedback
    TDD_DRAFT --> LLD_DRAFT: approve_and_advance()
    LLD_DRAFT --> LLD_DRAFT: revision feedback
    LLD_DRAFT --> WORKFLOWS_DRAFT: approve_and_advance()
    WORKFLOWS_DRAFT --> WORKFLOWS_DRAFT: revision feedback
    WORKFLOWS_DRAFT --> COMPLETED: approve_and_advance()
```

## 5. Edge Cases
- If LLM call fails during `approve_and_advance()`, promotion is atomic—either roll back stage promotion before throwing, or promote only after `LLMGateway.generate()` succeeds. (Mandatory rule: **call LLM first or rollback cleanly on exception**).