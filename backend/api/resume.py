from typing import Any
from io import BytesIO
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile  # type: ignore
from pypdf import PdfReader
from pydantic import BaseModel  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.agents.resume_agent import analyze_resume  # type: ignore
from backend.db import get_db_session  # type: ignore
from backend.models.entities import Candidate, Interview  # type: ignore
from backend.services.config_service import get_company_config  # type: ignore
from backend.services.json_utils import as_dict  # type: ignore

router = APIRouter(prefix="/api", tags=["resume"])


class ResumeUploadRequest(BaseModel):
    name: str
    email: str
    resume_text: str
    role: str = "Backend Engineer"


class ResumeAnalyzeRequest(BaseModel):
    candidate_id: int
    resume_text: str
    role: str
    company_requirements_json: Any | None = None


def _resolve_threshold_for_role(company_requirements: dict[str, Any], requested_role: str) -> tuple[int, bool]:
    base_threshold = int(company_requirements.get("evaluation_weights", {}).get("resume_threshold", 5))
    configured_role = str(company_requirements.get("role_title") or "").strip().lower()
    current_role = str(requested_role or "").strip().lower()

    role_mismatch = bool(configured_role and current_role and configured_role != current_role)
    if role_mismatch:
        return 0, True

    return base_threshold, False


def _extract_text_from_pdf_bytes(content: bytes) -> str:
    if not content:
        return ""
    try:
        reader = PdfReader(BytesIO(content))
        parts: list[str] = []
        for page in reader.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                parts.append(page_text.strip())
        return "\n\n".join(parts).strip()
    except Exception:
        return ""


def _score_from_agent_output(analysis: dict[str, Any]) -> int:
    return min(10, len(analysis.get("genuine_strengths", [])) + len(analysis.get("skill_evidence_map", [])))


def _score_from_resume_text(resume_text: str, company_requirements: dict[str, Any]) -> int:
    lower_resume = (resume_text or "").lower()
    must_have = [str(item).strip() for item in company_requirements.get("must_have_skills", []) if str(item).strip()]

    matched = 0
    for skill in must_have:
        tokens = re.findall(r"[a-zA-Z0-9_+#.-]+", skill.lower())
        if tokens and any(token in lower_resume for token in tokens):
            matched += 1

    base = 2
    if must_have:
        base += int((matched / len(must_have)) * 6)

    if re.search(r"\b\d+(?:\.\d+)?\s*(%|ms|s|x|k|m|users|qps|req/s)\b", lower_resume):
        base += 2

    return max(0, min(10, base))


def _compute_resume_score(resume_text: str, analysis: dict[str, Any], company_requirements: dict[str, Any]) -> int:
    return max(_score_from_agent_output(analysis), _score_from_resume_text(resume_text, company_requirements))


@router.post("/resume/upload")
async def resume_upload(payload: ResumeUploadRequest, session: AsyncSession = Depends(get_db_session)):
    company_requirements = await get_company_config(session)
    resume_analysis = await analyze_resume(
        resume_text=payload.resume_text,
        role=payload.role,
        company_requirements_json=company_requirements,
    )

    score = _compute_resume_score(payload.resume_text, resume_analysis, company_requirements)
    threshold, role_mismatch = _resolve_threshold_for_role(company_requirements, payload.role)
    screening_decision = "continue" if score >= threshold else "reject"

    candidate = Candidate(
        name=payload.name,
        email=payload.email,
        resume_text=payload.resume_text,
        profile={
            "uploaded": True,
            "role": payload.role,
            "resume_analysis_json": resume_analysis,
            "resume_score": score,
            "role_mismatch_with_company_config": role_mismatch,
            "screening_decision": screening_decision,
        },
    )
    session.add(candidate)
    await session.flush()

    screening_interview = Interview(
        name=f"{payload.role} screening",
        candidate_id=candidate.id,
        status="screening",
        details={
            "role": payload.role,
            "company_requirements_json": company_requirements,
            "resume_analysis_json": resume_analysis,
            "screening_decision": screening_decision,
            "questions": [],
            "current_index": 0,
            "transcript": [],
            "evaluations": [],
            "skills_covered": [],
            "orchestrator_decisions": [],
        },
    )
    session.add(screening_interview)

    await session.commit()
    await session.refresh(candidate)
    return {
        "candidate_id": candidate.id,
        "screening_decision": screening_decision,
        "resume_score": score,
        "role_mismatch_with_company_config": role_mismatch,
        "resume_analysis_json": resume_analysis,
    }


@router.post("/resume/upload-pdf")
async def resume_upload_pdf(
    name: str = Form(...),
    email: str = Form(...),
    role: str = Form("Backend Engineer"),
    resume_file: UploadFile = File(...),
    session: AsyncSession = Depends(get_db_session),
):
    if resume_file.content_type not in {"application/pdf", "application/octet-stream"}:
        raise HTTPException(status_code=400, detail="Only PDF resume files are supported")

    content = await resume_file.read()
    resume_text = _extract_text_from_pdf_bytes(content)
    if not resume_text:
        raise HTTPException(status_code=400, detail="Could not extract text from PDF. Try a text-based PDF.")

    payload = ResumeUploadRequest(name=name, email=email, resume_text=resume_text, role=role)
    uploaded = await resume_upload(payload=payload, session=session)
    uploaded["resume_text"] = resume_text
    uploaded["source"] = "pdf"
    return uploaded


@router.post("/resume/analyze")
async def resume_analyze(payload: ResumeAnalyzeRequest, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(select(Candidate).where(Candidate.id == payload.candidate_id))
    candidate = result.scalars().first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    company_requirements = payload.company_requirements_json
    if company_requirements is None:
        company_requirements = await get_company_config(session)

    resume_text = payload.resume_text or candidate.resume_text or ""
    analysis = await analyze_resume(
        resume_text=resume_text,
        role=payload.role,
        company_requirements_json=company_requirements,
    )

    score = _compute_resume_score(resume_text, analysis, company_requirements)
    threshold, role_mismatch = _resolve_threshold_for_role(company_requirements, payload.role)
    screening_decision = "continue" if score >= threshold else "reject"

    existing_profile = as_dict(candidate.profile)
    existing_profile.update(
        {
            "role": payload.role,
            "resume_analysis_json": analysis,
            "resume_score": score,
            "role_mismatch_with_company_config": role_mismatch,
            "screening_decision": screening_decision,
        }
    )
    candidate.resume_text = resume_text
    candidate.profile = existing_profile

    interview_result = await session.execute(
        select(Interview)
        .where(Interview.candidate_id == candidate.id)
        .order_by(Interview.id.desc())
    )
    interview = interview_result.scalars().first()
    if interview:
        details = as_dict(interview.details)
        details.update(
            {
                "role": payload.role,
                "company_requirements_json": company_requirements,
                "resume_analysis_json": analysis,
                "screening_decision": screening_decision,
            }
        )
        interview.details = details
        interview.status = "screening"

    await session.commit()

    return {
        "candidate_id": candidate.id,
        "resume_analysis_json": analysis,
        "screening_decision": screening_decision,
        "resume_score": score,
        "role_mismatch_with_company_config": role_mismatch,
    }


@router.get("/candidate/{candidate_id}")
async def candidate_details(candidate_id: int, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(select(Candidate).where(Candidate.id == candidate_id))
    candidate = result.scalars().first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")

    return {
        "id": candidate.id,
        "name": candidate.name,
        "email": candidate.email,
        "profile": candidate.profile,
        "created_at": candidate.created_at,
    }