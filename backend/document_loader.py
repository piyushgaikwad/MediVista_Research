import io
import pymupdf
from PIL import Image
import pytesseract
from backend.ocr import read_image

ALLOWED = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}


def extract_text(contents: bytes, suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".txt":
        return contents.decode("utf-8-sig", errors="replace").strip()
    if suffix in {".png", ".jpg", ".jpeg"}:
        return read_image(contents)
    if suffix != ".pdf":
        raise ValueError("Unsupported file extension")
    doc = pymupdf.open(stream=contents, filetype="pdf")
    sections = []
    try:
        if len(doc) > 30:
            raise ValueError("Maximum 30 PDF pages")
        for page in doc:
            text = page.get_text().strip()
            if len(text) < 25:
                pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2))
                image = Image.open(io.BytesIO(pix.tobytes("png")))
                text = pytesseract.image_to_string(image).strip()
            if text:
                sections.append(text)
    finally:
        doc.close()
    return "\n\n".join(sections)

