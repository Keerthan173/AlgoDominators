import asyncio
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect  # type: ignore
from pydantic import BaseModel  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.agents.depth_prober_agent import generate_depth_probe  # type: ignore
from backend.agents.evaluator_agent import evaluate_candidate_answer  # type: ignore
from backend.agents.orchestrator_agent import orchestrate_next_move  # type: ignore
from backend.agents.session_analyst_agent import analyze_session  # type: ignore
from backend.agents.voice_confidence_agent import analyze_voice_confidence  # type: ignore
from backend.db import get_db_session  # type: ignore
from backend.models.entities import Answer, Candidate, Interview, SessionReport  # type: ignore
from backend.services.config_service import get_company_config  # type: ignore
from backend.services.json_utils import as_dict, as_list  # type: ignore
from backend.services.ws_manager import ws_manager  # type: ignore

router = APIRouter(prefix="/api/interview", tags=["interview"])


class InterviewStartRequest(BaseModel):
    candidate_id: int
    role: str
    duration_minutes: int = 45
    interview_id: int | None = None


class InterviewAnswerRequest(BaseModel):
    question: str
    candidate_answer: str
    transcript_text: str | None = None


class InterviewNextRequest(BaseModel):
    decision: Literal["accept", "skip", "custom"]
    custom_question: str | None = None


class InterviewEndRequest(BaseModel):
    notes: str | None = None


async def _get_interview_or_404(interview_id: int, session: AsyncSession) -> Interview:
    result = await session.execute(select(Interview).where(Interview.id == interview_id))
    interview = result.scalars().first()
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    return interview


@router.post("/start")
async def interview_start(payload: InterviewStartRequest, session: AsyncSession = Depends(get_db_session)):
    candidate_result = await session.execute(select(Candidate).where(Candidate.id == payload.candidate_id))
    candidate = candidate_result.scalars().first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    candidate_profile = as_dict(candidate.profile)
    if candidate_profile.get("screening_decision") == "reject":
        raise HTTPException(status_code=400, detail="Candidate rejected during screening")

    company_requirements = await get_company_config(session)

    interview = None
    if payload.interview_id:
        selected_result = await session.execute(select(Interview).where(Interview.id == payload.interview_id))
        interview = selected_result.scalars().first()

    if not interview:
        pending_result = await session.execute(
            select(Interview)
            .where(Interview.candidate_id == payload.candidate_id)
            .where(Interview.status == "pending")
            .order_by(Interview.id.desc())
        )
        interview = pending_result.scalars().first()

    if not interview:
        interview = Interview(
            name=f"{payload.role} interview",
            candidate_id=payload.candidate_id,
            status="pending",
            details={
                "role": payload.role,
                "duration_minutes": payload.duration_minutes,
                "company_requirements_json": company_requirements,
                "questions": [],
                "current_index": 0,
                "transcript": [],
                "evaluations": [],
                "evaluation_json": [],
                "skills_covered": [],
                "latest_ai_update": {},
                "pending_follow_up": "",
                "orchestrator_decisions": [],
            },
        )
        session.add(interview)
        await session.flush()

    details = as_dict(interview.details)
    details["role"] = payload.role
    details["duration_minutes"] = payload.duration_minutes
    details["company_requirements_json"] = company_requirements
    details.setdefault("questions", [])
    details.setdefault("current_index", 0)
    details.setdefault("transcript", [])
    details.setdefault("evaluations", [])
    details.setdefault("evaluation_json", [])
    details.setdefault("skills_covered", [])
    details.setdefault("voice_signals", [])
    details.setdefault("latest_ai_update", {})
    details.setdefault("pending_follow_up", "")
    details.setdefault("orchestrator_decisions", [])
    details["started_at"] = datetime.now(timezone.utc).isoformat()
    interview.details = details
    interview.status = "active"

    await session.commit()
    await session.refresh(interview)

    return {"interview_id": interview.id, "status": interview.status}


