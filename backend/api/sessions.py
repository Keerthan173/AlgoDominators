import asyncio
from datetime import datetime, timezone
import re
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect  # type: ignore
from pydantic import BaseModel  # type: ignore
from sqlalchemy import select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.agents.depth_prober_agent import generate_depth_probe  # type: ignore
from backend.agents.evaluator_agent import evaluate_candidate_answer  # type: ignore
from backend.agents.orchestrator_agent import orchestrate_next_move  # type: ignore
from backend.agents.resume_agent import analyze_resume  # type: ignore
from backend.agents.session_analyst_agent import analyze_session  # type: ignore
from backend.agents.voice_confidence_agent import analyze_voice_confidence  # type: ignore
from backend.db import get_db_session  # type: ignore
from backend.models.entities import Answer, Candidate, Interview, SessionReport  # type: ignore
from backend.services.config_service import get_company_config  # type: ignore
from backend.services.evidence_service import build_evidence_summary  # type: ignore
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


def _extract_evidence_inputs(candidate_profile: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    evidence_inputs = as_dict(candidate_profile.get("evidence_inputs", {}))
    github_username = str(evidence_inputs.get("github_username") or candidate_profile.get("github_username") or "").strip()
    leetcode_stats = as_dict(evidence_inputs.get("leetcode_stats", candidate_profile.get("leetcode_stats", {})))
    return github_username, leetcode_stats


def _to_claim_text(raw: str) -> str:
    text = str(raw or "").strip()
    text = re.sub(r"^Probe:\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"â€”.*$", "", text).strip()
    text = re.sub(r"-.*$", "", text).strip()
    return text or "Core technical claim"


def _find_matching_evaluation(
    claim: str,
    transcript: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    claim_lower = claim.lower()
    for idx, pair in enumerate(transcript):
        question = str(pair.get("question", "")).lower()
        if claim_lower and claim_lower in question and idx < len(evaluations) and isinstance(evaluations[idx], dict):
            return evaluations[idx]
    for item in evaluations:
        if isinstance(item, dict):
            return item
    return {}


def _impact_level_for_claim(
    has_suspicious: bool,
    score: float,
    deep: bool,
    buzz: bool,
    has_contradiction: bool,
) -> str:
    if has_suspicious and (has_contradiction or buzz or score <= 4):
        return "critical_missing"
    if has_suspicious or buzz or score < 6 or not deep:
        return "moderate_concern"
    return "minor_observation"


def _impact_narrative(
    impact_level: str,
    claim: str,
    evidence_sentence: str,
    interview_sentence: str,
    idx: int,
) -> str:
    critical_templates = [
        f'On "{claim}", the profile carries a meaningful risk. {evidence_sentence} {interview_sentence} This materially lowered trust in the claim.',
        f'"{claim}" stands out as a major credibility gap. {evidence_sentence} {interview_sentence} The mismatch was too large to ignore.',
    ]
    moderate_templates = [
        f'"{claim}" showed mixed credibility. {evidence_sentence} {interview_sentence} This introduced caution rather than a full rejection.',
        f'For "{claim}", the signal quality was uneven. {evidence_sentence} {interview_sentence} Confidence moved down moderately.',
    ]
    minor_templates = [
        f'"{claim}" appears mostly believable. {evidence_sentence} {interview_sentence} This was a positive authenticity signal.',
        f'For "{claim}", the evidence and explanation were reasonably aligned. {evidence_sentence} {interview_sentence} Credibility improved slightly.',
    ]
    template_bank = {
        "critical_missing": critical_templates,
        "moderate_concern": moderate_templates,
        "minor_observation": minor_templates,
    }
    choices = template_bank.get(impact_level, minor_templates)
    return choices[idx % len(choices)]


def _build_pattern_observed(
    events: list[dict[str, str]],
    evidence_summary: dict[str, Any],
) -> str:
    if not events:
        return "Across the interview, there were not enough verification events to draw a strong authenticity pattern."

    critical = sum(1 for event in events if event.get("impact_level") == "critical_missing")
    moderate = sum(1 for event in events if event.get("impact_level") == "moderate_concern")
    minor = sum(1 for event in events if event.get("impact_level") == "minor_observation")
    confidence = str(evidence_summary.get("confidence_level", "low")).lower()

    if critical >= 2:
        return (
            "Pattern Observed: multiple core claims lacked matching proof and interview depth did not close those gaps. "
            "The overall profile showed recurring authenticity concerns rather than isolated misses."
        )
    if critical == 1 or moderate >= 2:
        return (
            "Pattern Observed: the candidate showed real capability in some areas, but claim reliability was inconsistent "
            "across evidence and explanation quality."
        )
    if minor >= 2 and confidence in {"medium", "high"}:
        return (
            "Pattern Observed: external evidence and interview depth were generally aligned across key claims, "
            "with only minor uncertainty at the edges."
        )
    return (
        "Pattern Observed: signal quality was mixed, with partial verification and partially convincing technical explanations."
    )


def _build_hiring_verdict_explanation(
    hire_signal: str,
    pattern_observed: str,
    events: list[dict[str, str]],
) -> list[str]:
    critical = sum(1 for event in events if event.get("impact_level") == "critical_missing")
    moderate = sum(1 for event in events if event.get("impact_level") == "moderate_concern")
    positive = sum(1 for event in events if event.get("impact_level") == "minor_observation")

    signal = str(hire_signal or "lean_no")
    opening_map = {
        "strong_yes": "Hiring Verdict Explanation: We see consistent authenticity across claims, evidence, and interview explanations.",
        "yes": "Hiring Verdict Explanation: The profile is credible enough to move forward with confidence.",
        "lean_yes": "Hiring Verdict Explanation: The candidate is directionally credible, with a few areas that need follow-up.",
        "lean_no": "Hiring Verdict Explanation: Reliability concerns outweighed the verified strengths in this round.",
        "no": "Hiring Verdict Explanation: The decision is based on unresolved credibility gaps across core claims.",
    }
    opening = opening_map.get(signal, opening_map["lean_no"])

    middle = (
        f"We observed {critical} critical gaps, {moderate} moderate concerns, and {positive} mostly validated claim signals."
    )
    pattern_sentence = pattern_observed.replace("Pattern Observed: ", "")

    closing_map = {
        "strong_yes": "Recommendation: proceed while using onboarding to accelerate team-specific context.",
        "yes": "Recommendation: proceed to the next stage with normal reference checks.",
        "lean_yes": "Recommendation: continue process, but verify the top one or two risk claims in the next round.",
        "lean_no": "Recommendation: pause progression unless additional proof resolves the flagged claim mismatches.",
        "no": "Recommendation: do not move forward until substantial contradictory signals are resolved.",
    }
    closing = closing_map.get(signal, closing_map["lean_no"])

    return [opening, middle, pattern_sentence, closing]


def _build_ai_reasoning_trace(
    resume_analysis: dict[str, Any],
    evidence_summary: dict[str, Any],
    transcript: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> dict[str, Any]:
    verified = [str(item).strip() for item in as_list(evidence_summary.get("verified_strengths", [])) if str(item).strip()]
    suspicious = [str(item).strip() for item in as_list(evidence_summary.get("suspicious_claims", [])) if str(item).strip()]
    claimed_sources = [
        *as_list(resume_analysis.get("skill_evidence_map", [])),
        *as_list(resume_analysis.get("genuine_strengths", [])),
        *as_list(resume_analysis.get("attack_vectors", [])),
    ]

    claims: list[str] = []
    for item in claimed_sources:
        claim = _to_claim_text(str(item))
        if claim and claim.lower() not in {c.lower() for c in claims}:
            claims.append(claim)
        if len(claims) >= 4:
            break

    if not claims:
        claims = ["General backend execution ability"]

    events: list[dict[str, str]] = []
    trace_lines: list[str] = []
    for claim in claims[:4]:
        claim_lower = claim.lower()
        has_verified = any(claim_lower in item.lower() for item in verified)
        has_suspicious = any(claim_lower in item.lower() for item in suspicious)

        if has_suspicious:
            evidence_sentence = "No matching external proof was found in coding activity."
        elif has_verified:
            evidence_sentence = "External coding evidence supports this claim."
        elif verified:
            evidence_sentence = "Some external proof exists, but direct mapping to this claim is limited."
        else:
            evidence_sentence = "No external coding evidence was provided for direct verification."

        eval_item = _find_matching_evaluation(claim, transcript, evaluations)
        score = float(eval_item.get("score", 0) or 0)
        deep = str(eval_item.get("understanding_level", "")).lower() == "deep"
        buzz = bool(eval_item.get("buzzword_heavy"))
        feedback = str(eval_item.get("feedback", "")).strip()
        has_contradiction = "contradict" in feedback.lower() or "inconsistent" in feedback.lower()

        if has_contradiction:
            interview_sentence = "During probing, the explanation conflicted with other parts of the discussion."
        elif deep and score >= 7 and not buzz:
            interview_sentence = "Candidate explained implementation details and trade-offs clearly."
        elif buzz or score <= 4:
            interview_sentence = "Candidate explanation stayed vague and relied on buzzwords."
        else:
            interview_sentence = "Candidate showed partial clarity but missed deeper implementation depth."

        impact_level = _impact_level_for_claim(
            has_suspicious=has_suspicious,
            score=score,
            deep=deep,
            buzz=buzz,
            has_contradiction=has_contradiction,
        )
        impact_map = {
            "critical_missing": "Credibility decreased significantly.",
            "moderate_concern": "Credibility decreased moderately.",
            "minor_observation": "Credibility increased slightly.",
        }
        impact_sentence = impact_map.get(impact_level, "Credibility changed slightly.")
        narrative = _impact_narrative(
            impact_level=impact_level,
            claim=claim,
            evidence_sentence=evidence_sentence,
            interview_sentence=interview_sentence,
            idx=len(events),
        )

        event = {
            "claim": claim,
            "evidence": evidence_sentence,
            "interview": interview_sentence,
            "impact": impact_sentence,
            "impact_level": impact_level,
            "narrative": narrative,
        }
        events.append(event)
        trace_lines.append(
            f'Claim: "{claim}" | Evidence: {evidence_sentence} | Interview: {interview_sentence} | Impact: {impact_sentence}'
        )

    pattern_observed = _build_pattern_observed(events, evidence_summary)

    return {
        "ai_reasoning_events": events,
        "ai_reasoning_trace": trace_lines,
        "pattern_observed": pattern_observed,
    }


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
    github_username, leetcode_stats = _extract_evidence_inputs(candidate_profile)
    resume_text = str(candidate.resume_text or "")
    evidence_summary = await build_evidence_summary(
        resume_text=resume_text,
        github_username=github_username,
        leetcode_stats=leetcode_stats,
    )
    refreshed_resume_analysis = await analyze_resume(
        resume_text=resume_text,
        role=payload.role,
        company_requirements_json=company_requirements,
        evidence_summary=evidence_summary,
    )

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
    details["resume_analysis_json"] = refreshed_resume_analysis
    details["evidence_summary"] = evidence_summary
    details["evidence_inputs"] = {
        "github_username": github_username,
        "leetcode_stats": leetcode_stats,
    }
    details["evidence_recomputed_at"] = datetime.now(timezone.utc).isoformat()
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

    candidate_profile.update(
        {
            "role": payload.role,
            "resume_analysis_json": refreshed_resume_analysis,
            "evidence_inputs": {
                "github_username": github_username,
                "leetcode_stats": leetcode_stats,
            },
            "evidence_summary": evidence_summary,
            "evidence_verified": bool(evidence_summary.get("provided")),
            "evidence_recomputed_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    candidate.profile = candidate_profile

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
        evidence_summary=as_dict(details.get("evidence_summary", {})),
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
        evidence_summary=as_dict(details.get("evidence_summary", {})),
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
        "evidence_summary": as_dict(details.get("evidence_summary", {})),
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
    evidence_summary = as_dict(details.get("evidence_summary", {}))

    return {
        "interview_id": interview.id,
        "status": interview.status,
        "current_index": current_index,
        "current_question": current_question,
        "skills_covered": details.get("skills_covered", []),
        "evidence_summary": evidence_summary,
        "evidence_verified": bool(evidence_summary.get("provided")),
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
        resume_analysis=as_dict(details.get("resume_analysis_json", {})),
        evidence_summary=as_dict(details.get("evidence_summary", {})),
    )
    credibility_score = int(session_report.get("credibility_score", 0) or 0)
    session_report["resume_fit_score"] = int(max(0, min(100, credibility_score)))
    session_report["resume_fit_interpretation"] = (
        "Likely inflated resume"
        if credibility_score <= 40
        else "Partially reliable"
        if credibility_score <= 70
        else "Highly credible candidate"
    )
    reasoning_payload = _build_ai_reasoning_trace(
        resume_analysis=as_dict(details.get("resume_analysis_json", {})),
        evidence_summary=as_dict(details.get("evidence_summary", {})),
        transcript=as_list(details.get("transcript", [])),
        evaluations=as_list(details.get("evaluations", [])),
    )
    session_report.update(reasoning_payload)
    session_report["hiring_verdict_explanation"] = _build_hiring_verdict_explanation(
        hire_signal=str(session_report.get("hire_signal", "lean_no")),
        pattern_observed=str(session_report.get("pattern_observed", "")),
        events=as_list(session_report.get("ai_reasoning_events", [])),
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
