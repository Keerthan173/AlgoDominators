from typing import Any

from fastapi import APIRouter, Depends, HTTPException  # type: ignore
from pydantic import BaseModel  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.agents.question_architect_agent import build_question_plan  # type: ignore
from backend.db import get_db_session  # type: ignore
from backend.models.entities import Candidate, Interview, Question  # type: ignore
from backend.services.config_service import get_company_config  # type: ignore
from backend.services.json_utils import as_dict  # type: ignore

router = APIRouter(prefix="/api", tags=["questions"])


class QuestionGenerateRequest(BaseModel):
    candidate_id: int
    role: str
    duration_minutes: int
    company_requirements_json: Any | None = None
    interview_id: int | None = None


@router.post("/questions/generate")
async def generate_interview_questions(
    payload: QuestionGenerateRequest,
    session: AsyncSession = Depends(get_db_session),
):
    candidate_result = await session.execute(select(Candidate).where(Candidate.id == payload.candidate_id))
    candidate = candidate_result.scalars().first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    profile = as_dict(candidate.profile)
    if profile.get("screening_decision") == "reject":
        raise HTTPException(status_code=400, detail="Candidate rejected during screening")
    resume_analysis = profile.get("resume_analysis_json", {})
    evidence_summary = as_dict(profile.get("evidence_summary", {}))

    company_requirements = payload.company_requirements_json
    if company_requirements is None:
        company_requirements = await get_company_config(session)

    question_plan = await build_question_plan(
        resume_analysis=resume_analysis,
        role=payload.role,
        duration_minutes=payload.duration_minutes,
        company_requirements=company_requirements,
        evidence_summary=evidence_summary,
    )

    interview = None
    if payload.interview_id:
        interview_result = await session.execute(select(Interview).where(Interview.id == payload.interview_id))
        interview = interview_result.scalars().first()
    if not interview:
        screening_result = await session.execute(
            select(Interview)
            .where(Interview.candidate_id == payload.candidate_id)
            .where(Interview.status == "screening")
            .order_by(Interview.id.desc())
        )
        interview = screening_result.scalars().first()
    if not interview:
        interview = Interview(
            name=f"{payload.role} interview",
            candidate_id=payload.candidate_id,
            status="screening",
            details={
                "role": payload.role,
                "duration_minutes": payload.duration_minutes,
                "company_requirements_json": company_requirements,
                "question_plan_json": question_plan,
                "evidence_summary": evidence_summary,
                "questions": [],
                "current_index": 0,
                "transcript": [],
                "evaluations": [],
                "skills_covered": [],
            },
        )
        session.add(interview)
        await session.flush()

    question_items = [question_plan.get("opening_question", "")]
    question_items.extend(question_plan.get("scenario_questions", []))
    question_items.append(question_plan.get("closing_question", ""))
    question_items = [item for item in question_items if item]

    created_questions: list[dict[str, Any]] = []
    for idx, text in enumerate(question_items):
        question = Question(
            interview_id=interview.id,
            name=f"Q{idx + 1}",
            text=text,
            meta={"source": "question_plan"},
        )
        session.add(question)
        await session.flush()
        created_questions.append({"id": question.id, "text": text})

    details = as_dict(interview.details)
    details.update(
        {
            "role": payload.role,
            "duration_minutes": payload.duration_minutes,
            "company_requirements_json": company_requirements,
            "question_plan_json": question_plan,
            "evidence_summary": evidence_summary,
            "questions": created_questions,
            "current_index": 0,
            "question_sequences": question_plan.get("question_sequences", []),
        }
    )
    interview.details = details
    interview.status = "pending"
    await session.commit()
    await session.refresh(interview)

    return {
        "interview_id": interview.id,
        "question_plan_json": question_plan,
        "evidence_summary": evidence_summary,
        "questions": created_questions,
    }


@router.get("/interview/{interview_id}/questions")
async def get_interview_questions(interview_id: int, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(select(Question).where(Question.interview_id == interview_id).order_by(Question.id.asc()))
    rows = result.scalars().all()
    return {"questions": [{"id": row.id, "text": row.text, "meta": row.meta} for row in rows]}
