import json
from typing import Any

from backend.services.groq_service import call_llm


def _fallback_questions(role: str) -> list[dict[str, Any]]:
    return [
        {
            "question": f"You are the on-call {role}. API latency suddenly jumps from 120ms to 1.8s after a deployment. Walk through your live debugging plan.",
            "followups": [
                "What metrics and logs do you check first, and why?",
                "How do you isolate whether the issue is database, app code, or infrastructure?",
            ],
        },
        {
            "question": f"Design a production-safe rollout for a risky feature in a {role} service with zero downtime requirements.",
            "followups": [
                "How would you structure canary and rollback criteria?",
                "What signals would make you halt the rollout immediately?",
            ],
        },
        {
            "question": f"A core dependency fails intermittently in your {role} system. Explain how you redesign for graceful degradation.",
            "followups": [
                "Where do you add retries, timeouts, and circuit breakers?",
                "How do you validate user impact before and after the change?",
            ],
        },
    ]


def _normalize_questions(data: Any, role: str) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        return _fallback_questions(role)

    questions = data.get("questions")
    if not isinstance(questions, list):
        return _fallback_questions(role)

    normalized: list[dict[str, Any]] = []
    for item in questions:
        if not isinstance(item, dict):
            continue

        question_text = str(item.get("question", "")).strip()
        followups_raw = item.get("followups", [])
        followups: list[str] = []
        if isinstance(followups_raw, list):
            followups = [str(entry).strip() for entry in followups_raw if str(entry).strip()]

        if question_text:
            normalized.append({"question": question_text, "followups": followups})

    return normalized or _fallback_questions(role)


async def generate_questions(
    resume_analysis: Any,
    role: str,
    duration_minutes: int,
) -> list[dict[str, Any]]:
    analysis_text = json.dumps(resume_analysis, ensure_ascii=False)
    prompt = (
        "You are a senior technical interviewer. "
        "Generate deep, scenario-based interview questions only. "
        "Rules: never ask 'define X', avoid textbook theory prompts, include practical follow-up questions. "
        "Return JSON only with schema: "
        '{"questions":[{"question":"...","followups":["...","..."]}]}.\n\n'
        f"Role: {role}\n"
        f"Interview duration (minutes): {duration_minutes}\n"
        f"Resume analysis JSON: {analysis_text}\n"
    )

    response = await call_llm(prompt=prompt, model="llama3-70b-8192")
    if "error" in response:
        return _fallback_questions(role)

    return _normalize_questions(response, role)