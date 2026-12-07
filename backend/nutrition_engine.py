"""MediVista SmartDiet: conservative, offline, educational menu generator.

No model-generated nutrition claims; neither sodium quantities nor calories are estimated.
Patient-identifying data are not persisted by this module.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

CATALOG = Path(__file__).resolve().parent.parent / 'data' / 'nutrition' / 'cuisine_recipes.json'
SUPPORTED = ('Indian', 'American', 'Mexican', 'Mediterranean', 'Chinese', 'Italian', 'Middle Eastern', 'Japanese')
ALLERGENS = ('dairy', 'eggs', 'fish', 'shellfish', 'peanuts', 'tree nuts', 'soy', 'wheat', 'sesame')


def catalog() -> dict[str, Any]:
    with CATALOG.open(encoding='utf-8') as fh:
        return json.load(fh)


def report_flags(text: str) -> dict[str, Any]:
    """Extract limited explicit flags only, without attempting diagnoses."""
    text = (text or '')[:14000]
    findings = []
    matches = re.findall(r'\b(?:BP|blood pressure)\s*[:=]?\s*(\d{2,3})\s*/\s*(\d{2,3})\b', text, flags=re.I)
    if matches:
        sys_bp, dia_bp = map(int, matches[0])
        if 60 <= sys_bp <= 250 and 30 <= dia_bp <= 150:
            findings.append(f'BP reading found in text: {sys_bp}/{dia_bp} mmHg. This is not a diagnosis.')
    if re.search(r'\b(?:hypertension|high blood pressure)\b', text, flags=re.I):
        findings.append('The report mentions hypertension/high blood pressure; confirm its context with a clinician.')
    return {'findings': findings, 'has_bp_mention': bool(findings)}


def _pick(candidates: list[dict], allergens: set[str], day_index: int) -> dict | None:
    allowed = [c for c in candidates if not set(c.get('allergens', [])).intersection(allergens)]
    if not allowed:
        return None
    return allowed[day_index % len(allowed)]


def make_plan(payload: dict[str, Any]) -> dict[str, Any]:
    cuisine = payload.get('cuisine', 'Indian')
    preference = payload.get('preference', 'vegetarian')
    goal = payload.get('goal', 'high_blood_pressure')
    days = int(payload.get('days', 7))
    raw_allergies = payload.get('allergies', []) or []
    allergies = {str(x).strip().lower() for x in raw_allergies}
    if cuisine not in SUPPORTED:
        raise ValueError('Choose one of the available cuisines.')
    if preference not in ('vegetarian', 'nonvegetarian', 'vegan'):
        raise ValueError('Choose vegetarian, nonvegetarian or vegan.')
    if goal not in ('high_blood_pressure', 'balanced'):
        raise ValueError('This prototype supports high blood pressure or general balanced eating only.')
    if not 1 <= days <= 7:
        raise ValueError('Choose 1 to 7 days.')
    if not allergies.issubset(ALLERGENS):
        raise ValueError('Allergies contain unsupported entries. Please select from the list.')
    health = report_flags(payload.get('report_text', ''))
    safety = []
    if health['findings']:
        safety.extend(health['findings'])
    safety.append('Educational meal examples only; no calorie, portion, sodium, or nutrient totals have been verified.')
    safety.append('For blood-pressure support, use little added salt, favor unprocessed foods, and check package labels.')
    if payload.get('fluid_restriction'):
        safety.append('Fluid restriction reported: follow the specific clinician-prescribed beverage target; do not use a generic water goal.')
    labels = {'kidney_disease': 'Kidney disease', 'heart_failure': 'Heart failure', 'high_potassium': 'High blood potassium',
              'fluid_restriction': 'Fluid restriction', 'complex_medications': 'Medicines needing special review, or unsure'}
    triggered = [label for key, label in labels.items() if payload.get(key)]
    clinician_review = bool(triggered)
    if clinician_review:
        safety.insert(0, 'Plan paused because these safety answers are ticked: ' + ', '.join(triggered) + '. Untick them if they do not apply to you.')
        return {
            'status': 'requires_clinician_review', 'cuisine': cuisine, 'days': [],
            'safety': safety + [
                'A condition or medication concern needs individualized diet review. No automated meal plan was generated.',
                'Potassium-rich foods and salt substitutes may be unsuitable for some kidney conditions or medications.'
            ],
            'hydration': hydration(payload), 'report': health,
            'sources': ['https://www.nhlbi.nih.gov/health/dash-eating-plan', 'https://www.kidney.org/kidney-topics/potassium-your-ckd-diet'],
        }
    ai_note = None
    from backend import gemini_client
    if gemini_client.enabled():
        from backend.nutrition_gemini import generate_menu
        try:
            menu = generate_menu(cuisine, preference, goal, days, allergies)
            safety.append('This menu was written by an AI model (Google Gemini) from your selections. It is checked automatically for your allergens and diet type, but ingredient lists can still be wrong. Dishes have no verified nutrient values.')
            if allergies:
                safety.append('Allergen checks use ingredient text only. Check actual ingredients, labels, substitutions and cross-contact before eating.')
            safety.append('Portions depend on medical history and energy needs; use a registered dietitian for personal targets.')
            return {
                'status': 'sample_plan', 'source': 'gemini', 'cuisine': cuisine, 'preference': preference, 'goal': goal,
                'days': [{'day': d['day'], 'meals': {m: i['name'] for m, i in d['meals'].items()},
                          'ingredients': {m: i['ingredients'] for m, i in d['meals'].items()}} for d in menu],
                'safety': safety, 'hydration': hydration(payload), 'report': health,
                'sources': ['https://www.nhlbi.nih.gov/health/dash-eating-plan', 'https://www.nhlbi.nih.gov/health/dash/living-with-dash'],
            }
        except RuntimeError as exc:
            ai_note = f'AI menu unavailable ({exc}) A curated example menu is shown instead.'
    if ai_note:
        safety.append(ai_note)
    recipes = catalog()[cuisine][preference]
    meal_days = []
    for day in range(days):
        meals = {}
        for meal in ('breakfast', 'lunch', 'snack', 'dinner'):
            dish = _pick(recipes[meal], allergies, day)
            if dish is None:
                return {
                    'status': 'no_safe_recipe', 'cuisine': cuisine, 'days': [],
                    'safety': safety + [f'No verified allergen-compatible {meal} option is available. Do not substitute without reviewing ingredients.'],
                    'hydration': hydration(payload), 'report': health,
                    'sources': ['https://www.nhlbi.nih.gov/health/dash-eating-plan'],
                }
            meals[meal] = dish['name']
        meal_days.append({'day': day + 1, 'meals': meals})
    if allergies:
        safety.append('Allergen filters use recipe metadata only. Check actual ingredients, labels, substitutions and cross-contact before eating.')
    safety.append('Portions depend on medical history and energy needs; use a registered dietitian for personal targets.')
    return {
        'status': 'sample_plan', 'cuisine': cuisine, 'preference': preference, 'goal': goal,
        'days': meal_days, 'safety': safety, 'hydration': hydration(payload), 'report': health,
        'sources': ['https://www.nhlbi.nih.gov/health/dash-eating-plan', 'https://www.nhlbi.nih.gov/health/dash/living-with-dash'],
    }


def hydration(payload: dict[str, Any]) -> dict[str, Any]:
    target = payload.get('clinician_beverage_target_ml')
    glass = int(payload.get('glass_ml') or 200)
    if not 100 <= glass <= 500:
        raise ValueError('Glass size must be 100–500 mL.')
    if target is None or target == '':
        return {
            'message': 'No personalized water-glass number can be derived from this report. Hydration requirements depend on health conditions, medicines, activity, and clinician instructions.',
            'glasses': None,
        }
    target = int(target)
    if not 100 <= target <= 6000:
        raise ValueError('Clinician-provided beverage target must be 100–6000 mL for this calculator.')
    return {
        'message': 'Arithmetic conversion of the clinician-provided BEVERAGE target only; not an independently recommended amount.',
        'glasses': round(target / glass, 1), 'target_ml': target, 'glass_ml': glass,
    }
