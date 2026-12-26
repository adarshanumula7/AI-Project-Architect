# Low-Level Design (LLD): Document Parser & Validator (`document_parser.py`)

- **Document ID:** `DOC-LLD-PAR`
- **Version:** 0.1.0
- **Status:** Under Review
- **Linked TDD:** `DOC-TDD-RAG` | **Linked Reqs:** `FR-007`, `FR-027`, `BRL-008`, `NFR-005`

## 1. Module Purpose
Validates uploaded files, blocks images and scanned (image-only) PDFs with explicit errors, and extracts clean text/Markdown into `IngestionInput` objects for `DataIngestionModule`.

## 2. Constants & Data Models

```python
BLOCKED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tiff", ".tif", ".webp", ".svg", ".ico"
})
TEXT_FASTPATH_EXTENSIONS: frozenset[str] = frozenset({
    ".txt", ".md", ".py", ".js", ".ts", ".java", ".go", ".rs", ".cpp", ".c",
    ".json", ".yaml", ".yml", ".toml", ".xml", ".sql", ".sh", ".env.example"
})
MIN_EXTRACTED_CHARS: int = 20
MAX_FILE_SIZE_BYTES: int = 25 * 1024 * 1024

@dataclass
class RejectedFile:
    filename: str
    reason: str
    error_code: Literal["IMAGE_NOT_ACCEPTED", "SCANNED_PDF_NOT_ACCEPTED", "FILE_TOO_LARGE", "EMPTY_FILE", "PARSE_ERROR"]

@dataclass
class ParseBatchResult:
    valid_inputs: list[IngestionInput]
    rejected: list[RejectedFile]
```

## 3. Class & Method Signatures
- `DocumentParserValidator.__init__(max_file_size_bytes: int = MAX_FILE_SIZE_BYTES)`
- `parse_file(filename: str, raw_bytes: bytes, mime_type: str | None = None) -> IngestionInput`
- `parse_batch(files: Sequence[tuple[str, bytes, str | None]]) -> ParseBatchResult`

## 4. Processing Rules
1. Reject if `len(raw_bytes) == 0` (`EMPTY_FILE`) or `len(raw_bytes) > max_file_size_bytes` (`FILE_TOO_LARGE`).
2. Reject if `ext in BLOCKED_IMAGE_EXTENSIONS` or `mime_type.startswith("image/")` → reason: `"Images are not accepted. Please upload text-based documents."` (`IMAGE_NOT_ACCEPTED`).
3. If `ext in TEXT_FASTPATH_EXTENSIONS`: decode UTF-8 (`errors="replace"`).
4. Otherwise use `MarkItDown().convert_stream(BytesIO(raw_bytes), file_extension=ext)` to extract text/Markdown.
5. Strip whitespace; if `ext == ".pdf"` and `len(non_whitespace_text) < MIN_EXTRACTED_CHARS`: reject with `"Scanned or image-only PDFs are not accepted (no extractable text found)."` (`SCANNED_PDF_NOT_ACCEPTED`).
6. If non-PDF yields `< MIN_EXTRACTED_CHARS`: reject as `EMPTY_FILE`.
7. Return `IngestionInput(doc_id=f"{filename}_{sha256[:8]}", text=extracted_text, metadata={"filename": filename, "extension": ext})`.

## 5. Edge Cases
- Corrupt `.docx`/`.pdf` catching `Exception` from `MarkItDown` returns `RejectedFile(..., error_code="PARSE_ERROR")` without halting remaining files in the batch.