from fastapi import APIRouter  # type: ignore
from pydantic import BaseModel  # type: ignore

from backend.agents.evaluator_agent import evaluate_candidate_answer  # type: ignore

router = APIRouter(tags=["evaluation"])


class EvaluateRequest(BaseModel):
    question: str
    candidate_answer: str
    company_requirements_json: dict | None = None


@router.post("/evaluate")
async def evaluate_answer(payload: EvaluateRequest):
    return await evaluate_candidate_answer(
        question=payload.question,
        candidate_answer=payload.candidate_answer,
        company_requirements_json=payload.company_requirements_json,
    )


class LegacyEvaluateRequest(BaseModel):
    question: str
    answer: str


@router.post("/api/evaluate")
async def evaluate_answer_legacy(payload: LegacyEvaluateRequest):
    result = await evaluate_candidate_answer(
        question=payload.question,
        candidate_answer=payload.answer,
    )
    return {"evaluation": result.get("feedback", ""), "score": result.get("score", 0)}