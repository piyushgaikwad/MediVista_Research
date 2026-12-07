"""OCR for prescription research. All recognition is tentative, never medication verification.

Tesseract is fast for printed content; TrOCR is line-oriented handwriting OCR.
The two methods may disagree. This module never decides that a drug name is correct.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageEnhance, ImageOps

MAX_PAGES = 3
MAX_PIXELS = 20_000_000


def _images(data: bytes, suffix: str) -> list[Image.Image]:
    suffix = suffix.lower()
    if suffix in {".jpg", ".jpeg", ".png"}:
        try:
            with Image.open(io.BytesIO(data)) as source:
                if source.width * source.height > MAX_PIXELS:
                    raise ValueError("Image exceeds 20 megapixels")
                return [ImageOps.exif_transpose(source).convert("RGB")]
        except (OSError, ValueError) as exc:
            raise ValueError(f"Unreadable prescription image: {exc}") from exc
    if suffix != ".pdf":
        raise ValueError("Only PNG, JPG, JPEG and PDF are supported")
    import pymupdf
    doc = pymupdf.open(stream=data, filetype="pdf")
    try:
        if not 1 <= len(doc) <= MAX_PAGES:
            raise ValueError("Prescription PDFs must contain 1 to 3 pages")
        pages = []
        for page in doc:
            pix = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5))
            if pix.width * pix.height > MAX_PIXELS:
                raise ValueError("Rendered PDF page exceeds 20 megapixels")
            with Image.open(io.BytesIO(pix.tobytes("png"))) as im:
                pages.append(im.convert("RGB"))
        return pages
    finally:
        doc.close()


def _preprocess(img: Image.Image) -> Image.Image:
    gray = ImageOps.autocontrast(ImageOps.grayscale(img))
    return ImageEnhance.Contrast(gray).enhance(1.15).convert("RGB")


def _trocr_lines(image: Image.Image) -> list[Image.Image]:
    """Conservative line crops for TrOCR; return empty when no plausible lines exist.

    A full-page image is NOT passed into a model trained for single text lines.
    """
    import cv2
    import numpy as np
    gray = np.asarray(ImageOps.grayscale(image))
    h, w = gray.shape
    if h < 20 or w < 40:
        return []
    # Mild blur removes small scan noise; Otsu threshold finds likely ink.
    blur = cv2.GaussianBlur(gray, (3, 3), 0)
    _, binary = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Remove isolated specks without destroying handwriting strokes.
    binary = cv2.morphologyEx(binary, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    row_ink = np.count_nonzero(binary, axis=1)
    active = row_ink >= max(5, int(w * 0.007))
    spans = []
    start = None
    for y in range(h + 1):
        is_active = y < h and bool(active[y])
        if is_active and start is None:
            start = y
        if not is_active and start is not None:
            if y - start >= 5:
                spans.append([start, y])
            start = None
    merged = []
    # Small gaps may be inside letters; merge them, but avoid merging whole paragraphs.
    gap_limit = max(5, min(12, h // 130))
    for start, end in spans:
        if merged and start - merged[-1][1] <= gap_limit:
            merged[-1][1] = end
        else:
            merged.append([start, end])
    crops = []
    for top, bottom in merged:
        if bottom - top > h * 0.20:  # stamp/table/background can make an enormous false crop
            continue
        top = max(0, top - 8)
        bottom = min(h, bottom + 8)
        row_pixels = binary[top:bottom]
        columns = np.flatnonzero(np.any(row_pixels > 0, axis=0))
        if len(columns) < 12:
            continue
        left = max(0, int(columns[0]) - 15)
        right = min(w, int(columns[-1]) + 16)
        if right - left >= 35:
            crops.append(image.crop((left, top, right, bottom)))
        if len(crops) == 35:
            break
    return crops


@lru_cache(maxsize=2)
def load_trocr(mode="trocr"):
    """Load at most once per process; optionally prefer a local trained checkpoint."""
    from transformers import TrOCRProcessor, VisionEncoderDecoderModel
    import torch
    local = Path(__file__).resolve().parents[1] / "models" / "rxvision-trocr"
    if mode == "trocr-trained":
        if not (local / "config.json").is_file():
            raise RuntimeError("No trained checkpoint. Annotate lines and run training first.")
        model_name = str(local)
    else:
        model_name = "microsoft/trocr-base-handwritten"
    processor = TrOCRProcessor.from_pretrained(model_name)
    model = VisionEncoderDecoderModel.from_pretrained(model_name)
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    model.to(device)
    model.eval()
    return processor, model, device


VISION_MODEL = os.getenv("RX_VISION_MODEL", "qwen2.5vl:7b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
VISION_PROMPT = (
    "This is a photo of a handwritten medical prescription. Transcribe all handwriting and printed text exactly as "
    "it appears, top to bottom, one line of the page per line of output. Follow the page's own layout; do NOT add "
    "section headings that are not written on the page. Keep every drug name, number, dose and symbol as written "
    "(e.g. '1-0-1', '50', 'BD'). If a word is unreadable write [illegible]; if you are unsure write your best "
    "reading followed by (?). Do not correct spelling, explain, or add anything. Output plain text only."
)

VISION_MAX_SIDE = 2000


def _prepare_for_vision(image: Image.Image) -> Image.Image:
    """Flatten uneven lighting and sharpen faint ink; upscale small photos."""
    import numpy as np
    from PIL import ImageFilter
    gray = ImageOps.grayscale(image)
    longest = max(gray.size)
    if longest < VISION_MAX_SIDE:
        scale = VISION_MAX_SIDE / longest
        gray = gray.resize((round(gray.width * scale), round(gray.height * scale)), Image.LANCZOS)
    elif longest > VISION_MAX_SIDE:
        gray.thumbnail((VISION_MAX_SIDE, VISION_MAX_SIDE), Image.LANCZOS)
    arr = np.asarray(gray, dtype="float32")
    background = np.asarray(gray.filter(ImageFilter.GaussianBlur(max(gray.size) // 40)), dtype="float32")
    flat = np.clip(arr / np.maximum(background, 1.0) * 235.0, 0, 255).astype("uint8")
    out = ImageOps.autocontrast(Image.fromarray(flat), cutoff=1)
    out = out.filter(ImageFilter.UnsharpMask(radius=2, percent=120, threshold=3))
    return out.convert("RGB")


def _vision_transcribe(image: Image.Image) -> str:
    from backend import gemini_client
    if gemini_client.enabled():
        color = image.copy()
        color.thumbnail((2000, 2000), Image.LANCZOS)
        buf = io.BytesIO()
        color.convert("RGB").save(buf, format="JPEG", quality=92)
        return gemini_client.generate(VISION_PROMPT, image_jpeg=buf.getvalue(), max_tokens=1500)
    import base64
    import requests
    image = _prepare_for_vision(image)
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=90)
    try:
        r = requests.post(f"{OLLAMA_URL}/api/chat", timeout=200, json={
            "model": VISION_MODEL, "stream": False, "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1024, "repeat_penalty": 1.1},
            "messages": [{"role": "user", "content": VISION_PROMPT,
                          "images": [base64.b64encode(buf.getvalue()).decode()]}]})
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach Ollama. Make sure it is running.") from exc
    if r.status_code == 404:
        raise RuntimeError(f"Vision model not installed. Run: ollama pull {VISION_MODEL}")
    if not r.ok:
        raise RuntimeError(f"Ollama vision request failed ({r.status_code}).")
    return (r.json().get("message", {}).get("content") or "").strip()


def transcribe(data: bytes, suffix: str, mode: str = "tesseract") -> dict:
    if mode not in {"tesseract", "trocr", "trocr-trained", "vision"}:
        raise ValueError("Unsupported OCR mode")
    images = _images(data, suffix)
    pages = []
    line_count = 0
    warnings = []
    if mode == "vision":
        for image in images:
            pages.append(_vision_transcribe(image))
    elif mode in {"trocr", "trocr-trained"}:
        try:
            import torch
            processor, model, device = load_trocr(mode)
        except Exception as exc:
            raise RuntimeError("Could not load TrOCR. Install requirements-prescription.txt and allow the model download.") from exc
        for image in images:
            crops = _trocr_lines(_preprocess(image))
            line_count += len(crops)
            if not crops:
                warnings.append("No usable handwriting line crops detected on one page.")
                pages.append("")
                continue
            lines = []
            for crop in crops:
                pixels = processor(images=crop, return_tensors="pt").pixel_values.to(device)
                with torch.inference_mode():
                    ids = model.generate(pixels, max_new_tokens=80, num_beams=1)
                recognized = processor.batch_decode(ids, skip_special_tokens=True)[0].strip()
                if recognized:
                    lines.append(recognized)
            pages.append("\n".join(lines))
    else:
        try:
            import pytesseract
            for image in images:
                pages.append(pytesseract.image_to_string(_preprocess(image), config="--psm 6"))
        except Exception as exc:
            raise RuntimeError("Tesseract OCR failed. Verify that Tesseract is installed and accessible.") from exc
    text = "\n\n".join(page.strip() for page in pages if page.strip())
    if not text:
        warnings.append("No readable text was found. Retake the photo or obtain a pharmacist's transcription.")
    return {
        "text": text,
        "pages": len(images),
        "ocr_engine": mode,
        "line_crops_processed": line_count if mode in {"trocr", "trocr-trained"} else None,
        "status": "tentative_text" if text else "no_readable_text",
        "diagnostics": warnings,
        "warning": "Unverified OCR. Do not use it to identify, take, or dispense medication; confirm the original with a pharmacist or prescriber.",
    }
