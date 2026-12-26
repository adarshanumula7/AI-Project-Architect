# Workflow WF-002: Session Document Upload, Rejection Guard & Zero-Doc RAG

- **Workflow ID:** `WF-002`
- **Associated Requirements:** `BR-003`, `BRL-006`–`BRL-008`, `FR-006`–`FR-011`, `FR-023`, `FR-027`, `NFR-002`, `NFR-003`, `NFR-005`
- **Purpose & Business Objective:** Ground planning in uploaded session documents while strictly rejecting images/scanned PDFs and operating seamlessly when zero documents are attached.
- **Actors & Participating Components:** End User (`ROLE-001`), `CMP-UI`, `CMP-PAR` (`DocumentParserValidator`), `CMP-RAG` (`DataIngestionModule`), `CMP-CTX`, `@st.cache_resource` Embedding Model, Session `FAISS`.
- **Preconditions & Trigger:** User uploads files in sidebar (`upload` branch) OR submits a prompt (`retrieval` branch).

## Step-by-Step Execution Flow
1. **Frontend Interactions (`CMP-UI`):** User drags one or more files into the session uploader (or leaves it empty).
2. **Deduplication:** UI hashes each file (`sha256`); already-indexed files are skipped with info notice.
3. **Validation & Extraction (`CMP-PAR`):**
   - Rejects empty (`0 B`) or oversized (`> 25 MB`) files.
   - Rejects image extensions (`.png`, `.jpg`, `.jpeg`, `.webp`, `.gif`, `.bmp`, `.tiff`, `.svg`) immediately (`IMAGE_NOT_ACCEPTED`).
   - Uses UTF-8 direct read for text/code or `MarkItDown` for `.pdf`, `.docx`, `.pptx`, `.xlsx`, `.html`, `.csv`.
   - Checks extracted non-whitespace length: if `.pdf` yields `< 20` chars, rejects as `SCANNED_PDF_NOT_ACCEPTED`.
4. **FAISS Indexing (`CMP-RAG`):** Valid `IngestionInput`s are chunked (`SentenceSplitter(256, 32)`), embedded via cached `384`-dim `HuggingFaceEmbedding`, L2-normalized (for cosine), and inserted into session-scoped `FaissVectorStore`.
5. **Retrieval Branch (`CMP-CTX`):**
   - If `rag.total_vectors == 0`: **Zero-Doc Bypass** (`BRL-007`) returns `[]` cleanly.
   - If `rag.total_vectors > 0`: calls `rag.similarity_search(query, top_k=5, similarity_cutoff=0.0)` and injects hits.
6. **External APIs:** None during ingestion/retrieval (100% local CPU embedding + in-memory FAISS).
7. **Exceptions & Edge Cases:** Mixed batch (`good.docx` + `photo.png` + `scan.pdf`) rejects only the two invalid files in UI and successfully indexes `good.docx`.
8. **Postconditions:** Session FAISS reflects valid uploads only; other user sessions remain isolated.

```mermaid
flowchart TD
    Start([User Uploads Files]) --> EmptyCheck{Any files?}
    EmptyCheck -- No --> ZeroDoc[Zero-Doc Mode: total_vectors == 0 -> Bypass RAG cleanly]
    EmptyCheck -- Yes --> Loop[For Each File]
    Loop --> ImgCheck{Image ext or MIME?}
    ImgCheck -- Yes --> ErrImg[UI Error: Images Not Accepted]
    ImgCheck -- No --> Parse[UTF-8 Read or MarkItDown Extract]
    Parse --> ScanCheck{PDF & chars < 20?}
    ScanCheck -- Yes --> ErrScan[UI Error: Scanned PDFs Not Accepted]
    ScanCheck -- No --> Valid{Extract Error?}
    Valid -- Yes --> ErrParse[UI Warning: File Skipped]
    Valid -- No --> Chunk[SentenceSplitter + Cached 384d Embed + Normalize]
    Chunk --> Store[(Session FAISS Index)]
    Store --> Ready([Ready for similarity_search top_k])
```