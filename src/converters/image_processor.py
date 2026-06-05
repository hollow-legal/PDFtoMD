import io
from pathlib import Path

import fitz
import pytesseract
from PIL import Image


class ImageProcessor:
    MIN_CONFIDENCE = 60

    def extract_figure_captions(self, pdf_path: Path) -> dict[int, list[str]]:
        """Extract embedded images from each PDF page and OCR them for captions."""
        captions: dict[int, list[str]] = {}

        doc = fitz.open(str(pdf_path))
        try:
            for page_idx, page in enumerate(doc, start=1):
                page_captions: list[str] = []
                for img_idx, img_info in enumerate(page.get_images(full=True), start=1):
                    xref = img_info[0]
                    try:
                        base_image = doc.extract_image(xref)
                        text = self._ocr_bytes(base_image["image"])
                        if text:
                            page_captions.append(f"> **Figura {img_idx}:** {text}")
                    except Exception:
                        continue
                if page_captions:
                    captions[page_idx] = page_captions
        finally:
            doc.close()

        return captions

    def _ocr_bytes(self, img_bytes: bytes) -> str:
        try:
            img = Image.open(io.BytesIO(img_bytes))
            data = pytesseract.image_to_data(
                img,
                lang="por+eng",
                output_type=pytesseract.Output.DICT,
            )
            words = [
                word
                for word, conf in zip(data["text"], data["conf"])
                if isinstance(conf, (int, float)) and int(conf) >= self.MIN_CONFIDENCE and word.strip()
            ]
            return " ".join(words).strip()
        except Exception:
            return ""
