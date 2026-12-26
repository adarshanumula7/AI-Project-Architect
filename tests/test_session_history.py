from __future__ import annotations

import json

import pytest

from src.orchestrator import SDLCStage
from src.session_manager import InvalidHistoryBundleError, SessionHistoryManager


def test_export_excludes_api_keys_and_restores_stage() -> None:
    state: dict = {
        "current_stage": SDLCStage.HLD_DRAFT.value,
        "awaiting_approval": True,
        "project_idea": "Build an AI notes organizer",
        "messages": [{"role": "user", "content": "Idea", "stage": "IDEA_INTAKE"}],
        "draft_docs": {"HLD": "# HLD Draft"},
        "approved_docs": {"SRS": "# SRS Approved"},
        "api_keys": {"openai": "sk-super-secret-123", "groq": "gsk-secret", "huggingface": ""},
    }

    raw_json = SessionHistoryManager.export_json(state)
    assert "sk-super-secret-123" not in raw_json
    assert "gsk-secret" not in raw_json

    parsed = json.loads(raw_json)
    assert parsed["current_stage"] == "HLD_DRAFT"

    new_state: dict = {
        "current_stage": SDLCStage.IDEA_INTAKE.value,
        "awaiting_approval": False,
        "project_idea": "",
        "messages": [],
        "draft_docs": {},
        "approved_docs": {},
    }
    res = SessionHistoryManager.restore_from_json(raw_json.encode("utf-8"), new_state)
    assert res.restored_stage == "HLD_DRAFT"
    assert new_state["approved_docs"]["SRS"] == "# SRS Approved"
    assert new_state["draft_docs"]["HLD"] == "# HLD Draft"


def test_invalid_history_json_raises_clean_error() -> None:
    with pytest.raises(InvalidHistoryBundleError):
        SessionHistoryManager.restore_from_json(b"{not-valid-json", {})