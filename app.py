from __future__ import annotations

import hashlib
from typing import Any

import streamlit as st
from llama_index.embeddings.huggingface import HuggingFaceEmbedding

from src.document_parser import DocumentParserValidator
from src.llm_gateway import (
    PROVIDER_MODELS,
    LLMGatewayError,
    LLMRequestConfig,
    PipelineConfig,
    ProviderName,
    UsageSummary,
)
from src.orchestrator import InvalidStateTransitionError, SDLCStage
from src.session_manager import InvalidHistoryBundleError, SessionHistoryManager
from pipeline import Pipeline

st.set_page_config(
    page_title="AI Software Engineering Assistant (v2)",
    page_icon="🛠️",
    layout="wide",
)

EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"  # 384-dim


@st.cache_resource(show_spinner="Loading 384-dim embedding model (cached once per server)...")
def load_embedding_model() -> HuggingFaceEmbedding:
    return HuggingFaceEmbedding(model_name=EMBEDDING_MODEL_NAME)


def _get_pipeline() -> Pipeline:
    return Pipeline(
        embed_model=load_embedding_model(),
        config=st.session_state["pipeline_config"],
        rag_module=st.session_state["rag_module"],
        usage_tracker=st.session_state["usage_tracker"],
    )


def _render_usage_panel(summary: UsageSummary) -> None:
    st.subheader("API Usage & Rate Limits")
    c1, c2 = st.columns(2)
    c1.metric("Requests", summary.total_requests)
    c2.metric("Session Tokens", f"{summary.total_tokens:,}")

    rl = summary.rate_limits
    if any([rl.remaining_requests, rl.remaining_tokens, rl.limit_requests, rl.limit_tokens]):
        st.caption(f"Last updated: {rl.updated_at} ({summary.last_provider})")
        if rl.remaining_requests or rl.limit_requests:
            st.text(f"Req Remaining: {rl.remaining_requests or 'N/A'} / {rl.limit_requests or 'N/A'}")
        if rl.remaining_tokens or rl.limit_tokens:
            st.text(f"Tok Remaining: {rl.remaining_tokens or 'N/A'} / {rl.limit_tokens or 'N/A'}")
        if rl.reset_requests or rl.reset_tokens:
            st.caption(f"Reset — Req: {rl.reset_requests or 'N/A'} | Tok: {rl.reset_tokens or 'N/A'}")
    elif summary.total_requests > 0:
        st.caption("Rate-limit headers were not exposed by the selected provider.")
    else:
        st.caption("Send a prompt to view live provider usage & limits.")


def _render_stage_progress() -> None:
    st.subheader("SDLC Stage Progress")
    current = SDLCStage(st.session_state["current_stage"])
    approved = st.session_state["approved_docs"]
    drafts = st.session_state["draft_docs"]

    stages = [
        ("Discovery", SDLCStage.DISCOVERY, None),
        ("SRS.md", SDLCStage.SRS_DRAFT, "SRS"),
        ("HLD.md", SDLCStage.HLD_DRAFT, "HLD"),
        ("TDD.md", SDLCStage.TDD_DRAFT, "TDD"),
        ("LLD.md", SDLCStage.LLD_DRAFT, "LLD"),
        ("Workflows.md", SDLCStage.WORKFLOWS_DRAFT, "Workflows"),
    ]
    for label, stage_enum, key in stages:
        if key and key in approved:
            st.markdown(f"✅ **{label}** *(Approved)*")
        elif current == stage_enum or (key and key in drafts):
            st.markdown(f"🟡 **{label}** *(In Review / Active)*")
        else:
            st.markdown(f"⬜ {label}")


def _render_downloads_panel() -> None:
    all_docs: dict[str, str] = {}
    all_docs.update(st.session_state["draft_docs"])
    all_docs.update(st.session_state["approved_docs"])

    if all_docs:
        st.subheader("Download SDLC Documents")
        for key, filename in [
            ("SRS", "SRS.md"),
            ("HLD", "HLD.md"),
            ("TDD", "TDD.md"),
            ("LLD", "LLD.md"),
            ("Workflows", "Workflows.md"),
        ]:
            if key in all_docs:
                status_tag = "Approved" if key in st.session_state["approved_docs"] else "Draft"
                st.download_button(
                    label=f"⬇️ Download {filename} ({status_tag})",
                    data=all_docs[key],
                    file_name=filename,
                    mime="text/markdown",
                    use_container_width=True,
                    key=f"dl_{key}",
                )


