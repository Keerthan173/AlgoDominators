import json
from typing import Any

from backend.agents.schemas import OrchestratorSchema  # type: ignore
from backend.services.groq_service import fast_call  # type: ignore


async def orchestrate_next_move(
    evaluation_result: dict[str, Any],
    voice_confidence: dict[str, Any],
    follow_up: dict[str, Any],
    time_elapsed_minutes: int,
    skills_covered: list[str],
    remaining_skills: list[str],
    company_requirements: dict[str, Any],
    evidence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    evidence_summary = evidence_summary or {}
    prompt = (
        "You are OrchestratorAgent for a live technical interview copilot. "
        "Decide exactly one next_move from: follow_up, stress_test, next_question, close_interview. "
        "If suspicious claims exist in evidence, prefer follow_up/stress_test until confidence improves. "
        "Return JSON only with keys next_move and reason.\n\n"
        f"Evaluation result: {json.dumps(evaluation_result, ensure_ascii=False)}\n"
        f"Voice confidence: {json.dumps(voice_confidence, ensure_ascii=False)}\n"
        f"DepthProber follow-up: {json.dumps(follow_up, ensure_ascii=False)}\n"
        f"Time elapsed minutes: {time_elapsed_minutes}\n"
        f"Skills covered: {json.dumps(skills_covered, ensure_ascii=False)}\n"
        f"Remaining skills: {json.dumps(remaining_skills, ensure_ascii=False)}\n"
        f"Company requirements: {json.dumps(company_requirements, ensure_ascii=False)}\n"
        f"Evidence summary: {json.dumps(evidence_summary, ensure_ascii=False)}"
    )

    result = await fast_call(prompt)

    fallback_move = "next_question"
    if evaluation_result.get("next_action") == "probe":
        fallback_move = "follow_up"
    elif time_elapsed_minutes >= 45 or not remaining_skills:
        fallback_move = "close_interview"

    fallback = OrchestratorSchema(next_move=fallback_move, reason="Rule-based fallback decision.").model_dump()

    if "error" in result:
        return fallback

    try:
        data = OrchestratorSchema.model_validate(result).model_dump()
        if data["next_move"] not in {"follow_up", "stress_test", "next_question", "close_interview"}:
            return fallback
        return data
    except Exception:
        return fallback
