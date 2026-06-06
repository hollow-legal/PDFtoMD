# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

PDFtoMD is a PDF-to-Markdown converter built for layout-aware extraction of Brazilian legal documents. It combines Docling (primary engine), DeepSeek Vision (VLM fallback for scanned/image-only pages), Tesseract OCR (embedded image text), and a vanilla JS SPA frontend.

## Commands

### Local Development

```bash
# Install with dev extras
pip install -e ".[dev]"

# Copy and configure environment
cp .env.example .env  # Set DEEPSEEK_API_KEY if using VLM fallback

# Start API server (hot reload)
uvicorn src.api.main:app --reload
# Access at http://localhost:8000
```

### Docker

```bash
docker-compose up --build
```

### Testing

```bash
pytest                                      # all tests
pytest tests/test_pdf_converter.py -v      # single file
pytest tests/test_api.py -v -s             # with stdout
pytest --cov=src tests/                    # with coverage
```

No linter is configured in the project yet. Python 3.11+ is required.

## Architecture

### Conversion Pipeline

The core flow is: PDF upload → async job (UUID) → page classification → Docling extraction → header/footer detection → VLM fallback for scanned pages → figure caption OCR → post-processing → Markdown output.

1. `POST /api/convert` creates a job and schedules `_run_conversion()` as a FastAPI `BackgroundTask`.
2. `PDFConverter.convert()` in `src/converters/pdf_converter.py` orchestrates the pipeline:
   - `_classify_pages()` uses PyMuPDF to detect text vs. image-only pages.
   - `DoclingEngine.convert()` handles text pages (tables, OCR, layout).
   - `VLMEngine.convert_page()` renders scanned pages at 300 DPI and calls DeepSeek Vision.
   - `HeaderFooterFilter` analyzes top/bottom 12% zones across all pages; removes text repeated on ≥40% of pages (requires ≥2 pages).
   - `ImageProcessor` runs Tesseract (PT+EN) on embedded figures.
   - `_post_process()` merges broken paragraphs (line ending without punctuation + next line starting lowercase).
3. Results are stored in-memory via `src/storage.py` and expire after `JOB_TTL_SECONDS`.

### Job Lifecycle

```
pending → processing → done
                    ↘ error
```

Poll via `GET /api/status/{job_id}` (returns `pages_via_vlm` count). Fetch result via `GET /api/result/{job_id}` (only when status is `done`).

### Key Design Decisions

- **Lazy initialization**: `DoclingEngine` and `VLMEngine` only instantiate on first use to avoid cold-start cost on every request.
- **In-memory storage**: `src/storage.py` holds all jobs; no database. Jobs are cleaned up by TTL. This means state is lost on restart.
- **VLM fallback is optional**: controlled by `VLM_FALLBACK_ENABLED` env var and a frontend checkbox. If disabled, scanned pages are skipped.
- **Frontend is static**: served by FastAPI's `StaticFiles` mount. No build step — plain HTML/CSS/JS with CDN-loaded Marked.js and Highlight.js.

### Frontend State Machine

`frontend/js/app.js` drives four screens: upload → progress → result → error. Progress polling hits `/api/status/{job_id}` until status is `done` or `error`.

## Configuration

All settings flow through `src/config.py` (Pydantic `BaseSettings`). Key env vars:

| Variable | Default | Purpose |
|---|---|---|
| `DEEPSEEK_API_KEY` | — | Required for VLM fallback |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` | OpenAI-compatible endpoint |
| `DEEPSEEK_MODEL` | `deepseek-chat` | Model name |
| `VLM_FALLBACK_ENABLED` | `true` | Toggle Vision fallback |
| `MAX_FILE_SIZE_MB` | `50` | Upload size limit |
| `JOB_TTL_SECONDS` | `3600` | In-memory result expiry |

## Testing Conventions

- Test PDFs are generated on-the-fly using `reportlab` Canvas — no fixture files checked in.
- Docling, VLM, and `ImageProcessor` are mocked with `unittest.mock`; tests do not require real API keys or Docling model downloads.
- Async API tests use `httpx` with FastAPI's `TestClient`.