def _handle_document_uploads(uploaded_files: list[Any], pipeline: Pipeline) -> None:
    if not uploaded_files:
        return

    new_batch: list[tuple[str, bytes, str | None]] = []
    new_hashes: list[str] = []

    for uf in uploaded_files:
        raw = uf.getvalue()
        fhash = hashlib.sha256(raw).hexdigest()
        if fhash in st.session_state["ingested_file_hashes"]:
            continue
        new_batch.append((uf.name, raw, uf.type))
        new_hashes.append(fhash)

    if not new_batch:
        return

    with st.spinner("Validating & indexing session documents..."):
        result = pipeline.document_parser.parse_batch(new_batch)
        for rej in result.rejected:
            st.sidebar.error(f"❌ **{rej.filename}**: {rej.reason}")

        if result.valid_inputs:
            nodes_added = pipeline.dataIngestion.ingest(result.valid_inputs)
            for item in result.valid_inputs:
                fname = item.metadata.get("filename", item.doc_id) if item.metadata else item.doc_id
                st.session_state["ingested_filenames"].append(fname)
            st.sidebar.success(
                f"Indexed {len(result.valid_inputs)} file(s) ({nodes_added} chunks) for this session."
            )

        for h in new_hashes:
            st.session_state["ingested_file_hashes"].add(h)


def _handle_history_attach(history_file: Any, pipeline: Pipeline) -> None:
    if history_file is None:
        return

    raw = history_file.getvalue()
    fhash = hashlib.sha256(raw).hexdigest()
    if fhash in st.session_state["restored_history_hashes"]:
        return

    if history_file.name.lower().endswith(".json"):
        try:
            res = SessionHistoryManager.restore_from_json(raw, st.session_state)
            st.session_state["restored_history_hashes"].add(fhash)
            st.sidebar.success(
                f"Restored {res.message_count} messages at stage `{res.restored_stage}`."
            )
            st.rerun()
        except InvalidHistoryBundleError as exc:
            st.sidebar.error(f"History restore failed: {exc}")
    else:
        # Plain .md / .txt transcript attached: ingest into session RAG as reference context
        item, err = pipeline.document_parser.parse_file(
            history_file.name, raw, history_file.type
        )
        if err is not None:
            st.sidebar.error(f"Cannot attach transcript: {err.reason}")
        elif item is not None:
            nodes_added = pipeline.dataIngestion.ingest([item])
            st.session_state["restored_history_hashes"].add(fhash)
            st.sidebar.success(f"Added transcript as reference context ({nodes_added} chunks).")


