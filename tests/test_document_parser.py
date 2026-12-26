from __future__ import annotations

import pytest

from src.document_parser import DocumentParserValidator


def test_rejects_image_extensions() -> None:
    parser = DocumentParserValidator()
    result = parser.parse_batch(
        [
            ("diagram.png", b"\x89PNG\r\n\x1a\nfake", "image/png"),
            ("photo.jpg", b"\xff\xd8\xff\xe0fake", "image/jpeg"),
        ]
    )
    assert len(result.valid_inputs) == 0
    assert len(result.rejected) == 2
    assert all(r.error_code == "IMAGE_NOT_ACCEPTED" for r in result.rejected)


def test_rejects_scanned_pdf_with_low_text(monkeypatch: pytest.MonkeyPatch) -> None:
    parser = DocumentParserValidator()

    class _FakeResult:
        markdown = "   \n  "

    monkeypatch.setattr(parser._markitdown, "convert_stream", lambda *a, **kw: _FakeResult())
    item, err = parser.parse_file("scan.pdf", b"%PDF-1.4 dummy bytes", "application/pdf")
    assert item is None
    assert err is not None
    assert err.error_code == "SCANNED_PDF_NOT_ACCEPTED"


def test_accepts_utf8_markdown_and_mixed_batch() -> None:
    parser = DocumentParserValidator()
    valid_md = b"# Project Brief\nThis system solves distributed task scheduling cleanly."
    result = parser.parse_batch(
        [
            ("brief.md", valid_md, "text/markdown"),
            ("avatar.webp", b"RIFFwebp", "image/webp"),
            ("empty.txt", b"", "text/plain"),
        ]
    )
    assert len(result.valid_inputs) == 1
    assert result.valid_inputs[0].metadata["filename"] == "brief.md"
    assert {r.error_code for r in result.rejected} == {"IMAGE_NOT_ACCEPTED", "EMPTY_FILE"}