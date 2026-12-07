"""Safety-first lookup. Exact, explicitly user-confirmed names only.

This is a small educational catalogue, NOT a complete drug database or a
medication reconciliation service. Never silently correct OCR drug names.
"""
from typing import Optional
import re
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


def verified_information(name: str, user_confirmed: bool) -> dict:
    if not user_confirmed:
        return {"status": "requires_manual_confirmation", "message": "Confirm the medicine name with a pharmacist or prescriber before viewing drug-specific information."}
    key = normalize(name)
    if not key or not re.fullmatch(r"[a-z][a-z\s-]{1,79}", key):
        return {"status": "invalid_name", "message": "Enter a complete generic medicine name. Do not guess from uncertain handwriting."}
    if key not in MEDICINES:
        return {"status": "not_in_reference_catalogue", "name": name.strip(), "message": "No locally reviewed medicine information available. Verify the name and consult a pharmacist.", "search_url": "https://medlineplus.gov/druginformation.html"}
    return {"status": "educational_information", "medicine": MEDICINES[key], "warning": "This identifies common uses, not why this medicine was prescribed to this patient. Dose and schedule must be verified independently."}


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
