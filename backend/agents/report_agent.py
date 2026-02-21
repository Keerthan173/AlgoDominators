import json
from typing import Any

from backend.services.groq_service import call_llm  # type: ignore

REASONING_MODEL = "deepseek-r1-distill-llama-70b"


def _fallback_report(scores: list[float]) -> dict[str, Any]:
    average = round(sum(scores) / len(scores), 2) if scores else 0.0
    recommendation = "No Hire"
    if average >= 7.5:
        recommendation = "Strong Hire"
    elif average >= 6.0:
        recommendation = "Hire"
    elif average >= 4.0:
        recommendation = "Maybe"

    return {
        "final_score": average,
        "hire_recommendation": recommendation,
        "strengths": ["Consistent baseline communication"],
        "weaknesses": ["Need deeper technical trade-off analysis"],
        "summary": "Candidate shows promise but should provide more concrete system-level examples.",
    }


def _normalize_report(data: Any, fallback: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        return fallback

    try:
        final_score = float(data.get("final_score", fallback["final_score"]))
    except (TypeError, ValueError):
        final_score = float(fallback["final_score"])
    final_score = max(0.0, min(10.0, round(final_score, 2)))

    hire_recommendation = str(data.get("hire_recommendation", fallback["hire_recommendation"])).strip()
    recommendation_map = {
        "strong hire": "Strong Hire",
        "hire": "Hire",
        "maybe": "Maybe",
        "no hire": "No Hire",
        "true": "Hire",
        "false": "No Hire",
    }
    normalized_recommendation = recommendation_map.get(hire_recommendation.lower())
    if normalized_recommendation:
        hire_recommendation = normalized_recommendation
    summary = str(data.get("summary", fallback["summary"])).strip()

    strengths = data.get("strengths")
    if not isinstance(strengths, list):
        strengths = fallback["strengths"]
    strengths = [str(item).strip() for item in strengths if str(item).strip()]

    weaknesses = data.get("weaknesses")
    if not isinstance(weaknesses, list):
        weaknesses = fallback["weaknesses"]
    weaknesses = [str(item).strip() for item in weaknesses if str(item).strip()]

    return {
        "final_score": final_score,
        "hire_recommendation": hire_recommendation or fallback["hire_recommendation"],
        "strengths": strengths or fallback["strengths"],
        "weaknesses": weaknesses or fallback["weaknesses"],
        "summary": summary or fallback["summary"],
    }


async def generate_interview_report(
    all_questions: list[str],
    all_answers: list[str],
    scores: list[float],
) -> dict[str, Any]:
    fallback = _fallback_report(scores)

    prompt = (
        "You are a senior technical hiring panel. Build final interview report. "
        "Return JSON only with exact keys: final_score, hire_recommendation, strengths, weaknesses, summary. "
        "final_score must be between 0 and 10.\n\n"
        f"Questions: {json.dumps(all_questions, ensure_ascii=False)}\n"
        f"Answers: {json.dumps(all_answers, ensure_ascii=False)}\n"
        f"Scores: {json.dumps(scores, ensure_ascii=False)}"
    )

    result = await call_llm(prompt=prompt, model=REASONING_MODEL)

    if "error" in result:
        result = await call_llm(prompt=prompt, model="llama3-70b-8192")
        if "error" in result:
            return fallback

    return _normalize_report(result, fallback)