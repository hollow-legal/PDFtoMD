FROM python:3.11-slim

# System deps: tesseract (PT + EN), fonts, PyMuPDF native libs
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-por \
    tesseract-ocr-eng \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir -e ".[dev]"

# Pre-download Docling ML models to avoid cold-start delay at runtime
# (adds ~2 GB to image; remove this line if you prefer on-demand download)
RUN python -c "from src.converters.docling_engine import DoclingEngine; DoclingEngine()._get_converter()" || true

COPY . .

EXPOSE 8000

CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
