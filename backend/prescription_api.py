"""Backwards-compatible RxVision API: tentative OCR, human-confirmed drug education."""
from pathlib import Path
from fastapi import APIRouter, HTTPException, File, UploadFile
from pydantic import BaseModel, Field
from backend.prescription_ocr import transcribe
from backend.prescription_parser import review_transcription
from backend.medicine_verifier import verified_information, rxnorm_exact_name_check

router = APIRouter(prefix="/prescription", tags=["RxVision"])
MAX_BYTES = 6 * 1024 * 1024
LANGUAGES = {"English", "Hindi", "Marathi", "Spanish", "French", "Arabic", "German", "Tamil", "Telugu", "Gujarati"}


class VerifyRequest(BaseModel):
    medicine_name: str = Field(min_length=1, max_length=100)
    confirmed_with_pharmacist_or_prescriber: bool = False
    context: str = Field(default="", max_length=1500)


class TranslateRequest(VerifyRequest):
    language: str = Field(default="English", max_length=32)


class RxNormRequest(BaseModel):
    medicine_name: str = Field(min_length=1, max_length=100)
    consent_external_lookup: bool = False


@router.post("/extract")
async def extract_prescription(file: UploadFile = File(...), mode: str = "tesseract"):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".pdf"}:
        raise HTTPException(400, "Upload PNG, JPG, JPEG or PDF")
    if mode not in {"tesseract", "trocr", "trocr-trained", "vision"}:
        raise HTTPException(400, "Unsupported OCR mode")
    data = await file.read(MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "Empty upload")
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Prescription exceeds 6 MB")
    try:
        result = transcribe(data, suffix, mode)
        result["review"] = review_transcription(result.get("text", ""))
        return result
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except (ValueError, OSError) as exc:
        raise HTTPException(422, f"Could not read uploaded prescription: {exc}") from exc
    except Exception as exc:
        # Do not leak internals to end users; backend logs retain details.
        import logging
        logging.getLogger(__name__).exception("Unexpected prescription extraction error")
        raise HTTPException(500, "Prescription extraction failed. Check backend logs.") from exc


@router.post("/verify")
def verify_medicine(req: VerifyRequest):
    return verified_information(req.medicine_name, req.confirmed_with_pharmacist_or_prescriber, req.context)


@router.post("/translate")
def translate_medicine(req: TranslateRequest):
    if req.language not in LANGUAGES:
        raise HTTPException(400, "Unsupported language")
    info = verified_information(req.medicine_name, req.confirmed_with_pharmacist_or_prescriber)
    if info.get("status") != "educational_information":
        raise HTTPException(400, "An externally confirmed name and reviewed medicine entry are required")
    med = info["medicine"]
    facts = (
        f"Medicine: {med['name']}\nCommon use: {med['purpose']}\n"
        f"How it works: {med['how_it_works']}\n"
        f"Common side effects: {', '.join(med['side_effects'])}\n"
        f"Precautions: {' '.join(med['precautions'])}"
    )
    if req.language == "English":
        return {"language": "English", "explanation": facts, "source": med["source"], "warning": "Educational information only; not patient-specific."}
    from backend.local_llm import generate
    system = (
        f"Translate the supplied educational medicine facts into clear {req.language}. "
        "Do not introduce facts, doses, schedules, new warnings, or treatment advice. "
        "Do not guess the patient's diagnosis. Preserve medicine names exactly."
    )
    try:
        explanation = generate(system, facts)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    return {"language": req.language, "explanation": explanation, "source": med["source"],
            "warning": "Machine translation is unverified. Confirm details in the source and with a pharmacist."}


class SummarizeRequest(BaseModel):
    text: str = Field(min_length=1, max_length=6000)
    language: str = Field(default="English", max_length=32)


def _clean(value) -> str:
    return str(value or "").replace("?", "").strip()


_UNKNOWN = {"", "unclear", "unknown", "n/a", "na", "none", "null", "not clear", "not sure"}


