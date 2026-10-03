"""Gemini-written SmartDiet menus with a hard local safety check on allergens and diet type."""
from __future__ import annotations

import json
import re

from backend import gemini_client

MEALS = ("breakfast", "lunch", "snack", "dinner")

ALLERGEN_WORDS = {
    "dairy": ["milk", "cheese", "butter", "ghee", "paneer", "yogurt", "yoghurt", "curd", "cream", "whey", "dahi", "lassi", "raita", "khoa", "kefir", "custard", "ice cream"],
    "eggs": ["egg", "omelet", "omelette", "mayonnaise", "mayo", "meringue"],
    "fish": ["fish", "salmon", "tuna", "cod", "anchovy", "anchovies", "sardine", "mackerel", "hilsa", "pomfret", "rohu", "tilapia", "trout", "bass", "sea bream"],
    "shellfish": ["shrimp", "prawn", "crab", "lobster", "clam", "mussel", "oyster", "squid", "scallop", "calamari", "octopus"],
    "peanuts": ["peanut", "groundnut"],
    "tree nuts": ["almond", "walnut", "cashew", "pistachio", "hazelnut", "pecan", "macadamia", "brazil nut", "pine nut", "chestnut", "marzipan"],
    "soy": ["soy", "soya", "tofu", "tempeh", "edamame", "miso", "natto"],
    "wheat": ["wheat", "roti", "chapati", "chapatti", "bread", "pasta", "noodle", "flour", "semolina", "suji", "rava", "couscous", "bulgur", "naan", "paratha", "atta", "pita", "tortilla", "dumpling", "cracker", "seitan", "farro", "barley", "ramen", "udon"],
    "sesame": ["sesame", "tahini", "gingelly"],
}
MEAT_WORDS = ["chicken", "mutton", "lamb", "beef", "pork", "bacon", "ham", "meat", "turkey", "duck", "goat", "keema", "gelatin", "sausage", "veal", "venison"]
VEGAN_EXTRA = ["honey"] + ALLERGEN_WORDS["dairy"] + ALLERGEN_WORDS["eggs"]
LOWER = lambda s: f" {re.sub(r'[^a-z ]', ' ', str(s).lower())} "


def _hits(text: str, words: list[str]) -> list[str]:
    return [w for w in words if re.search(rf"\b{re.escape(w.strip())}(?:s|es)?\b", text)]


def violations(menu: list[dict], allergies: set[str], preference: str) -> list[str]:
    problems = []
    forbidden: dict[str, list[str]] = {a: ALLERGEN_WORDS[a] for a in allergies}
    if preference in ("vegetarian", "vegan"):
        forbidden["meat"] = MEAT_WORDS + ALLERGEN_WORDS["fish"] + ALLERGEN_WORDS["shellfish"]
        forbidden["egg"] = ALLERGEN_WORDS["eggs"]
    if preference == "vegan":
        forbidden["animal product"] = VEGAN_EXTRA
    for day in menu:
        for meal, item in day["meals"].items():
            text = LOWER(item["name"] + " " + " ".join(item["ingredients"]))
            for label, words in forbidden.items():
                found = _hits(text, words)
                if found:
                    problems.append(f"Day {day['day']} {meal} contains {label} ({found[0].strip()})")
    return problems


def _prompt(cuisine, preference, goal, days, allergies, feedback=""):
    goal_text = ("low sodium, DASH-style eating for high blood pressure: little added salt, plenty of vegetables, fruit, whole grains, legumes, "
                 "no pickles, papad, processed or cured foods" if goal == "high_blood_pressure" else "general balanced eating")
    return (
        f"Create a {days}-day meal plan for a patient. Cuisine: {cuisine}. Diet: {preference}. Goal: {goal_text}. "
        f"Allergies to avoid completely, including hidden ingredients: {', '.join(sorted(allergies)) or 'none'}. "
        "Each day has breakfast, lunch, snack and dinner. Use authentic, realistic home-style dishes of this cuisine. "
        "Vary the dishes: do not repeat a dish within the plan. For every dish give its full ingredient list in English, "
        "including oils, sauces, breads and garnishes. Do not include calories, sodium amounts, portions or health claims. "
        "Reply with JSON only in this shape: "
        '{"days":[{"day":1,"meals":{"breakfast":{"name":"...","ingredients":["..."]},"lunch":{...},"snack":{...},"dinner":{...}}}]}. '
        f"Exactly {days} days numbered 1 to {days}. {feedback}"
    )


def _parse(raw: str, days: int) -> list[dict]:
    data = json.loads(raw)
    out = []
    for i, d in enumerate(data["days"][:days], 1):
        meals = {}
        for meal in MEALS:
            item = d["meals"][meal]
            name = str(item["name"]).strip()[:120]
            ingredients = [str(x).strip()[:60] for x in item.get("ingredients", []) if str(x).strip()][:25]
            if not name or not ingredients:
                raise ValueError("missing name or ingredients")
            meals[meal] = {"name": name, "ingredients": ingredients}
        out.append({"day": i, "meals": meals})
    if len(out) != days:
        raise ValueError("wrong number of days")
    return out


def generate_menu(cuisine: str, preference: str, goal: str, days: int, allergies: set[str]) -> list[dict]:
    """Return a checked menu or raise RuntimeError (caller falls back to the curated catalogue)."""
    feedback = ""
    for attempt in range(2):
        raw = gemini_client.generate(_prompt(cuisine, preference, goal, days, allergies, feedback), json_mode=True, max_tokens=5000)
        try:
            menu = _parse(raw, days)
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            feedback = "Your last answer was not valid in the required JSON shape. Follow the shape exactly."
            continue
        problems = violations(menu, allergies, preference)
        if not problems:
            return menu
        feedback = "Your last answer broke the rules: " + "; ".join(problems[:6]) + ". Replace those dishes."
    raise RuntimeError("The AI menu did not pass the allergy and diet safety check.")

