from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.converters.docling_engine import DoclingEngine, DoclingResult


class TestDoclingEngine:
    def _make_engine(self):
        engine = DoclingEngine.__new__(DoclingEngine)
        engine._converter = None
        return engine

    def test_result_type(self, tmp_path):
        mock_doc = MagicMock()
        mock_doc.export_to_markdown.return_value = "# Título\n\nConteúdo"
        mock_doc.pages = {1: MagicMock(), 2: MagicMock()}

        mock_result = MagicMock()
        mock_result.document = mock_doc

        mock_converter = MagicMock()
        mock_converter.convert.return_value = mock_result

        engine = self._make_engine()
        engine._converter = mock_converter

        # Create a dummy PDF path (no actual file needed with mocked converter)
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4 fake")

        result = engine.convert(pdf_path)
        assert isinstance(result, DoclingResult)
        assert result.full_markdown == "# Título\n\nConteúdo"
        assert result.total_pages == 2

    def test_lazy_init(self):
        engine = self._make_engine()
        assert engine._converter is None

    def test_convert_calls_docling(self, tmp_path):
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(b"%PDF-1.4 fake")

        mock_doc = MagicMock()
        mock_doc.export_to_markdown.return_value = "texto"
        mock_doc.pages = {}

        mock_result = MagicMock()
        mock_result.document = mock_doc

        mock_converter = MagicMock()
        mock_converter.convert.return_value = mock_result

        engine = self._make_engine()
        engine._converter = mock_converter

        engine.convert(pdf_path)
        mock_converter.convert.assert_called_once_with(str(pdf_path))
