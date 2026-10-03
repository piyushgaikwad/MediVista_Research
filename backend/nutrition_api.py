"""FastAPI route extensions for the SmartDiet research prototype."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.nutrition_engine import SUPPORTED, ALLERGENS, make_plan

router = APIRouter(prefix='/smartdiet', tags=['SmartDiet'])


class PlanRequest(BaseModel):
    cuisine: str = 'Indian'
    preference: str = 'vegetarian'
    goal: str = 'high_blood_pressure'
    days: int = Field(default=7, ge=1, le=7)
    allergies: list[str] = Field(default_factory=list, max_length=9)
    report_text: str = Field(default='', max_length=14000)
    kidney_disease: bool = False
    heart_failure: bool = False
    high_potassium: bool = False
    fluid_restriction: bool = False
    complex_medications: bool = False
    clinician_beverage_target_ml: int | None = None
    glass_ml: int = 200


@router.get('/options')
def options():
    from backend import gemini_client
    return {'cuisines': SUPPORTED, 'preferences': ['vegetarian', 'nonvegetarian', 'vegan'], 'allergens': ALLERGENS,
            'provider': 'gemini' if gemini_client.enabled() else 'catalogue'}


@router.post('/plan')
def plan(request: PlanRequest):
    try:
        return make_plan(request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

