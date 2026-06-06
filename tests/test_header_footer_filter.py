from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.converters.header_footer_filter import (
    _normalize,
    _strip_md_formatting,
    detect_repeating_texts,
    strip_repeating_texts,
)


class TestNormalize:
    def test_collapses_whitespace(self):
        assert _normalize("  foo  bar  ") == "foo bar"

    def test_strips_newlines(self):
        assert _normalize("foo\nbar") == "foo bar"


class TestStripMdFormatting:
    def test_removes_bold(self):
        assert _strip_md_formatting("**Título**") == "Título"

    def test_removes_italic(self):
        assert _strip_md_formatting("*texto*") == "texto"

    def test_removes_heading_markers(self):
        assert _strip_md_formatting("## Seção") == "Seção"

    def test_removes_inline_code(self):
        assert _strip_md_formatting("`código`") == "código"

    def test_removes_link(self):
        assert _strip_md_formatting("[texto](http://exemplo.com)") == "texto"

    def test_plain_text_unchanged(self):
        assert _strip_md_formatting("texto simples") == "texto simples"


class TestStripRepeatingTexts:
    def test_removes_matching_lines(self):
        md = "# Título\n\nConteúdo real\n\nCABEÇALHO REPETITIVO\n\nMais conteúdo"
        result = strip_repeating_texts(md, {"CABEÇALHO REPETITIVO"})
        assert "CABEÇALHO REPETITIVO" not in result
        assert "Conteúdo real" in result

    def test_removes_page_numbers_when_flag_set(self):
        md = "Conteúdo\n\n42\n\nMais conteúdo"
        result = strip_repeating_texts(md, set(), strip_page_numbers=True)
        assert "\n42\n" not in result
        assert "Conteúdo" in result

    def test_page_numbers_kept_when_flag_false(self):
        md = "Conteúdo\n\n42\n\nMais conteúdo"
        result = strip_repeating_texts(md, set(), strip_page_numbers=False)
        assert "42" in result

    def test_strips_through_md_formatting(self):
        md = "**CABEÇALHO REPETITIVO**\n\nConteúdo"
        result = strip_repeating_texts(md, {"CABEÇALHO REPETITIVO"})
        assert "CABEÇALHO REPETITIVO" not in result
        assert "Conteúdo" in result

    def test_empty_repeating_set_is_noop(self):
        md = "linha1\n\nlinha2"
        assert strip_repeating_texts(md, set()) == md

    def test_preserves_empty_lines(self):
        md = "# Título\n\nConteúdo"
        result = strip_repeating_texts(md, set())
        assert result == md

    def test_page_number_format_slash(self):
        md = "Conteúdo\n\n1/10\n\nFim"
        result = strip_repeating_texts(md, set(), strip_page_numbers=True)
        assert "1/10" not in result

    def test_page_number_format_portuguese(self):
        md = "Conteúdo\n\n1 de 10\n\nFim"
        result = strip_repeating_texts(md, set(), strip_page_numbers=True)
        assert "1 de 10" not in result

    def test_page_number_format_pagina(self):
        md = "Conteúdo\n\nPágina 5\n\nFim"
        result = strip_repeating_texts(md, set(), strip_page_numbers=True)
        assert "Página 5" not in result


class TestDetectRepeatingTexts:
    def _make_page_mock(self, texts_with_positions):
        """texts_with_positions: list of (rel_y0, rel_y1, text) tuples."""
        page = MagicMock()
        page.rect.height = 800.0
        blocks = []
        for rel_y0, rel_y1, text in texts_with_positions:
            y0 = rel_y0 * 800.0
            y1 = rel_y1 * 800.0
            blocks.append((0, y0, 100, y1, text, 0, 0))  # block_type=0 (text)
        page.get_text.return_value = blocks
        return page

    def test_single_page_returns_empty(self, tmp_path):
        with patch("src.converters.header_footer_filter.fitz.open") as mock_open:
            doc = MagicMock()
            doc.__len__.return_value = 1
            doc.__iter__.return_value = iter([])
            mock_open.return_value.__enter__ = MagicMock(return_value=doc)
            mock_open.return_value = doc

            repeating, has_pn = detect_repeating_texts(tmp_path / "x.pdf")
            assert repeating == set()
            assert not has_pn

    def test_detects_repeated_header(self, tmp_path):
        with patch("src.converters.header_footer_filter.fitz.open") as mock_open:
            page1 = MagicMock()
            page1.rect.height = 800.0
            # Header at top (rel_y0=0.02, rel_y1=0.08) — within top 12%
            page1.get_text.return_value = [
                (0, 16, 400, 64, "CABEÇALHO DO DOCUMENTO", 0, 0),   # header
                (0, 200, 400, 400, "Conteúdo da página 1", 1, 0),   # body
            ]

            page2 = MagicMock()
            page2.rect.height = 800.0
            page2.get_text.return_value = [
                (0, 16, 400, 64, "CABEÇALHO DO DOCUMENTO", 0, 0),
                (0, 200, 400, 400, "Conteúdo da página 2", 1, 0),
            ]

            page3 = MagicMock()
            page3.rect.height = 800.0
            page3.get_text.return_value = [
                (0, 16, 400, 64, "CABEÇALHO DO DOCUMENTO", 0, 0),
                (0, 200, 400, 400, "Conteúdo da página 3", 1, 0),
            ]

            doc = MagicMock()
            doc.__len__.return_value = 3
            doc.__iter__.return_value = iter([page1, page2, page3])
            doc.__enter__ = MagicMock(return_value=doc)
            doc.__exit__ = MagicMock(return_value=False)
            mock_open.return_value = doc

            repeating, has_pn = detect_repeating_texts(tmp_path / "x.pdf")
            assert "CABEÇALHO DO DOCUMENTO" in repeating
            assert not has_pn

    def test_detects_page_numbers_in_footer(self, tmp_path):
        with patch("src.converters.header_footer_filter.fitz.open") as mock_open:
            pages = []
            for i in range(3):
                page = MagicMock()
                page.rect.height = 800.0
                # Footer (rel_y0=0.93) with page number
                page.get_text.return_value = [
                    (0, 744, 400, 770, str(i + 1), 0, 0),  # page number in footer
                ]
                pages.append(page)

            doc = MagicMock()
            doc.__len__.return_value = 3
            doc.__iter__.return_value = iter(pages)
            doc.__enter__ = MagicMock(return_value=doc)
            doc.__exit__ = MagicMock(return_value=False)
            mock_open.return_value = doc

            repeating, has_pn = detect_repeating_texts(tmp_path / "x.pdf")
            assert has_pn

    def test_body_text_not_flagged(self, tmp_path):
        with patch("src.converters.header_footer_filter.fitz.open") as mock_open:
            pages = []
            for _ in range(3):
                page = MagicMock()
                page.rect.height = 800.0
                # Body text (rel_y0=0.3, rel_y1=0.6) — should NOT be flagged
                page.get_text.return_value = [
                    (0, 240, 400, 480, "Texto do corpo do documento", 0, 0),
                ]
                pages.append(page)

            doc = MagicMock()
            doc.__len__.return_value = 3
            doc.__iter__.return_value = iter(pages)
            doc.__enter__ = MagicMock(return_value=doc)
            doc.__exit__ = MagicMock(return_value=False)
            mock_open.return_value = doc

            repeating, has_pn = detect_repeating_texts(tmp_path / "x.pdf")
            assert "Texto do corpo do documento" not in repeating
