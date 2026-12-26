# Technical Design Document (TDD): SDLC Orchestrator & Context Assembler

- **Document ID:** `DOC-TDD-ORC`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked HLD Components:** `CMP-ORC`, `CMP-CTX`
- **Linked Requirements:** `FR-012`–`FR-018`, `BRL-001`–`BRL-003`, `NFR-006`, `NFR-007`

## 1. Purpose & Responsibilities
Enforces the gated 5-stage SDLC Finite State Machine (`IDEA_INTAKE` → `DISCOVERY` → `SRS_DRAFT` → `HLD_DRAFT` → `TDD_DRAFT` → `LLD_DRAFT` → `WORKFLOWS_DRAFT` → `COMPLETED`) and assembles token-budgeted prompts combining stage templates, approved upstream documents, RAG chunks, and conversation turns.

## 2. Internal Architecture & Layers

```mermaid
flowchart TD
    UI[CMP-UI] --> FSM[SDLCFSMEngine]
    FSM --> Templates[Stage Prompt Templates]
    FSM --> Ctx[PromptContextAssembler]
    Ctx --> RAG[CMP-RAG: similarity_search]
    Ctx --> Approved[Approved Upstream Docs]
    FSM --> LLM[CMP-LLM: LLMGateway]
    LLM --> FSM
```

1. **FSM Controller (`SDLCFSMEngine`):** Validates state transitions, handles Discovery Q&A vs Draft Generation vs Revision Loops.
2. **Prompt Registry:** Dedicated system/instruction templates enforcing unique IDs and Mermaid diagrams (`C4`, sequence, state, flowcharts) per stage.
3. **Context Assembler (`PromptContextAssembler`):** Allocates token budget safely across system prompt, upstream approved artifacts, optional FAISS chunks, and recent chat turns.

## 3. Technologies & Libraries
- Pure Python (`enum.Enum`, `dataclasses`, `typing`)
- Integrates with `CMP-RAG` (`DataIngestionModule`) and `CMP-LLM` (`LLMGateway`).

## 4. Internal Subcomponents
- **`SDLCStage` Enum:** `IDEA_INTAKE`, `DISCOVERY`, `SRS_DRAFT`, `HLD_DRAFT`, `TDD_DRAFT`, `LLD_DRAFT`, `WORKFLOWS_DRAFT`, `COMPLETED`.
- **Transition Guard:** Blocks `approve_stage()` unless `current_draft` exists for an active draft stage.
- **Stage Summarizer / Trimmer:** Compresses or truncates verbose older chat turns while preserving structured approved artifacts (`SRS`, `HLD`, `TDD`, `LLD`) within model context limits (`NFR-006`).

## 5. Component Interactions & Data Processing
- **Idea Intake → Discovery:** Stores `project_idea`, asks 5–8 targeted clarifying questions (or accepts `"proceed with assumptions"`).
- **Discovery → SRS Draft:** Generates `SRS.md`, stores it in `draft_docs["SRS"]`, sets `awaiting_approval = True`.
- **Approval Gate (`BRL-001`):** Clicking **Approve & Continue** promotes `draft_docs[stage]` → `approved_docs[stage]` and immediately triggers generation of the next stage draft (or transitions to `COMPLETED` after `Workflows`).
- **Revision Gate (`BRL-002`):** Sending feedback while `awaiting_approval == True` calls LLM with current draft + user feedback to produce an updated draft without advancing stage.

## 6. Interface Boundaries
- `submit_user_message(text, provider_cfg, api_key) -> OrchestratorResult`
- `approve_and_advance(provider_cfg, api_key) -> OrchestratorResult`
- `reset_workflow() -> None`

## 7. Security & Error Handling
- If `CMP-LLM` fails (`401`, `429`, `ContextLengthExceeded`), `SDLCFSMEngine` rolls back neither `current_stage` nor `approved_docs`—preserving session integrity.
- Raises `InvalidStateTransitionError` on illegal stage jumps.

## 8. Performance & Scalability
- Keeps context prompts bounded (`<= 70%` of model context window) leaving headroom for `max_tokens=4096` completions.