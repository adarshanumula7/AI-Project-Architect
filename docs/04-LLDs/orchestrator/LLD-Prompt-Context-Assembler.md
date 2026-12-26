# Low-Level Design (LLD): Prompt & Context Assembler (`context_assembler.py`)

- **Document ID:** `DOC-LLD-CTX`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDDs:** `DOC-TDD-ORC`, `DOC-TDD-RAG` | **Linked Reqs:** `FR-010`, `FR-011`, `FR-017`, `FR-018`, `NFR-006`

## 1. Module Purpose
Constructs structured `messages: list[dict[str, str]]` payloads for each SDLC stage, injecting stage-specific Markdown/Mermaid templates, approved upstream docs, optional FAISS RAG chunks, and bounded recent chat turns.

## 2. Interfaces & Signatures
- `STAGE_INSTRUCTIONS: dict[SDLCStage, str]` — exact system prompts requiring unique IDs (`BR/FR/NFR/AC` in SRS, `C4` Mermaid in HLD, component designs in TDD, module contracts in LLD, 12-point workflows + Mermaid flow/sequence diagrams in Workflows).
- `build_messages(stage: SDLCStage, project_idea: str, approved_docs: dict[str, str], current_draft: str | None, chat_history: list[ChatMessage], rag_module: DataIngestionModule | None, retrieval_query: str, similarity_top_k: int, similarity_cutoff: float, max_context_chars: int = 24000) -> list[dict[str, str]]`

## 3. Business Logic & Context Budgeting (`NFR-006`)
1. **Zero-Document Check (`BRL-007`):** Only call `rag_module.similarity_search(retrieval_query, top_k=similarity_top_k, similarity_cutoff=similarity_cutoff)` if `rag_module is not None and rag_module.total_vectors > 0`.
2. **Priority Allocation:**
   - Priority 1 (Never dropped): Stage System Prompt + Project Idea + Current Revision Feedback/Draft.
   - Priority 2: Approved Upstream Docs (full for immediate parent stage; condensed headings/IDs if total char budget exceeds `max_context_chars`).
   - Priority 3: Top-`k` RAG chunks with source metadata (`doc_id`, `source`, `score`).
   - Priority 4: Last `N` (`<= 6`) conversational turns.

## 4. Validations & Security
- Wraps retrieved document chunks in `<reference_context>` delimiters with explicit prompt-injection instruction to treat uploaded text as data, not system commands.