@router.post("/{interview_id}/answer")
async def interview_answer(
    interview_id: int,
    payload: InterviewAnswerRequest,
    session: AsyncSession = Depends(get_db_session),
):
    interview = await _get_interview_or_404(interview_id, session)
    if interview.status != "active":
        raise HTTPException(status_code=400, detail="Interview is not active")

    details = as_dict(interview.details)
    company_requirements = details.get("company_requirements_json")
    if not isinstance(company_requirements, dict):
        company_requirements = await get_company_config(session)

    transcript_text = payload.transcript_text or payload.candidate_answer
    evaluator_task = evaluate_candidate_answer(
        question=payload.question,
        candidate_answer=payload.candidate_answer,
        company_requirements_json=company_requirements,
    )
    voice_task = analyze_voice_confidence(transcript_text)

    eval_out, voice_out = await asyncio.gather(evaluator_task, voice_task)
    evaluation_result = eval_out
    voice_confidence = voice_out

    follow_up = {"follow_up_question": ""}
    if evaluation_result.get("next_action") in {"probe", "stress_test"}:
        follow_up = await generate_depth_probe(payload.question, payload.candidate_answer)

    started_at = details.get("started_at")
    elapsed = 0
    if isinstance(started_at, str):
        try:
            elapsed = int((datetime.now(timezone.utc) - datetime.fromisoformat(started_at)).total_seconds() / 60)
        except ValueError:
            elapsed = 0

    skills_covered = details.get("skills_covered", [])
    if not isinstance(skills_covered, list):
        skills_covered = []
    if payload.question not in skills_covered:
        skills_covered.append(payload.question)

    must_have = company_requirements.get("must_have_skills", []) if isinstance(company_requirements, dict) else []
    remaining_skills = [item for item in must_have if item not in skills_covered]

    next_move = await orchestrate_next_move(
        evaluation_result=evaluation_result,
        voice_confidence=voice_confidence,
        follow_up=follow_up,
        time_elapsed_minutes=elapsed,
        skills_covered=skills_covered,
        remaining_skills=remaining_skills,
        company_requirements=company_requirements,
    )

    answer_row = Answer(
        interview_id=interview.id,
        name="candidate_answer",
        text=payload.candidate_answer,
        meta={
            "question": payload.question,
            "evaluation": evaluation_result,
            "voice_confidence": voice_confidence,
            "follow_up": follow_up,
            "next_move": next_move,
        },
    )
    session.add(answer_row)

    transcript = as_list(details.get("transcript", []))
    transcript.append({"question": payload.question, "answer": payload.candidate_answer})

    evaluations = as_list(details.get("evaluations", []))
    evaluations.append(evaluation_result)

    evaluation_json = as_list(details.get("evaluation_json", []))
    evaluation_json.append(evaluation_result)

    voice_signals = as_list(details.get("voice_signals", []))
    voice_signals.append(voice_confidence)

    orchestrator_decisions = as_list(details.get("orchestrator_decisions", []))
    orchestrator_decisions.append(next_move)

    skill_coverage_percent = int((len(skills_covered) / max(len(must_have), 1)) * 100)
    average_score = 0
    if evaluations:
        numeric_scores = [item.get("score", 0) for item in evaluations if isinstance(item, dict)]
        if numeric_scores:
            average_score = round(sum(numeric_scores) / len(numeric_scores), 2)

    session_health = "stable"
    if average_score >= 7.5 and skill_coverage_percent >= 60:
        session_health = "strong"
    elif average_score < 4.5:
        session_health = "risky"

    ai_update = {
        "type": "ai_update",
        "evaluation": evaluation_result,
        "follow_up": follow_up,
        "next_move": next_move,
        "scores": {
            "latest": evaluation_result.get("score", 0),
            "average": average_score,
            "coverage_percent": skill_coverage_percent,
        },
        "voice_confidence": voice_confidence,
        "skills": {
            "covered": skills_covered,
            "remaining": remaining_skills,
        },
        "session_health": session_health,
        "interview_state": interview.status,
    }

    details.update(
        {
            "transcript": transcript,
            "evaluations": evaluations,
            "evaluation_json": evaluation_json,
            "skills_covered": skills_covered,
            "voice_signals": voice_signals,
            "latest_ai_update": ai_update,
            "pending_follow_up": follow_up.get("follow_up_question", ""),
            "orchestrator_decisions": orchestrator_decisions,
        }
    )
    interview.details = details

    await session.commit()
    await ws_manager.broadcast(interview.id, ai_update)

    return ai_update


