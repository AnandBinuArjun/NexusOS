"""Validate internal Markdown relative links and referenced local image assets."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
IMG_SRC_RE = re.compile(r'<img[^>]+src="([^"]+)"')
IGNORE_DIRS = {".git", "node_modules", ".next", ".pytest_cache", "__pycache__"}


def _iter_md_files() -> list[Path]:
    files: list[Path] = []
    for p in ROOT.rglob("*.md"):
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        files.append(p)
    return sorted(files)


def main() -> None:
    md_files = _iter_md_files()
    broken: list[str] = []

    for md in md_files:
        text = md.read_text(encoding="utf-8", errors="replace")
        # Strip fenced code blocks to avoid checking example links inside code.
        stripped = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
        targets = LINK_RE.findall(stripped) + IMG_SRC_RE.findall(stripped)
        for raw in targets:
            target = raw.strip().split(" ", 1)[0]
            if not target or target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (md.parent / path_part).resolve()
            if not resolved.exists():
                broken.append(f"{md.relative_to(ROOT)} -> {target}")

    if broken:
        print(f"Found {len(broken)} broken internal link(s)/asset(s):", file=sys.stderr)
        for item in broken:
            print(f"  - {item}", file=sys.stderr)
        sys.exit(1)

    print(f"Validated {len(md_files)} Markdown files: 0 broken internal links or missing local assets.")


if __name__ == "__main__":
    main()
