from __future__ import annotations

import hashlib
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Literal, Sequence

from markitdown import MarkItDown, StreamInfo

from src.data_ingestion import IngestionInput

BLOCKED_IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".bmp",
        ".tiff",
        ".tif",
        ".webp",
        ".svg",
        ".ico",
        ".heic",
    }
)

TEXT_FASTPATH_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".txt",
        ".md",
        ".markdown",
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".java",
        ".go",
        ".rs",
        ".cpp",
        ".c",
        ".h",
        ".cs",
        ".rb",
        ".php",
        ".json",
        ".yaml",
        ".yml",
        ".toml",
        ".xml",
        ".sql",
        ".sh",
        ".ini",
        ".cfg",
    }
)

MIN_EXTRACTED_CHARS: int = 20
MAX_FILE_SIZE_BYTES: int = 25 * 1024 * 1024  # 25 MB

ErrorCode = Literal[
    "IMAGE_NOT_ACCEPTED",
    "SCANNED_PDF_NOT_ACCEPTED",
    "FILE_TOO_LARGE",
    "EMPTY_FILE",
    "PARSE_ERROR",
]


@dataclass
class RejectedFile:
    filename: str
    reason: str
    error_code: ErrorCode


@dataclass
class ParseBatchResult:
    valid_inputs: list[IngestionInput]
    rejected: list[RejectedFile]


class DocumentParserValidator:
    """
    Extracts text from heterogeneous digital documents while explicitly rejecting
    image files and scanned (image-only) PDFs.
    """

    def __init__(self, max_file_size_bytes: int = MAX_FILE_SIZE_BYTES) -> None:
        self.max_file_size_bytes = max_file_size_bytes
        self._markitdown = MarkItDown(enable_plugins=False)

    @staticmethod
    def _non_whitespace_count(text: str) -> int:
        return len("".join(text.split()))

    def parse_file(
        self,
        filename: str,
        raw_bytes: bytes,
        mime_type: str | None = None,
    ) -> tuple[IngestionInput | None, RejectedFile | None]:
        ext = Path(filename).suffix.lower()
        mime = (mime_type or "").lower()

        if len(raw_bytes) == 0:
            return None, RejectedFile(
                filename=filename,
                reason="File is empty (0 bytes).",
                error_code="EMPTY_FILE",
            )

        if len(raw_bytes) > self.max_file_size_bytes:
            limit_mb = self.max_file_size_bytes // (1024 * 1024)
            return None, RejectedFile(
                filename=filename,
                reason=f"File exceeds the {limit_mb} MB upload limit.",
                error_code="FILE_TOO_LARGE",
            )

        if ext in BLOCKED_IMAGE_EXTENSIONS or mime.startswith("image/"):
            return None, RejectedFile(
                filename=filename,
                reason="Images are not accepted. Please upload text-based documents only.",
                error_code="IMAGE_NOT_ACCEPTED",
            )

        try:
            if ext in TEXT_FASTPATH_EXTENSIONS:
                extracted = raw_bytes.decode("utf-8", errors="replace")
            else:
                stream = BytesIO(raw_bytes)
                stream_info = StreamInfo(extension=ext) if ext else None
                result = self._markitdown.convert_stream(stream, stream_info=stream_info)
                extracted = getattr(result, "markdown", None) or getattr(result, "text_content", "") or ""
        except Exception as exc:
            return None, RejectedFile(
                filename=filename,
                reason=f"Could not extract text from '{filename}': {exc}",
                error_code="PARSE_ERROR",
            )

        clean_chars = self._non_whitespace_count(extracted)
        if ext == ".pdf" and clean_chars < MIN_EXTRACTED_CHARS:
            return None, RejectedFile(
                filename=filename,
                reason="Scanned or image-only PDFs are not accepted (no extractable text found).",
                error_code="SCANNED_PDF_NOT_ACCEPTED",
            )

        if clean_chars < MIN_EXTRACTED_CHARS:
            return None, RejectedFile(
                filename=filename,
                reason=f"No usable text content found in '{filename}'.",
                error_code="EMPTY_FILE",
            )

        digest = hashlib.sha256(raw_bytes).hexdigest()[:12]
        doc_id = f"{filename}_{digest}"
        return (
            IngestionInput(
                doc_id=doc_id,
                text=extracted.strip(),
                metadata={"filename": filename, "extension": ext, "sha256_prefix": digest},
            ),
            None,
        )

    def parse_batch(
        self,
        files: Sequence[tuple[str, bytes, str | None]],
    ) -> ParseBatchResult:
        valid_inputs: list[IngestionInput] = []
        rejected: list[RejectedFile] = []

        for filename, raw_bytes, mime_type in files:
            item, err = self.parse_file(filename=filename, raw_bytes=raw_bytes, mime_type=mime_type)
            if err is not None:
                rejected.append(err)
            elif item is not None:
                valid_inputs.append(item)

        return ParseBatchResult(valid_inputs=valid_inputs, rejected=rejected)