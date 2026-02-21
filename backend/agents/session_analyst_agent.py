import json
from typing import Any

from backend.agents.schemas import SessionReportSchema  # type: ignore
from backend.services.cerebras_service import call_cerebras_llm  # type: ignore


async def analyze_session(
    transcript: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
    voice_signals: list[dict[str, Any]],
    company_requirements: dict[str, Any],
) -> dict[str, Any]:
    prompt = (
        "You are SessionAnalystAgent. Build final post-interview report. "
        "Return JSON only with exact keys: overall_score, hire_signal, reasoning, skill_map, "
        "voice_confidence_profile, standout_moments, red_flags, company_fit, onboarding_focus. "
        "hire_signal must be one of: strong_yes, yes, lean_yes, lean_no, no.\n\n"
        f"Transcript: {json.dumps(transcript, ensure_ascii=False)}\n"
        f"Evaluations: {json.dumps(evaluations, ensure_ascii=False)}\n"
        f"Voice signals: {json.dumps(voice_signals, ensure_ascii=False)}\n"
        f"Company requirements: {json.dumps(company_requirements, ensure_ascii=False)}"
    )

    result = await call_cerebras_llm(prompt=prompt, model="deepseek-r1-distill-llama-70b")

    average_score = 0.0
    numeric_scores = [float(item.get("score", 0)) for item in evaluations if isinstance(item, dict)]
    if numeric_scores:
        average_score = round(sum(numeric_scores) / len(numeric_scores), 2)

    fallback = SessionReportSchema(
        overall_score=average_score,
        hire_signal="yes" if average_score >= 7 else "lean_no",
        reasoning=["Generated via fallback summary from evaluator scores."],
        skill_map=["See per-question evaluations"],
        voice_confidence_profile=["See per-answer voice confidence snapshots"],
        standout_moments=[],
        red_flags=[],
        company_fit=["Moderate fit" if average_score >= 5 else "Low fit"],
        onboarding_focus=["Strengthen system design depth"],
    ).model_dump()

    if "error" in result:
        return fallback

    try:
        normalized = SessionReportSchema.model_validate(result).model_dump()
        if normalized["hire_signal"] not in {"strong_yes", "yes", "lean_yes", "lean_no", "no"}:
            normalized["hire_signal"] = fallback["hire_signal"]
        return normalized
    except Exception:
        return fallback
