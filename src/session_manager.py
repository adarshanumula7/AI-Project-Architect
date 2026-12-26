from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, MutableMapping

from llama_index.core.base.embeddings.base import BaseEmbedding

from src.data_ingestion import DataIngestionModule
from src.llm_gateway import PipelineConfig, UsageQuotaTracker
from src.orchestrator import SDLCStage


class InvalidHistoryBundleError(Exception):
    """Raised when an uploaded session history JSON file is invalid or corrupted."""


@dataclass
class ChatMessage:
    role: str
    content: str
    stage: str
    artifact_name: str | None = None
    artifact_filename: str | None = None
    artifact_markdown: str | None = None
    timestamp: str = ""


@dataclass
class SessionHistoryBundle:
    schema_version: str
    exported_at: str
    current_stage: str
    awaiting_approval: bool
    project_idea: str
    messages: list[dict[str, Any]]
    draft_docs: dict[str, str]
    approved_docs: dict[str, str]


@dataclass
class RestoreResult:
    restored_stage: str
    message_count: int
    approved_doc_names: list[str]


class SessionHistoryManager:
    """Manages isolated session state and portable JSON/MD chat history export & resume (zero keys)."""

    SCHEMA_VERSION = "1.0"

    @staticmethod
    def init_session(
        session_state: MutableMapping[str, Any],
        embed_model: BaseEmbedding,
        pipeline_cfg: PipelineConfig | None = None,
    ) -> None:
        if "initialized" in session_state and session_state["initialized"]:
            return

        cfg = pipeline_cfg or PipelineConfig()
        session_state["initialized"] = True
        session_state["current_stage"] = SDLCStage.IDEA_INTAKE.value
        session_state["awaiting_approval"] = False
        session_state["project_idea"] = ""
        session_state["messages"] = []
        session_state["draft_docs"] = {}
        session_state["approved_docs"] = {}
        session_state["api_keys"] = {"openai": "", "groq": "", "huggingface": ""}
        session_state["ingested_file_hashes"] = set()
        session_state["ingested_filenames"] = []
        session_state["restored_history_hashes"] = set()
        session_state["usage_tracker"] = UsageQuotaTracker()
        session_state["rag_module"] = DataIngestionModule(
            embed_model=embed_model,
            embedding_dim=384,
            metric="cosine",
        )
        session_state["pipeline_config"] = cfg

    @staticmethod
    def reset_session(
        session_state: MutableMapping[str, Any],
        embed_model: BaseEmbedding,
        keep_api_keys: bool = True,
    ) -> None:
        saved_keys = dict(session_state.get("api_keys", {})) if keep_api_keys else {}
        cfg = session_state.get("pipeline_config") or PipelineConfig()
        session_state.pop("initialized", None)
        SessionHistoryManager.init_session(session_state, embed_model=embed_model, pipeline_cfg=cfg)
        if keep_api_keys and saved_keys:
            session_state["api_keys"].update(saved_keys)

    @staticmethod
    def append_message(
        session_state: MutableMapping[str, Any],
        role: str,
        content: str,
        stage: str,
        artifact_name: str | None = None,
        artifact_filename: str | None = None,
        artifact_markdown: str | None = None,
    ) -> None:
        msg = ChatMessage(
            role=role,
            content=content,
            stage=stage,
            artifact_name=artifact_name,
            artifact_filename=artifact_filename,
            artifact_markdown=artifact_markdown,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        session_state["messages"].append(asdict(msg))

    @classmethod
    def export_json(cls, session_state: MutableMapping[str, Any]) -> str:
        """Serializes conversation & SDLC progress strictly EXCLUDING API keys (BRL-005)."""
        bundle = SessionHistoryBundle(
            schema_version=cls.SCHEMA_VERSION,
            exported_at=datetime.now(timezone.utc).isoformat(),
            current_stage=str(session_state.get("current_stage", SDLCStage.IDEA_INTAKE.value)),
            awaiting_approval=bool(session_state.get("awaiting_approval", False)),
            project_idea=str(session_state.get("project_idea", "")),
            messages=list(session_state.get("messages", [])),
            draft_docs=dict(session_state.get("draft_docs", {})),
            approved_docs=dict(session_state.get("approved_docs", {})),
        )
        return json.dumps(asdict(bundle), indent=2, ensure_ascii=False)

    @staticmethod
    def export_markdown_transcript(session_state: MutableMapping[str, Any]) -> str:
        lines = [
            "# Chat History Transcript — AI Software Engineering Assistant (v2)",
            f"- **Exported At:** {datetime.now(timezone.utc).isoformat()}",
            f"- **Current Stage:** `{session_state.get('current_stage', 'IDEA_INTAKE')}`",
            "",
            "---",
            "",
        ]
        for msg in session_state.get("messages", []):
            role = str(msg.get("role", "user")).upper()
            stage = msg.get("stage", "")
            lines.append(f"## {role} ({stage})")
            lines.append(str(msg.get("content", "")))
            lines.append("")
        return "\n".join(lines)

    @classmethod
    def restore_from_json(
        cls,
        raw_bytes: bytes,
        session_state: MutableMapping[str, Any],
    ) -> RestoreResult:
        try:
            payload = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            raise InvalidHistoryBundleError("Invalid JSON file in chat history upload.") from exc

        required = {"schema_version", "current_stage", "messages", "draft_docs", "approved_docs"}
        if not isinstance(payload, dict) or not required.issubset(payload.keys()):
            raise InvalidHistoryBundleError("Uploaded JSON is not a valid session history bundle.")

        try:
            stage = SDLCStage(payload["current_stage"])
        except ValueError as exc:
            raise InvalidHistoryBundleError(
                f"Unknown SDLC stage '{payload.get('current_stage')}' in history bundle."
            ) from exc

        if not isinstance(payload["messages"], list):
            raise InvalidHistoryBundleError("History bundle 'messages' must be a list.")

        session_state["current_stage"] = stage.value
        session_state["awaiting_approval"] = bool(payload.get("awaiting_approval", False))
        session_state["project_idea"] = str(payload.get("project_idea", ""))
        session_state["messages"] = list(payload["messages"])
        session_state["draft_docs"] = {str(k): str(v) for k, v in dict(payload["draft_docs"]).items()}
        session_state["approved_docs"] = {str(k): str(v) for k, v in dict(payload["approved_docs"]).items()}

        return RestoreResult(
            restored_stage=stage.value,
            message_count=len(session_state["messages"]),
            approved_doc_names=list(session_state["approved_docs"].keys()),
        )