from fastapi import APIRouter  # type: ignore
from pydantic import BaseModel  # type: ignore

from backend.agents.report_agent import generate_interview_report  # type: ignore

router = APIRouter(prefix="/interview", tags=["report"])


class InterviewReportRequest(BaseModel):
    all_questions: list[str]
    all_answers: list[str]
    scores: list[float]


@router.post("/report")
async def create_interview_report(payload: InterviewReportRequest):
    report = await generate_interview_report(
        all_questions=payload.all_questions,
        all_answers=payload.all_answers,
        scores=payload.scores,
    )
    return report