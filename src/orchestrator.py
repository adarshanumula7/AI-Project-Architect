from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any

from src.data_ingestion import DataIngestionModule
from src.context_assembler import PromptContextAssembler
from src.llm_gateway import LLMGateway, LLMRequestConfig, PipelineConfig, UsageQuotaTracker


class SDLCStage(str, Enum):
    IDEA_INTAKE = "IDEA_INTAKE"
    DISCOVERY = "DISCOVERY"
    SRS_DRAFT = "SRS_DRAFT"
    HLD_DRAFT = "HLD_DRAFT"
    TDD_DRAFT = "TDD_DRAFT"
    LLD_DRAFT = "LLD_DRAFT"
    WORKFLOWS_DRAFT = "WORKFLOWS_DRAFT"
    COMPLETED = "COMPLETED"


STAGE_TO_ARTIFACT: dict[SDLCStage, tuple[str, str]] = {
    SDLCStage.SRS_DRAFT: ("SRS", "SRS.md"),
    SDLCStage.HLD_DRAFT: ("HLD", "HLD.md"),
    SDLCStage.TDD_DRAFT: ("TDD", "TDD.md"),
    SDLCStage.LLD_DRAFT: ("LLD", "LLD.md"),
    SDLCStage.WORKFLOWS_DRAFT: ("Workflows", "Workflows.md"),
}

NEXT_STAGE: dict[SDLCStage, SDLCStage] = {
    SDLCStage.SRS_DRAFT: SDLCStage.HLD_DRAFT,
    SDLCStage.HLD_DRAFT: SDLCStage.TDD_DRAFT,
    SDLCStage.TDD_DRAFT: SDLCStage.LLD_DRAFT,
    SDLCStage.LLD_DRAFT: SDLCStage.WORKFLOWS_DRAFT,
    SDLCStage.WORKFLOWS_DRAFT: SDLCStage.COMPLETED,
}


class InvalidStateTransitionError(Exception):
    """Raised when attempting to bypass an SDLC approval gate."""


@dataclass
class OrchestratorOutput:
    reply_text: str
    stage: SDLCStage
    awaiting_approval: bool
    artifact_name: str | None = None
    artifact_filename: str | None = None
    artifact_markdown: str | None = None


