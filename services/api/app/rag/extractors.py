"""Safe multi-format document text extractors & PII redaction for Enterprise RAG.

Supported natively (zero extra dependencies):
- txt, md/markdown, csv, html (strips <script>/<style> and tags safely via stdlib HTMLParser)

Optional binary parsers (raise explicit ValueError if optional dependency is absent):
- pdf (requires pypdf), docx (requires python-docx)
"""

from __future__ import annotations

import csv
import io
import re
from html.parser import HTMLParser
from typing import Literal

SupportedFormat = Literal["txt", "md", "markdown", "csv", "html", "pdf", "docx"]

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"\b(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,4}\)?[\s-]?)\d{3,4}[\s-]?\d{3,4}\b")
CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,16}\b")


class _SafeHTMLTextExtractor(HTMLParser):
    """Extract visible text from HTML while discarding <script>, <style>, and comments."""

    SKIP_TAGS = frozenset({"script", "style", "noscript", "svg", "template"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:  # type: ignore[override]
        if tag.lower() in self.SKIP_TAGS:
            self._skip_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif tag.lower() in {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4"}:
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            cleaned = data.strip()
            if cleaned:
                self._parts.append(cleaned)

    def get_text(self) -> str:
        raw = " ".join(self._parts)
        return re.sub(r"[ \t]+\n", "\n", re.sub(r"\n{3,}", "\n\n", raw)).strip()


def extract_text(content: bytes | str, fmt: SupportedFormat) -> str:
    fmt_norm = fmt.lower().strip().lstrip(".")
    if fmt_norm in {"txt", "md", "markdown"}:
        text = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
        if fmt_norm in {"md", "markdown"}:
            text = re.sub(r"^[#]{1,6}\s+", "", text, flags=re.MULTILINE)
        return text.strip()

    if fmt_norm == "csv":
        raw_str = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
        reader = csv.reader(io.StringIO(raw_str))
        rows = [", ".join(cell.strip() for cell in row) for row in reader if any(cell.strip() for cell in row)]
        return "\n".join(rows).strip()

    if fmt_norm == "html":
        raw_str = content.decode("utf-8", errors="replace") if isinstance(content, bytes) else content
        parser = _SafeHTMLTextExtractor()
        parser.feed(raw_str)
        return parser.get_text()

    if fmt_norm == "pdf":
        raise ValueError("PDF binary extraction requires optional 'pypdf' dependency (not installed in base image).")
    if fmt_norm == "docx":
        raise ValueError("DOCX binary extraction requires optional 'python-docx' dependency (not installed in base image).")

    raise ValueError(f"Unsupported document format: {fmt}")


def redact_pii_for_rag(text: str) -> str:
    """Scrub common PII patterns (emails, phone numbers, card-like digits) before indexing."""
    redacted = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    redacted = CARD_RE.sub("[REDACTED_CARD]", redacted)
    redacted = PHONE_RE.sub("[REDACTED_PHONE]", redacted)
    return redacted
