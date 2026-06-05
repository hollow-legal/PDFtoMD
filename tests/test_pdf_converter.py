from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.converters.base import ConversionResult
from src.converters.pdf_converter import PDFConverter, _post_process


class TestPostProcess:
    def test_merges_broken_paragraph(self):
        text = "O contrato prevê que as partes\n\ndevem cumprir"
        result = _post_process(text)
        assert "partes devem cumprir" in result

    def test_does_not_merge_after_period(self):
        text = "Encerra-se o artigo.\n\nO próximo artigo começa."
        result = _post_process(text)
        assert ".\n\n" in result

    def test_removes_excessive_blank_lines(self):
        result = _post_process("linha1\n\n\n\nlinha2")
        assert "\n\n\n" not in result

    def test_strips_trailing_whitespace(self):
        result = _post_process("linha com espaço   \noutra")
        for line in result.split("\n"):
            assert line == line.rstrip()


class TestPDFConverter:
    def _make_converter(self):
        with patch("src.converters.pdf_converter.DoclingEngine"), \
             patch("src.converters.pdf_converter.ImageProcessor"), \
             patch("src.converters.pdf_converter.settings") as mock_settings:
            mock_settings.vlm_available = False
            converter = PDFConverter()
        return converter

    def test_supported_extensions(self):
        converter = self._make_converter()
        assert ".pdf" in converter.supported_extensions()

    def test_classify_pages_returns_dict(self, tmp_path):
        """Classify pages returns a dict keyed by 1-indexed page numbers."""
        from reportlab.pdfgen import canvas as rl_canvas

        pdf_path = tmp_path / "sample.pdf"
        c = rl_canvas.Canvas(str(pdf_path))
        c.drawString(100, 750, "Olá, este é um texto de teste para classificação.")
        c.save()

        converter = self._make_converter()
        types = converter._classify_pages(pdf_path)
        assert isinstance(types, dict)
        assert 1 in types
        assert types[1] in ("text", "image")

    def test_convert_simple_pdf(self, tmp_path):
        from reportlab.pdfgen import canvas as rl_canvas

        pdf_path = tmp_path / "simple.pdf"
        c = rl_canvas.Canvas(str(pdf_path))
        c.drawString(100, 750, "Artigo 1º — Das disposições gerais")
        c.save()

        mock_docling = MagicMock()
        mock_docling.convert.return_value = MagicMock(
            full_markdown="# Artigo 1º\n\nDas disposições gerais",
            total_pages=1,
        )
        mock_image_proc = MagicMock()
        mock_image_proc.extract_figure_captions.return_value = {}

        with patch("src.converters.pdf_converter.DoclingEngine", return_value=mock_docling), \
             patch("src.converters.pdf_converter.ImageProcessor", return_value=mock_image_proc), \
             patch("src.converters.pdf_converter.settings") as mock_settings:
            mock_settings.vlm_available = False
            converter = PDFConverter()
            converter._docling = mock_docling
            converter._image_proc = mock_image_proc
            converter._vlm = None

            result = converter.convert(pdf_path, tmp_path / "out")

        assert isinstance(result, ConversionResult)
        assert "Artigo" in result.markdown
        assert result.output_path.exists()
