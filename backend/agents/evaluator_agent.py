from typing import Any

from backend.agents.schemas import EvaluatorSchema  # type: ignore
from backend.services.groq_service import fast_call  # type: ignore


def _fallback_evaluation() -> dict[str, Any]:
    return EvaluatorSchema(
        score=5,
        understanding_level="surface",
        buzzword_heavy=False,
        feedback="Answer has some relevant points but needs deeper technical detail and concrete examples.",
        next_action="probe",
    ).model_dump()


def _normalize_evaluation(data: Any) -> dict[str, Any]:
    try:
        normalized = EvaluatorSchema.model_validate(data).model_dump()
    except Exception:
        return _fallback_evaluation()

    normalized["score"] = max(0, min(10, int(normalized.get("score", 5))))
    if normalized["understanding_level"] not in {"surface", "deep"}:
        normalized["understanding_level"] = "surface"
    if normalized["next_action"] not in {"probe", "next_question", "stress_test", "close_interview"}:
        normalized["next_action"] = "next_question"
    return normalized


async def evaluate_candidate_answer(
    question: str,
    candidate_answer: str,
    company_requirements_json: dict[str, Any] | None = None,
    evidence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    company_requirements_json = company_requirements_json or {}
    evidence_summary = evidence_summary or {}
    prompt = (
        "You are EvaluatorAgent for a technical interview. Evaluate candidate answer. "
        "Detect shallow answer, deep understanding, and buzzword-heavy behavior. "
        "Use evidence insights to increase scrutiny for suspicious claims and to skip basics for proven strengths. "
        "Return JSON only with exact schema: "
        '{"score":0,"understanding_level":"surface|deep","buzzword_heavy":false,"feedback":"","next_action":"probe|next_question|stress_test|close_interview"}. '
        "Score must be an integer from 0 to 10."
        "\n\n"
        f"Company requirements: {company_requirements_json}\n"
        f"Evidence summary: {evidence_summary}\n"
        f"Question: {question}\n"
        f"Candidate Answer: {candidate_answer}"
    )

    result = await fast_call(prompt)
    if "error" in result:
        return _fallback_evaluation()

    return _normalize_evaluation(result)
