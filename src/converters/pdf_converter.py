import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import fitz

from src.config import settings
from src.converters.base import BaseConverter, ConversionResult
from src.converters.docling_engine import DoclingEngine
from src.converters.header_footer_filter import detect_repeating_texts, strip_repeating_texts
from src.converters.image_processor import ImageProcessor
from src.converters.vlm_engine import VLMEngine

_MIN_TEXT_CHARS = 80


@dataclass
class ProgressUpdate:
    current_page: int
    total_pages: int
    pages_via_vlm: int


class PDFConverter(BaseConverter):
    def __init__(self) -> None:
        self._docling = DoclingEngine()
        self._image_proc = ImageProcessor()
        self._vlm: VLMEngine | None = VLMEngine() if settings.vlm_available else None

    def supported_extensions(self) -> list[str]:
        return [".pdf"]

    def convert(
        self,
        input_path: Path,
        output_dir: Path,
        use_vlm_fallback: bool = True,
        progress_callback: Callable[[ProgressUpdate], None] | None = None,
    ) -> ConversionResult:
        output_dir.mkdir(parents=True, exist_ok=True)

        page_types = self._classify_pages(input_path)
        total_pages = len(page_types)
        pages_via_vlm = 0

        # Detect repetitive headers/footers before running Docling
        repeating_texts, has_page_numbers = detect_repeating_texts(input_path)

        # Docling handles all pages — it's best at structured text
        docling_result = self._docling.convert(input_path)
        docling_md = strip_repeating_texts(
            docling_result.full_markdown, repeating_texts, has_page_numbers
        )

        # VLM fallback: only for pages with no extractable text (scanned/image pages)
        vlm_parts: list[tuple[int, str]] = []
        use_vlm = use_vlm_fallback and self._vlm is not None and settings.vlm_available

        for page_no, ptype in sorted(page_types.items()):
            if progress_callback:
                progress_callback(ProgressUpdate(page_no, total_pages, pages_via_vlm))

            if ptype == "image" and use_vlm:
                vlm_md = self._vlm.convert_page(input_path, page_no)  # type: ignore[union-attr]
                vlm_parts.append((page_no, vlm_md))
                pages_via_vlm += 1

        # Combine Docling output with any VLM pages
        sections: list[str] = []
        if docling_md.strip():
            sections.append(docling_md.strip())
        for _, vlm_md in vlm_parts:
            if vlm_md.strip():
                sections.append(vlm_md.strip())

        combined = "\n\n---\n\n".join(sections) if sections else ""

        # Append figure captions from OCR
        figure_captions = self._image_proc.extract_figure_captions(input_path)
        if figure_captions:
            caption_lines = ["\n## Figuras\n"]
            for pno in sorted(figure_captions):
                caption_lines.extend(figure_captions[pno])
            combined += "\n\n" + "\n\n".join(caption_lines)

        final_md = _post_process(combined)

        output_path = output_dir / "result.md"
        output_path.write_text(final_md, encoding="utf-8")

        return ConversionResult(
            markdown=final_md,
            output_path=output_path,
            pages_processed=total_pages,
            pages_via_vlm=pages_via_vlm,
        )

    def _classify_pages(self, pdf_path: Path) -> dict[int, str]:
        """Return per-page type: 'text' if extractable text found, else 'image'."""
        types: dict[int, str] = {}
        doc = fitz.open(str(pdf_path))
        try:
            for i, page in enumerate(doc, start=1):
                text = page.get_text().strip()
                types[i] = "text" if len(text) >= _MIN_TEXT_CHARS else "image"
        finally:
            doc.close()
        return types


def _post_process(markdown: str) -> str:
    # Merge broken paragraphs: line ending without punctuation + next line starts lowercase
    markdown = re.sub(
        r"([^.!?:;\n])\n\n([a-záéíóúãõâêîôûàç])",
        lambda m: m.group(1) + " " + m.group(2),
        markdown,
    )
    # Remove excessive blank lines
    markdown = re.sub(r"\n{3,}", "\n\n", markdown)
    # Strip trailing whitespace per line
    markdown = "\n".join(line.rstrip() for line in markdown.split("\n"))
    return markdown.strip()
