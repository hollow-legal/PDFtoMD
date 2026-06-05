from dataclasses import dataclass
from pathlib import Path


@dataclass
class DoclingResult:
    full_markdown: str
    total_pages: int


class DoclingEngine:
    def __init__(self) -> None:
        self._converter = None

    def _get_converter(self):
        if self._converter is None:
            from docling.document_converter import DocumentConverter, PdfFormatOption
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.datamodel.base_models import InputFormat

            pipeline_options = PdfPipelineOptions()
            pipeline_options.do_ocr = True
            pipeline_options.do_table_structure = True

            self._converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
                }
            )
        return self._converter

    def convert(self, pdf_path: Path) -> DoclingResult:
        converter = self._get_converter()
        result = converter.convert(str(pdf_path))
        doc = result.document
        markdown = doc.export_to_markdown()
        total_pages = len(doc.pages) if hasattr(doc, "pages") else 1
        return DoclingResult(full_markdown=markdown, total_pages=total_pages)
