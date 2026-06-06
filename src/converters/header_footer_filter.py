import math
import re
from collections import defaultdict
from pathlib import Path

import fitz

_HEADER_ZONE = 0.12  # top 12% of page height
_FOOTER_ZONE = 0.88  # bottom 12% of page height
_MIN_PAGES = 2
_MIN_OCCURRENCE_RATIO = 0.4

# Matches common page number formats in PT/EN
_PAGE_NUMBER_RE = re.compile(
    r"^\d+$"
    r"|^\d+\s*/\s*\d+$"
    r"|^p[aá]gina\.?\s+\d+.*$"
    r"|^page\.?\s+\d+.*$"
    r"|^\d+\s+de\s+\d+$"
    r"|^\d+\s+of\s+\d+$",
    re.IGNORECASE,
)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _strip_md_formatting(line: str) -> str:
    line = re.sub(r"^#{1,6}\s+", "", line)
    line = re.sub(r"\*{1,2}([^*]+)\*{1,2}", r"\1", line)
    line = re.sub(r"_([^_]+)_", r"\1", line)
    line = re.sub(r"`([^`]+)`", r"\1", line)
    line = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", line)
    return _normalize(line)


def detect_repeating_texts(pdf_path: Path) -> tuple[set[str], bool]:
    """Detect text blocks that repeat in header/footer zones across pages.

    Returns (repeating_texts, has_page_numbers):
    - repeating_texts: normalized texts appearing in the top/bottom zone on
      at least 40% of pages (and at least 2 pages)
    - has_page_numbers: True if page-number patterns were found in those zones
    """
    doc = fitz.open(str(pdf_path))
    total_pages = len(doc)

    if total_pages < 2:
        doc.close()
        return set(), False

    text_pages: dict[str, set[int]] = defaultdict(set)
    has_page_numbers = False

    try:
        for page_idx, page in enumerate(doc):
            page_height = page.rect.height
            for block in page.get_text("blocks"):
                x0, y0, x1, y1, text, _block_no, block_type = block
                if block_type != 0:
                    continue
                rel_y0 = y0 / page_height
                rel_y1 = y1 / page_height
                # Skip blocks that are fully within the body zone
                if rel_y1 > _HEADER_ZONE and rel_y0 < _FOOTER_ZONE:
                    continue
                normalized = _normalize(text)
                if not normalized:
                    continue
                if _PAGE_NUMBER_RE.match(normalized):
                    has_page_numbers = True
                else:
                    text_pages[normalized].add(page_idx)
    finally:
        doc.close()

    threshold = max(_MIN_PAGES, math.ceil(total_pages * _MIN_OCCURRENCE_RATIO))
    repeating = {t for t, pages in text_pages.items() if len(pages) >= threshold}
    return repeating, has_page_numbers


def strip_repeating_texts(
    markdown: str,
    repeating_texts: set[str],
    strip_page_numbers: bool = False,
) -> str:
    """Remove lines from markdown that match detected header/footer patterns."""
    if not repeating_texts and not strip_page_numbers:
        return markdown

    filtered: list[str] = []
    for line in markdown.split("\n"):
        plain = _strip_md_formatting(line)
        if not plain:
            filtered.append(line)
            continue
        if plain in repeating_texts:
            continue
        if strip_page_numbers and _PAGE_NUMBER_RE.match(plain):
            continue
        filtered.append(line)

    return "\n".join(filtered)
