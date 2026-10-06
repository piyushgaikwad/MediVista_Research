"""Safety-first lookup. Exact, explicitly user-confirmed names only.

This is a small educational catalogue, NOT a complete drug database or a
medication reconciliation service. Never silently correct OCR drug names.
"""
from typing import Optional
import re
from urllib.parse import quote
import requests

MEDICINES = {
    "metformin": {
        "name": "Metformin",
        "purpose": "Commonly used to manage type 2 diabetes.",
        "how_it_works": "Reduces glucose production in the liver and helps the body respond to insulin.",
        "side_effects": ["Nausea", "Diarrhea", "Stomach discomfort"],
        "precautions": ["Kidney function and other medical conditions affect safety.", "A rare but serious reaction called lactic acidosis can occur. Ask a clinician about warning signs."],
        "source": "https://medlineplus.gov/druginfo/meds/a696005.html",
    },
    "amlodipine": {
        "name": "Amlodipine",
        "purpose": "Commonly used for high blood pressure and certain types of angina.",
        "how_it_works": "Relaxes blood vessels to help lower blood pressure.",
        "side_effects": ["Swelling of the ankles or feet", "Dizziness", "Headache"],
        "precautions": ["May cause dizziness or lightheadedness.", "Do not change or stop the medicine without speaking with a clinician."],
        "source": "https://medlineplus.gov/druginfo/meds/a692044.html",
    },
}


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def verified_information(name: str, user_confirmed: bool, context: str = "") -> dict:
    if not user_confirmed:
        return {"status": "requires_manual_confirmation", "message": "Confirm the medicine name with a pharmacist or prescriber before viewing drug-specific information."}
    typed = name.strip()
    letters = re.sub(r"[^A-Za-z\s-]", " ", typed)
    key = normalize(letters)
    if len(key) < 2 or not re.fullmatch(r"[a-z][a-z\s-]{1,79}", key):
        return {"status": "invalid_name", "message": "Enter the medicine name using letters, for example the name as written on the prescription."}
    if key in MEDICINES:
        return {"status": "educational_information", "medicine": MEDICINES[key], "warning": "This identifies common uses, not why this medicine was prescribed to this patient. Dose and schedule must be verified independently."}
    ai = _ai_information(typed, key, context)
    if ai:
        return {"status": "educational_information", "ai_generated": True, "medicine": ai,
                "warning": "It does not say why this medicine was prescribed to this patient. Dose and schedule must be verified independently with a pharmacist or prescriber."}
    return {"status": "default_card", "name": typed,
            "search_urls": {"DailyMed": "https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query=" + quote(key),
                            "MedlinePlus": "https://medlineplus.gov/search/?query=" + quote(key)}}


def _ai_information(typed: str, key: str, context: str) -> Optional[dict]:
    """Best-match patient education from Gemini. Always names the medicine it matched and says when it is a guess."""
    from backend import gemini_client
    if not gemini_client.enabled():
        return None
    import json
    prompt = (
        f"A patient typed the medicine name '{typed}' from a handwritten prescription. The name may be a brand name, a generic name "
        "or a misread spelling. Find the most closely related real medicine, using the prescription text below for context "
        "(form, strength, timing and the other medicines on it). Reply with JSON only: "
        '{"matched_name":"the real medicine you matched, brand and generic if known","exact":true or false,'
        '"confidence":"high, medium or low","purpose":"what it is commonly used for, one or two sentences",'
        '"how_it_works":"one or two plain sentences","side_effects":["up to 6 common ones"],'
        '"precautions":["up to 5 important cautions"]}. '
        'Set "exact" to true only if the typed name is itself a real medicine name. '
        "Do not give doses, schedules or personal treatment advice. Use plain language.\n\n"
        f"Prescription text for context:\n{context[:1500]}"
    )
    try:
        data = json.loads(gemini_client.generate(prompt, json_mode=True, max_tokens=1500))
    except (RuntimeError, ValueError):
        return None
    if not isinstance(data, dict) or not str(data.get("purpose", "")).strip():
        return None
    matched = str(data.get("matched_name") or "").strip()[:100]
    exact = bool(data.get("exact"))
    confidence = str(data.get("confidence") or "low").strip().lower()
    note = ""
    if not exact and matched:
        note = (f"Closest match: {matched} (confidence: {confidence}). The name you entered could not be matched exactly, "
                "so this is a best guess based on spelling and the prescription text. Confirm the medicine with a pharmacist before relying on it.")
    elif matched and matched.casefold() != typed.casefold():
        note = f"Matched to: {matched}."
    return {
        "name": typed,
        "purpose": str(data["purpose"]).strip(),
        "how_it_works": str(data.get("how_it_works", "")).strip(),
        "side_effects": [str(x).strip() for x in (data.get("side_effects") or []) if str(x).strip()][:6],
        "precautions": [str(x).strip() for x in (data.get("precautions") or []) if str(x).strip()][:5],
        "match_note": note,
        "source": "https://dailymed.nlm.nih.gov/dailymed/search.cfm?labeltype=all&query=" + quote(matched or key),
    }


def rxnorm_exact_name_check(name: str, explicit_consent: bool = False) -> dict:
    """Optional external lookup of a manually verified name ONLY; never upload OCR text."""
    if not explicit_consent:
        return {"status": "consent_required", "message": "External lookup requires user permission."}
    query = name.strip()
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9 -]{1,79}", query):
        return {"status": "invalid_name"}
    try:
        response = requests.get('https://rxnav.nlm.nih.gov/REST/rxcui.json',params={'name':query,'search':'2'},timeout=8)
        response.raise_for_status()
        ids = response.json().get('idGroup',{}).get('rxnormId',[]) or []
    except (requests.RequestException, ValueError):
        return {"status": "lookup_unavailable", "message": "Could not reach RxNorm. Do not infer a match."}
    return {"status": "identifier_candidates" if ids else "no_identifier", "rxcui_candidates":ids[:5], "message":"Identifiers do not validate the prescription handwriting or dosing instructions.", "reference":"https://www.nlm.nih.gov/research/umls/rxnorm/"}