def main() -> None:
    embed_model = load_embedding_model()
    SessionHistoryManager.init_session(
        st.session_state,
        embed_model=embed_model,
        pipeline_cfg=PipelineConfig(),
    )
    pipeline = _get_pipeline()

    with st.sidebar:
        st.title("⚙️ Configuration (v2)")

        provider: ProviderName = st.selectbox(
            "LLM Provider",
            options=["openai", "groq", "huggingface"],
            index=1,
        )
        preset_models = PROVIDER_MODELS[provider]
        model_choice = st.selectbox("Model", options=preset_models + ["Custom..."])
        if model_choice == "Custom...":
            model_name = st.text_input("Custom Model ID", value=preset_models[0])
        else:
            model_name = model_choice

        api_key = st.text_input(
            f"{provider.upper()} API Key (BYOK)",
            value=st.session_state["api_keys"].get(provider, ""),
            type="password",
            help="Stored in session RAM only. Never logged or saved to disk.",
        )
        st.session_state["api_keys"][provider] = api_key

        temperature = st.slider("Temperature", min_value=0.0, max_value=1.0, value=0.3, step=0.05)

        st.divider()
        st.subheader("Session Documents (Optional)")
        st.caption("Images & scanned PDFs are not accepted.")
        uploaded_docs = st.file_uploader(
            "Upload reference files",
            accept_multiple_files=True,
            key="doc_uploader",
        )
        _handle_document_uploads(uploaded_docs or [], pipeline)
        st.caption(
            f"Session vectors: **{pipeline.dataIngestion.total_vectors}** "
            f"| Files: **{len(st.session_state['ingested_filenames'])}**"
        )

        st.divider()
        _render_stage_progress()
        _render_downloads_panel()

        st.divider()
        _render_usage_panel(pipeline.usage_tracker.get_summary())

        st.divider()
        st.subheader("Session Continuity")
        if st.session_state["messages"]:
            st.download_button(
                label="💾 Download Chat History (.json)",
                data=SessionHistoryManager.export_json(st.session_state),
                file_name="session_history.json",
                mime="application/json",
                use_container_width=True,
            )
            st.download_button(
                label="📝 Download Transcript (.md)",
                data=SessionHistoryManager.export_markdown_transcript(st.session_state),
                file_name="chat_history.md",
                mime="text/markdown",
                use_container_width=True,
            )

        history_upload = st.file_uploader(
            "Attach Previous Chat History (.json or .md)",
            type=["json", "md", "txt"],
            key="history_uploader",
        )
        _handle_history_attach(history_upload, pipeline)

        if st.button("🔄 Reset Session", use_container_width=True):
            SessionHistoryManager.reset_session(st.session_state, embed_model=embed_model)
            st.rerun()

    st.title("AI Software Engineering Assistant Chatbot (v2)")
    st.caption(
        f"Active Stage: **`{st.session_state['current_stage']}`** | "
        "Guided flow: Discovery → SRS → HLD → TDD → LLD → Workflows"
    )

    if not api_key.strip():
        st.warning(f"Enter your **{provider.upper()} BYOK API key** in the sidebar to begin.")

    # Render chat history
    for idx, msg in enumerate(st.session_state["messages"]):
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("artifact_markdown"):
                fname = msg.get("artifact_filename") or "document.md"
                c1, c2 = st.columns([1, 3])
                with c1:
                    st.download_button(
                        label=f"⬇️ {fname}",
                        data=msg["artifact_markdown"],
                        file_name=fname,
                        mime="text/markdown",
                        key=f"chat_dl_{idx}",
                    )
                with st.expander("📋 Copy Raw Markdown"):
                    st.code(msg["artifact_markdown"], language="markdown")

    req_cfg = LLMRequestConfig(
        provider=provider,
        model=model_name,
        temperature=temperature,
        top_p=pipeline.config.top_p,
        max_tokens=pipeline.config.max_tokens,
    )

    # Approval Gate Bar
    if st.session_state["awaiting_approval"]:
        stage_name = st.session_state["current_stage"]
        st.info(
            f"Gate Review (**{stage_name}**): Click **Approve & Continue** to advance, "
            "or send revision feedback in the chat input below."
        )
        if st.button("✅ Approve & Continue", type="primary"):
            try:
                with st.spinner("Generating next SDLC stage..."):
                    out = pipeline.orchestrator.approve_and_advance(
                        state=st.session_state,
                        req_cfg=req_cfg,
                        api_key=api_key,
                        rag_module=pipeline.dataIngestion,
                        usage_tracker=pipeline.usage_tracker,
                    )
                SessionHistoryManager.append_message(
                    st.session_state,
                    role="assistant",
                    content=out.reply_text,
                    stage=out.stage.value,
                    artifact_name=out.artifact_name,
                    artifact_filename=out.artifact_filename,
                    artifact_markdown=out.artifact_markdown,
                )
                st.rerun()
            except (LLMGatewayError, InvalidStateTransitionError) as exc:
                st.error(str(exc))

    prompt_placeholder = (
        "Describe your software project idea..."
        if st.session_state["current_stage"] == SDLCStage.IDEA_INTAKE.value
        else "Answer discovery questions, enter revision feedback, or ask a follow-up..."
    )

    if user_prompt := st.chat_input(prompt_placeholder):
        if not api_key.strip():
            st.error("Missing API key. Please provide your BYOK API key in the sidebar.")
            return

        current_stage_before = st.session_state["current_stage"]
        SessionHistoryManager.append_message(
            st.session_state,
            role="user",
            content=user_prompt,
            stage=current_stage_before,
        )

        try:
            with st.spinner("Thinking & generating structured output..."):
                out = pipeline.orchestrator.handle_user_input(
                    user_text=user_prompt,
                    state=st.session_state,
                    req_cfg=req_cfg,
                    api_key=api_key,
                    rag_module=pipeline.dataIngestion,
                    usage_tracker=pipeline.usage_tracker,
                )
            SessionHistoryManager.append_message(
                st.session_state,
                role="assistant",
                content=out.reply_text,
                stage=out.stage.value,
                artifact_name=out.artifact_name,
                artifact_filename=out.artifact_filename,
                artifact_markdown=out.artifact_markdown,
            )
            st.rerun()
        except LLMGatewayError as exc:
            st.error(str(exc))


if __name__ == "__main__":
    main()