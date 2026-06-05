import base64
from pathlib import Path

import fitz

from src.config import settings

_LEGAL_PROMPT = """\
Você está processando um documento jurídico brasileiro.
Extraia o conteúdo desta página em ordem de leitura lógica.

Regras:
- Leia da esquerda para a direita, de cima para baixo
- Em documentos de 2 colunas: complete a coluna esquerda inteira antes da direita
- Identifique e preserve a hierarquia: título > seção > artigo > inciso > alínea > parágrafo
- Notas de rodapé e referências: mova para o final da página, após o texto principal
- Numeração de artigos na margem esquerda (ex: "Art. 5º") faz parte do texto — não ignore
- Cabeçalhos e rodapés repetitivos de paginação: remova
- Tabelas: converta para formato Markdown com | separadores
- Ignore watermarks, elementos decorativos e linhas divisórias

Retorne APENAS o Markdown resultante, sem explicações adicionais.\
"""


class VLMEngine:
    def __init__(self) -> None:
        from openai import OpenAI

        self._client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
        )

    def convert_page(self, pdf_path: Path, page_no: int) -> str:
        """Render a PDF page as image and extract Markdown via DeepSeek Vision."""
        image_b64 = self._render_page(pdf_path, page_no)

        response = self._client.chat.completions.create(
            model=settings.deepseek_model,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{image_b64}"},
                        },
                        {"type": "text", "text": _LEGAL_PROMPT},
                    ],
                }
            ],
            max_tokens=4096,
        )

        return response.choices[0].message.content or ""

    def _render_page(self, pdf_path: Path, page_no: int, dpi: int = 300) -> str:
        doc = fitz.open(str(pdf_path))
        try:
            page = doc[page_no - 1]  # Docling pages are 1-indexed
            mat = fitz.Matrix(dpi / 72, dpi / 72)
            pix = page.get_pixmap(matrix=mat)
            png_bytes = pix.tobytes("png")
        finally:
            doc.close()
        return base64.b64encode(png_bytes).decode()