class SDLCOrchestrator:
    """Finite State Machine enforcing gated SDLC execution (BRL-001 to BRL-003)."""

    def __init__(
        self,
        context_assembler: PromptContextAssembler,
        llm_gateway: LLMGateway,
        pipeline_config: PipelineConfig | None = None,
    ) -> None:
        self.context_assembler = context_assembler
        self.llm_gateway = llm_gateway
        self.pipeline_config = pipeline_config or PipelineConfig()

    def _generate_for_stage(
        self,
        target_stage: SDLCStage,
        project_idea: str,
        approved_docs: dict[str, str],
        current_draft: str | None,
        user_prompt: str,
        chat_history: list[dict[str, Any]],
        rag_module: DataIngestionModule | None,
        req_cfg: LLMRequestConfig,
        api_key: str,
        usage_tracker: UsageQuotaTracker | None,
    ) -> str:
        messages = self.context_assembler.build_messages(
            stage=target_stage.value,
            project_idea=project_idea,
            approved_docs=approved_docs,
            current_draft=current_draft,
            user_message=user_prompt,
            chat_history=chat_history,
            rag_module=rag_module,
            similarity_top_k=self.pipeline_config.similarity_top_k,
            similarity_cutoff=self.pipeline_config.similarity_cutoff,
        )
        effective_cfg = LLMRequestConfig(
            provider=req_cfg.provider,
            model=req_cfg.model,
            temperature=req_cfg.temperature,
            top_p=self.pipeline_config.top_p,
            max_tokens=self.pipeline_config.max_tokens,
        )
        return self.llm_gateway.generate(
            messages=messages,
            cfg=effective_cfg,
            api_key=api_key,
            usage_tracker=usage_tracker,
        )

    def handle_user_input(
        self,
        user_text: str,
        state: dict[str, Any],
        req_cfg: LLMRequestConfig,
        api_key: str,
        rag_module: DataIngestionModule | None,
        usage_tracker: UsageQuotaTracker | None,
    ) -> OrchestratorOutput:
        clean_text = user_text.strip()
        if not clean_text:
            raise ValueError("User prompt cannot be empty.")

        current_stage = SDLCStage(state["current_stage"])
        approved_docs: dict[str, str] = state["approved_docs"]
        draft_docs: dict[str, str] = state["draft_docs"]
        chat_history: list[dict[str, Any]] = state["messages"]

        if current_stage == SDLCStage.IDEA_INTAKE:
            reply = self._generate_for_stage(
                target_stage=SDLCStage.DISCOVERY,
                project_idea=clean_text,
                approved_docs=approved_docs,
                current_draft=None,
                user_prompt=f"Here is my project idea:\n{clean_text}",
                chat_history=chat_history,
                rag_module=rag_module,
                req_cfg=req_cfg,
                api_key=api_key,
                usage_tracker=usage_tracker,
            )
            state["project_idea"] = clean_text
            state["current_stage"] = SDLCStage.DISCOVERY.value
            state["awaiting_approval"] = False
            return OrchestratorOutput(
                reply_text=reply,
                stage=SDLCStage.DISCOVERY,
                awaiting_approval=False,
            )

        if current_stage == SDLCStage.DISCOVERY:
            srs_md = self._generate_for_stage(
                target_stage=SDLCStage.SRS_DRAFT,
                project_idea=state["project_idea"],
                approved_docs=approved_docs,
                current_draft=None,
                user_prompt=f"Clarifications / confirmation from user:\n{clean_text}\n\nNow generate the complete SRS.md.",
                chat_history=chat_history,
                rag_module=rag_module,
                req_cfg=req_cfg,
                api_key=api_key,
                usage_tracker=usage_tracker,
            )
            artifact_key, filename = STAGE_TO_ARTIFACT[SDLCStage.SRS_DRAFT]
            draft_docs[artifact_key] = srs_md
            state["current_stage"] = SDLCStage.SRS_DRAFT.value
            state["awaiting_approval"] = True
            return OrchestratorOutput(
                reply_text=srs_md,
                stage=SDLCStage.SRS_DRAFT,
                awaiting_approval=True,
                artifact_name=artifact_key,
                artifact_filename=filename,
                artifact_markdown=srs_md,
            )

        if current_stage in STAGE_TO_ARTIFACT:
            artifact_key, filename = STAGE_TO_ARTIFACT[current_stage]
            current_draft = draft_docs.get(artifact_key)
            revised_md = self._generate_for_stage(
                target_stage=current_stage,
                project_idea=state["project_idea"],
                approved_docs=approved_docs,
                current_draft=current_draft,
                user_prompt=f"Please revise {filename} based on this feedback:\n{clean_text}",
                chat_history=chat_history,
                rag_module=rag_module,
                req_cfg=req_cfg,
                api_key=api_key,
                usage_tracker=usage_tracker,
            )
            draft_docs[artifact_key] = revised_md
            state["awaiting_approval"] = True
            return OrchestratorOutput(
                reply_text=revised_md,
                stage=current_stage,
                awaiting_approval=True,
                artifact_name=artifact_key,
                artifact_filename=filename,
                artifact_markdown=revised_md,
            )

        # COMPLETED stage: follow-up Q&A grounded in approved docs + RAG
        reply = self._generate_for_stage(
            target_stage=SDLCStage.COMPLETED,
            project_idea=state["project_idea"],
            approved_docs=approved_docs,
            current_draft=None,
            user_prompt=clean_text,
            chat_history=chat_history,
            rag_module=rag_module,
            req_cfg=req_cfg,
            api_key=api_key,
            usage_tracker=usage_tracker,
        )
        return OrchestratorOutput(
            reply_text=reply,
            stage=SDLCStage.COMPLETED,
            awaiting_approval=False,
        )

    def approve_and_advance(
        self,
        state: dict[str, Any],
        req_cfg: LLMRequestConfig,
        api_key: str,
        rag_module: DataIngestionModule | None,
        usage_tracker: UsageQuotaTracker | None,
    ) -> OrchestratorOutput:
        current_stage = SDLCStage(state["current_stage"])
        if current_stage not in STAGE_TO_ARTIFACT or not state.get("awaiting_approval"):
            raise InvalidStateTransitionError(
                f"Cannot approve stage '{current_stage.value}' when no draft is awaiting approval."
            )

        artifact_key, _ = STAGE_TO_ARTIFACT[current_stage]
        draft_docs: dict[str, str] = state["draft_docs"]
        approved_docs: dict[str, str] = state["approved_docs"]

        if artifact_key not in draft_docs:
            raise InvalidStateTransitionError(f"Draft for '{artifact_key}' is missing.")

        next_stage = NEXT_STAGE[current_stage]

        if next_stage == SDLCStage.COMPLETED:
            approved_docs[artifact_key] = draft_docs[artifact_key]
            state["current_stage"] = SDLCStage.COMPLETED.value
            state["awaiting_approval"] = False
            return OrchestratorOutput(
                reply_text=(
                    "All 5 SDLC stages (**SRS**, **HLD**, **TDD**, **LLD**, and **Workflows**) "
                    "are now approved! You can download every `.md` file or ask follow-up questions."
                ),
                stage=SDLCStage.COMPLETED,
                awaiting_approval=False,
            )

        next_key, next_filename = STAGE_TO_ARTIFACT[next_stage]
        # Build hypothetical approved snapshot first so LLM failure keeps state unchanged (atomic!)
        prospective_approved = dict(approved_docs)
        prospective_approved[artifact_key] = draft_docs[artifact_key]

        next_md = self._generate_for_stage(
            target_stage=next_stage,
            project_idea=state["project_idea"],
            approved_docs=prospective_approved,
            current_draft=None,
            user_prompt=(
                f"The {artifact_key} is approved. Now generate the complete {next_filename} "
                "consistent with all approved upstream documents."
            ),
            chat_history=state["messages"],
            rag_module=rag_module,
            req_cfg=req_cfg,
            api_key=api_key,
            usage_tracker=usage_tracker,
        )

        # Commit transition only after generation succeeds
        approved_docs[artifact_key] = draft_docs[artifact_key]
        draft_docs[next_key] = next_md
        state["current_stage"] = next_stage.value
        state["awaiting_approval"] = True

        return OrchestratorOutput(
            reply_text=next_md,
            stage=next_stage,
            awaiting_approval=True,
            artifact_name=next_key,
            artifact_filename=next_filename,
            artifact_markdown=next_md,
        )