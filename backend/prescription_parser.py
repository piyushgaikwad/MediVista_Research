"""Extract unverified prescription text hints, NOT verified medication identities.

Exact dictionary matches are display candidates only. No edit-distance correction of
medicine names: look-alike drugs make typo guessing unsafe.
"""
import re
from backend.medicine_verifier import MEDICINES

STRENGTH = re.compile(r"(?<![A-Za-z0-9])\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units?)(?![A-Za-z])", re.I)
DURATION = re.compile(r"\b(?:for\s+|x\s*)?\d+\s*(?:days?|weeks?|months?)\b", re.I)
FREQUENCY = re.compile(r"\b(?:once\s+daily|twice\s+daily|three\s+times\s+(?:a\s+)?day|daily|bid|tid|od)\b", re.I)


def review_transcription(text: str) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()][:60]
    hints = []
    candidates = set()
    for line in lines:
        normalized = line.casefold()
        names = []
        for key, medicine in MEDICINES.items():
            # Boundaries must work for exact generic names; no speculative fuzzy match.
            pattern = r"(?<![a-z])" + re.escape(key.casefold()) + r"(?![a-z])"
            if re.search(pattern, normalized):
                names.append(medicine["name"])
                candidates.add(medicine["name"])
        hints.append({
            "original_line": line,
            "possible_medicine_names": sorted(set(names)),
            "possible_strengths": STRENGTH.findall(line),
            "possible_frequency": FREQUENCY.findall(line),
            "possible_duration": DURATION.findall(line),
            "status": "unverified_ocr",
        })
    return {
        "lines": hints,
        "candidate_medicine_names": sorted(candidates),
        "status": "possible_matches_only" if candidates else "no_exact_catalogue_matches",
        "warning": "OCR candidates are unverified and limited to the local reference catalogue. Never infer drug identity or dosing from OCR.",
    }

