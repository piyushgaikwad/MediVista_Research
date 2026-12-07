"""ExplainBack: educational comprehension questions, no medical diagnosis."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.explainback_engine import public_quiz, check_answer

router = APIRouter(tags=['ExplainBack'])


class QuizRequest(BaseModel):
    text: str = Field(min_length=1, max_length=14000)


class CheckRequest(QuizRequest):
    question_id: int = Field(ge=0)
    choice_index: int = Field(ge=0)


@router.post('/explainback/quiz')
def quiz(req: QuizRequest):
    questions = public_quiz(req.text)
    return {
        'questions': questions,
        'notice': 'Educational text-recognition check only; verify all OCR values against the original report.',
    }


@router.post('/explainback/check')
def check(req: CheckRequest):
    try:
        return check_answer(req.text, req.question_id, req.choice_index)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
