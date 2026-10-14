"""Deterministic, source-grounded prototype comprehension questions.

No model judges the patient's answer. Questions focus on transcribing
reported measurements, not on diagnosis or treatment. Patient data is never
written to disk. This is educational research software.
"""
import hashlib
import re
from decimal import Decimal, InvalidOperation

CONCEPTS = {
    "HbA1c": ("What does HbA1c generally measure?", ["Average blood sugar over about 2–3 months", "Blood pressure right now", "The number of white blood cells"], 0, "HbA1c reflects average blood glucose over approximately 2–3 months; one result alone is not a diagnosis."),
    "Glucose": ("What does a blood glucose test measure?", ["How fast the heart beats", "The amount of sugar in blood at the time of testing", "Red blood cell size"], 1, "A glucose blood test measures blood sugar at the time of collection. Interpretation depends on the test conditions and the reported range."),
    "Triglycerides": ("What are triglycerides?", ["A type of fat measured in blood", "A type of white blood cell", "A kidney filtration measurement"], 0, "Triglycerides are fats found in the blood; the number must be interpreted in context."),
    "Hemoglobin": ("What does hemoglobin help carry?", ["Cholesterol", "Oxygen", "Blood glucose"], 1, "Hemoglobin is a protein in red blood cells that carries oxygen."),
}

TEST_PATTERNS = [
    ("HbA1c", r"(?:hemoglobin\s*a1c|hba1c|a1c)"),
    ("Glucose", r"(?:fasting\s+)?glucose"),
    ("Triglycerides", r"triglycerides?"),
    ("Hemoglobin", r"hemoglobin(?!\s*a1c)"),
    ("Hematocrit", r"hematocrit"),
    ("Potassium", r"potassium"),
    ("Sodium", r"sodium"),
    ("Total cholesterol", r"(?:total\s+)?cholesterol"),
    ("LDL cholesterol", r"ldl(?:\s+cholesterol)?"),
    ("HDL cholesterol", r"hdl(?:\s+cholesterol)?"),
]
UNIT = r"(?:mg/dL|g/dL|mmol/L|mEq/L|%|g/L|ng/mL|mIU/L|U/L|10\^3/uL|x10\^3/uL)"


def find_results(text: str) -> list[dict]:
    """Read only clear name: value [unit] lines; ambiguous lines are skipped."""
    found = []
    seen = set()
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 220:
            continue
        for name, pat in TEST_PATTERNS:
            if name in seen:
                continue
            # Avoid matching 'Cholesterol' inside LDL/HDL test names.
            if name == 'Total cholesterol' and re.search(r'\b(?:ldl|hdl)\b', line, re.I):
                continue
            m = re.search(rf"\b(?:{pat})\b\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*({UNIT})(?=\s|$|[,;])", line, re.I)
            if not m:
                # '%' at end does not have a trailing word boundary.
                m = re.search(rf"\b(?:{pat})\b\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*({UNIT})(?=\s|$|[,;])", line, re.I)
            if not m:
                continue
            value, unit = m.group(1), m.group(2)
            try:
                if Decimal(value) < 0:
                    continue
            except InvalidOperation:
                continue
            found.append({"test": name, "value": value, "unit": unit})
            seen.add(name)
    return found[:5]


def build_quiz(text: str) -> list[dict]:
    results = find_results(text)
    quiz = []
    for i, result in enumerate(results):
        value, unit = result['value'], result['unit']
        try:
            val = Decimal(value)
            step = Decimal('0.1') if '.' in value else Decimal('1')
            alternatives = [str(val + step), str(val + 2 * step)]
            if val - step > 0:
                alternatives.append(str(val - step))
        except InvalidOperation:
            continue
        values = [value]
        for option in alternatives:
            if option != value and option not in values:
                values.append(option)
            if len(values) == 3:
                break
        if len(values) < 3:
            continue
        # Stable ordering from the report; no random state or persistence.
        shift = int(hashlib.sha256((result['test'] + value).encode()).hexdigest()[:2], 16) % 3
        values = values[shift:] + values[:shift]
        choices = [f"{v} {unit}" for v in values]
        correct = choices.index(f"{value} {unit}")
        quiz.append({
            'id': i,
            'question': f"According to your uploaded report, what value is shown for {result['test']}?",
            'choices': choices,
            '_correct_index': correct,
            '_explanation': f"The extracted text shows {result['test']}: {value} {unit}. Verify this against the original document; OCR may be wrong.",
        })
    # Concept questions check understanding, not just reading numbers.
    # Each answer/explanation is defined in code and should be medically reviewed
    # before use in a clinical setting.
    for result in results[:2]:
        concept = CONCEPTS.get(result['test'])
        if not concept:
            continue
        question, choices, correct_index, explanation = concept
        quiz.append({
            'id': len(quiz),
            'question': question,
            'choices': choices,
            '_correct_index': correct_index,
            '_explanation': explanation,
        })
    return quiz


def public_quiz(text: str) -> list[dict]:
    return [{k: v for k, v in q.items() if not k.startswith('_')} for q in build_quiz(text)]


def check_answer(text: str, question_id: int, choice_index: int) -> dict:
    quiz = build_quiz(text)
    if question_id < 0 or question_id >= len(quiz):
        raise ValueError('Question not found for this report')
    question = quiz[question_id]
    if choice_index not in range(len(question['choices'])):
        raise ValueError('Invalid answer selection')
    return {
        'correct': choice_index == question['_correct_index'],
        'feedback': ('Correct. ' if choice_index == question['_correct_index'] else 'Not quite. ') + question['_explanation'],
    }

