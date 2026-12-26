from __future__ import annotations

from typing import Any

import pytest

from src.context_assembler import PromptContextAssembler
from src.llm_gateway import LLMRequestConfig, PipelineConfig, UsageQuotaTracker
from src.orchestrator import InvalidStateTransitionError, SDLCOrchestrator, SDLCStage


class _StubGateway:
    def __init__(self) -> None:
        self.calls = 0

    def generate(self, messages: list[dict[str, str]], cfg: LLMRequestConfig, api_key: str, usage_tracker: Any = None) -> str:
        self.calls += 1
        return f"Generated output #{self.calls} for {cfg.model}"


def _blank_state() -> dict[str, Any]:
    return {
        "current_stage": SDLCStage.IDEA_INTAKE.value,
        "awaiting_approval": False,
        "project_idea": "",
        "messages": [],
        "draft_docs": {},
        "approved_docs": {},
    }


def test_strict_gated_progression_and_revision_loop() -> None:
    orch = SDLCOrchestrator(PromptContextAssembler(), _StubGateway(), PipelineConfig())  # type: ignore[arg-type]
    state = _blank_state()
    cfg = LLMRequestConfig(provider="groq", model="llama-3.3-70b-versatile")
    tracker = UsageQuotaTracker()

    # Cannot approve before SRS draft exists
    with pytest.raises(InvalidStateTransitionError):
        orch.approve_and_advance(state, cfg, "key", None, tracker)

    # Idea -> Discovery
    out1 = orch.handle_user_input("Build a task tracker", state, cfg, "key", None, tracker)
    assert out1.stage == SDLCStage.DISCOVERY
    assert not out1.awaiting_approval

    # Discovery -> SRS_DRAFT
    out2 = orch.handle_user_input("Target solo devs, web app", state, cfg, "key", None, tracker)
    assert out2.stage == SDLCStage.SRS_DRAFT
    assert out2.awaiting_approval
    assert out2.artifact_filename == "SRS.md"

    # Revision feedback stays on SRS_DRAFT
    out_rev = orch.handle_user_input("Add export requirement", state, cfg, "key", None, tracker)
    assert out_rev.stage == SDLCStage.SRS_DRAFT
    assert "SRS" not in state["approved_docs"]

    # Approve SRS -> generates HLD_DRAFT
    out_hld = orch.approve_and_advance(state, cfg, "key", None, tracker)
    assert "SRS" in state["approved_docs"]
    assert out_hld.stage == SDLCStage.HLD_DRAFT
    assert out_hld.artifact_filename == "HLD.md"