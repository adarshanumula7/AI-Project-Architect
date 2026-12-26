# ADR-002: Multi-Format Parsing, Scanned-PDF Rejection & Session-Isolated FAISS RAG

- **Document ID:** `DOC-ADR-002`
- **Version:** 0.2.0
- **Status:** Approved
- **Date:** 2026-12-26
- **Linked Requirements:** `FR-006`–`FR-011`, `FR-023`, `FR-027`, `NFR-002`, `NFR-003`, `NFR-005`

## Context
Users may upload diverse file types per session or upload zero files. Images and scanned (image-only) PDFs must be rejected with clear frontend feedback. Pipeline parameters include `top_k`, `top_p`, and `max_tokens`.

## Decisions
1. **Parsing via `MarkItDown` + UTF-8 Fast-Path + Strict Image/Scanned-PDF Guard:**
   - Pre-reject image extensions (`.png`, `.jpg`, `.jpeg`, `.gif`, `.bmp`, `.tiff`, `.webp`, `.svg`) in both Streamlit uploader and `CMP-PAR`.
   - Use direct UTF-8 read for plain text/code files and **`MarkItDown`** for `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.html`, `.csv`.
   - Reject PDFs yielding `< 20` non-whitespace extracted characters as **scanned / image-only PDFs**.
2. **Session-Isolated `DataIngestionModule` Refactor:**
   - Remove module-level `Settings.embed_model = HuggingFaceEmbedding()` from `data_ingestion.py`; inject a `@st.cache_resource` `384`-dim embedding instance.
   - Normalize vectors when `metric="cosine"` with `faiss.IndexFlatIP` so cosine scores lie in `[0, 1]`.
   - Return `[]` cleanly when `total_vectors == 0` (`BRL-007`).
3. **Parameter Clarification (`top_k` vs `top_p`):**
   - `similarity_top_k` (default `5`) and optional `similarity_cutoff` (default `0.0`) govern FAISS retrieval.
   - `top_p` (default `0.95`) and `max_tokens` (default `4096`) govern LLM completion sampling/length.

## Consequences
- **Positive:** Lightweight, no heavy OCR dependencies, deterministic rejection of scanned PDFs, thread-safe concurrent Streamlit sessions.