def _meaning_or_fallback(meaning: str, name: str, dose: str) -> str:
    """Never leave the meaning cell blank: describe the form and timing from what is written."""
    if meaning.casefold().strip(" .") not in _UNKNOWN:
        return meaning
    lowered = name.casefold().replace(".", " ").split()
    form = next((label for key, label in (("inj", "Injection"), ("t", "Tablet"), ("tab", "Tablet"), ("cap", "Capsule"),
                                          ("syp", "Syrup"), ("syr", "Syrup"), ("oint", "Ointment"), ("drops", "Drops"))
                 if key in lowered), "Medicine")
    return f"{form}, {dose}" if dose else f"{form} as prescribed"


@router.post("/summarize")
def summarize_transcription(req: SummarizeRequest):
    """Turn an unverified OCR transcription into a medicine table plus plan/follow-up points."""
    if req.language not in LANGUAGES:
        raise HTTPException(400, "Unsupported language")
    import json
    from backend.local_llm import generate
    from backend.prescription_ocr import VISION_MODEL
    system = (
        "You organise an OCR transcription of a handwritten prescription for a patient. "
        f"Write explanations in {req.language}. Reply with JSON only, in this shape: "
        '{"medicines":[{"medicine":"as written","meaning":"what it most likely is and what it is for","dose":"dose and timing as written"}],'
        '"plan":["short point"],"followup":["short point"]}. '
        "medicines: only tablets, injections, syrups and similar items to take or receive. Keep the medicine name as written. "
        "Expand abbreviations (BD = twice daily, TDS = three times daily, OD = once daily, T. = tablet, Inj = injection, D2-D4 = days 2 to 4). "
        "meaning: for any medicine name you recognise, including brand names, give the generic name (if different) and what it is used for, in one short phrase, e.g. 'Amphotericin B, an antifungal medicine'. "
        "Always give your best reading of what the medicine is and what it is used for. Never write 'Unclear', 'Unknown' or 'N/A' and never leave it empty. "
        "medicine holds only the name; put strengths and numbers in dose. A number right after a medicine name is its strength (e.g. 'Ondan 4' means 4 mg), never a count of tablets. Copy the dose as written and only expand frequency abbreviations. "
        "plan: treatment plan items and advice. followup: tests, review dates and next-visit instructions, with dates written out. "
        "Use only what is in the text. Never invent doses, dates or medicines. Do not use question marks anywhere."
    )
    try:
        from backend import gemini_client
        if gemini_client.enabled():
            raw = gemini_client.generate(system + "\n\nPrescription text:\n" + req.text, json_mode=True, max_tokens=1500)
        else:
            raw = generate(system, req.text, max_tokens=900, fmt="json", model=VISION_MODEL)
        data = json.loads(raw)
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(502, "The AI returned an unreadable answer. Try again.") from exc
    if not isinstance(data, dict):
        raise HTTPException(502, "The AI returned an unreadable answer. Try again.")
    meds = []
    for m in data.get("medicines") or []:
        if not isinstance(m, dict) or not _clean(m.get("medicine")):
            continue
        name, dose = _clean(m.get("medicine")), _clean(m.get("dose"))
        meds.append({"medicine": name, "meaning": _meaning_or_fallback(_clean(m.get("meaning")), name, dose), "dose": dose})
    return {"language": req.language, "medicines": meds,
            "plan": [_clean(x) for x in data.get("plan") or [] if _clean(x)],
            "followup": [_clean(x) for x in data.get("followup") or [] if _clean(x)]}


@router.post("/rxnorm-lookup")
def rxnorm_lookup(req: RxNormRequest):
    return rxnorm_exact_name_check(req.medicine_name, req.consent_external_lookup)


@router.get("/status")
def status():
    from backend import gemini_client
    return {"status": "available", "provider": "gemini" if gemini_client.enabled() else "ollama",
            "ocr_default": "tesseract", "ocr_optional": "trocr",
            "drug_info": "small locally reviewed catalogue, external confirmation required",
            "clinical_status": "research-only educational prototype"}