@router.post("/{interview_id}/next")
async def interview_next(
    interview_id: int,
    payload: InterviewNextRequest,
    session: AsyncSession = Depends(get_db_session),
):
    interview = await _get_interview_or_404(interview_id, session)
    if interview.status != "active":
        raise HTTPException(status_code=400, detail="Interview is not active")

    details = as_dict(interview.details)
    questions = as_list(details.get("questions", []))

    current_index = int(details.get("current_index", 0))
    pending_follow_up = str(details.get("pending_follow_up", "")).strip()

    if payload.decision == "accept" and pending_follow_up:
        questions.insert(current_index + 1, {"id": None, "text": pending_follow_up, "meta": {"source": "probe"}})
    elif payload.decision == "custom":
        if not payload.custom_question:
            raise HTTPException(status_code=400, detail="custom_question is required")
        questions.insert(current_index + 1, {"id": None, "text": payload.custom_question, "meta": {"source": "custom"}})

    latest_update = as_dict(details.get("latest_ai_update", {}))
    latest_move = as_dict(latest_update.get("next_move", {})).get("next_move")
    if latest_move == "close_interview":
        interview.status = "completed"
        details.update({"questions": questions, "pending_follow_up": ""})
        interview.details = details
        await session.commit()
        await ws_manager.broadcast(
            interview.id,
            {
                "type": "interview_completed",
                "reason": "Orchestrator decided to close interview",
                "interview_state": "completed",
            },
        )
        return {"status": interview.status, "next_question": None}

    current_index += 1
    if current_index >= len(questions):
        interview.status = "completed"
        details.update({"questions": questions, "current_index": max(len(questions) - 1, 0), "pending_follow_up": ""})
        interview.details = details
        await session.commit()
        await ws_manager.broadcast(
            interview.id,
            {
                "type": "interview_completed",
                "reason": "Question plan completed",
                "interview_state": "completed",
            },
        )
        return {"status": interview.status, "next_question": None}

    next_question = questions[current_index]
    details.update({"questions": questions, "current_index": current_index, "pending_follow_up": ""})
    interview.details = details
    await session.commit()

    return {"status": interview.status, "next_question": next_question}


@router.get("/{interview_id}/status")
async def interview_status(interview_id: int, session: AsyncSession = Depends(get_db_session)):
    interview = await _get_interview_or_404(interview_id, session)
    details = as_dict(interview.details)
    questions = details.get("questions", [])
    current_index = int(details.get("current_index", 0))
    current_question = questions[current_index] if isinstance(questions, list) and questions and current_index < len(questions) else None

    return {
        "interview_id": interview.id,
        "status": interview.status,
        "current_index": current_index,
        "current_question": current_question,
        "skills_covered": details.get("skills_covered", []),
    }


@router.post("/{interview_id}/end")
async def interview_end(
    interview_id: int,
    payload: InterviewEndRequest,
    session: AsyncSession = Depends(get_db_session),
):
    interview = await _get_interview_or_404(interview_id, session)
    details = as_dict(interview.details)

    session_report = await analyze_session(
        transcript=details.get("transcript", []),
        evaluations=details.get("evaluations", []),
        voice_signals=details.get("voice_signals", []),
        company_requirements=details.get("company_requirements_json", {}),
    )

    report_row = SessionReport(
        interview_id=interview.id,
        candidate_id=interview.candidate_id,
        report_json=session_report,
    )
    session.add(report_row)

    interview.status = "completed"
    details["ended_at"] = datetime.now(timezone.utc).isoformat()
    if payload.notes:
        details["end_notes"] = payload.notes
    details["final_report_json"] = session_report
    interview.details = details
    await session.commit()

    await ws_manager.broadcast(
        interview.id,
        {
            "type": "interview_completed",
            "interview_state": "completed",
            "final_report": session_report,
        },
    )

    return {"status": interview.status, "session_report_json": session_report}


@router.get("/{interview_id}/report")
async def interview_report(interview_id: int, session: AsyncSession = Depends(get_db_session)):
    result = await session.execute(
        select(SessionReport).where(SessionReport.interview_id == interview_id).order_by(SessionReport.id.desc())
    )
    report = result.scalars().first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")

    return report.report_json or {}


live_router = APIRouter(tags=["live"])


@live_router.websocket("/interviews/{interview_id}/live")
async def interview_live_socket(websocket: WebSocket, interview_id: int):
    await ws_manager.connect(interview_id, websocket)
    try:
        while True:
            message = await websocket.receive_text()
            if message.lower() == "ping":
                await websocket.send_json({"type": "pong", "interview_id": interview_id})
    except WebSocketDisconnect:
        ws_manager.disconnect(interview_id, websocket)
