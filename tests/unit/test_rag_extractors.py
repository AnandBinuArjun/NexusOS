"""Unit tests for safe multi-format RAG extractors and PII redaction."""

from __future__ import annotations

import pytest

from app.rag.extractors import extract_text, redact_pii_for_rag


def test_html_extractor_strips_scripts_and_styles():
    html = """
    <html><head><style>body{color:red}</style><script>alert('xss')</script></head>
    <body><h1>Policy Title</h1><p>Refund window is 30 days.</p></body></html>
    """
    text = extract_text(html, "html")
    assert "alert" not in text
    assert "color:red" not in text
    assert "Policy Title" in text
    assert "Refund window is 30 days." in text


def test_csv_and_markdown_extractors():
    csv_raw = "SKU,Price\nSEAT-PRO,120.00\nONBOARD,500.00\n"
    assert "SEAT-PRO, 120.00" in extract_text(csv_raw, "csv")
    assert "Heading" in extract_text("# Heading\n\nBody text", "md")
    assert not extract_text("# Heading", "md").startswith("#")


def test_binary_parsers_fail_explicitly_without_optional_deps():
    with pytest.raises(ValueError, match="pypdf"):
        extract_text(b"%PDF-1.4", "pdf")
    with pytest.raises(ValueError, match="python-docx"):
        extract_text(b"PK", "docx")


def test_pii_redaction_scrubs_email_and_phone():
    raw = "Contact jane.doe@example.com or call +44 7700 900123 for support."
    cleaned = redact_pii_for_rag(raw)
    assert "jane.doe@example.com" not in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "900123" not in cleaned
    assert "[REDACTED_PHONE]" in cleaned
