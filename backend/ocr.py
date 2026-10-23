import io
from PIL import Image, ImageOps
import pytesseract


def read_image(contents: bytes) -> str:
    image = Image.open(io.BytesIO(contents))
    image = ImageOps.exif_transpose(image).convert("RGB")
    return pytesseract.image_to_string(image).strip()

