# Technical Design Document (TDD): Multi-Format Document Parser & Session FAISS RAG

- **Document ID:** `DOC-TDD-RAG`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked HLD Components:** `CMP-PAR`, `CMP-RAG`
- **Linked Requirements:** `FR-006`–`FR-011`, `FR-023`, `FR-027`, `BRL-006`–`BRL-008`, `NFR-002`, `NFR-003`, `NFR-005`

## 1. Purpose & Responsibilities
Validates uploaded session files, strictly rejects images and scanned/image-only PDFs, extracts clean text from supported digital formats, chunks and embeds text (`384`-dim), and manages a session-isolated FAISS vector index with zero-document bypass.

## 2. Internal Architecture & Layers

```mermaid
flowchart LR
    Files[Uploaded Bytes] --> ExtGuard[Extension & Size Guard]
    ExtGuard -->|Image/Binary| Reject1[Reject Error]
    ExtGuard -->|Allowed| Extractor[UTF-8 Fast-Path / MarkItDown]
    Extractor -->|PDF < 20 chars| Reject2[Scanned PDF Rejected]
    Extractor -->|Valid Text| RAG[DataIngestionModule]
    RAG --> Split[SentenceSplitter 256/32]
    Split --> Embed[Cached 384-dim HuggingFaceEmbedding]
    Embed --> Norm[L2 Normalize if Cosine]
    Norm --> FAISS[Session FaissVectorStore]
```

## 3. Technologies & Libraries
- `markitdown` (general document extraction for `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.html`, `.csv`)
- `llama-index-core` (`Document`, `SentenceSplitter`, `VectorStoreIndex`, `VectorIndexRetriever`, `StorageContext`)
- `llama-index-embeddings-huggingface` (`384`-dim, e.g., `BAAI/bge-small-en-v1.5`)
- `llama-index-vector-stores-faiss` + `faiss-cpu` + `numpy`

## 4. Internal Subcomponents & Refactoring of `developer_v2/data_ingestion.py`
- **Fix 1 (Lazy Cached Embedding):** Remove module-level `Settings.embed_model = HuggingFaceEmbedding()` from `data_ingestion.py`; pass the `@st.cache_resource` embedding instance via constructor.
- **Fix 2 (Concurrency Safety):** Stop mutating global `llama_index.core.Settings.node_parser` and `Settings.embed_model` inside `DataIngestionModule.__init__`.
- **Fix 3 (Cosine Normalization):** When `metric="cosine"`, L2-normalize vectors via `faiss.normalize_L2` (or numpy) before adding to `IndexFlatIP` and normalize query vectors consistently.
- **Fix 4 (Zero-Doc & Cutoff Support):** `similarity_search(query, top_k=5, similarity_cutoff=0.0)` returns `[]` cleanly when `self.index is None or self.total_vectors == 0` instead of raising `RuntimeError`.

## 5. Data Processing & Pipeline Hyperparameters (`FR-023`)
- `chunk_size = 256`, `chunk_overlap = 32`
- `similarity_top_k = 5` (configurable pipeline parameter)
- `similarity_cutoff = 0.0` (optional score filter on retrieved nodes)

## 6. Interface Boundaries
- `DocumentParserValidator.parse_batch(files) -> ParseBatchResult(valid_inputs, rejected_files)`
- `DataIngestionModule.ingest(documents) -> int`
- `DataIngestionModule.similarity_search(query, top_k, similarity_cutoff) -> list[dict]`

## 7. Security & Error Handling
- Blocked image extensions: `{".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".tif", ".webp", ".svg", ".ico"}`.
- Scanned PDF detection: If `.pdf` extracted text has `< 20` non-whitespace characters, emit `ScannedPDFRejectedError`.
- Per-file exception isolation: one corrupt/encrypted PDF warns the user while valid files still ingest.

## 8. Performance & Scalability
- Embedding batch size defaults (`embed_batch_size=32`); max recommended upload per file `25 MB` to protect CPU RAM.