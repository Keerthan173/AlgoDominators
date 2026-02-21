import json
from typing import Any

from backend.agents.schemas import QuestionPlanSchema
from backend.services.groq_service import call_llm


def _safe_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end != -1:
            try:
                return json.loads(text[start:end])
            except Exception:
                pass
    return {}


def _fallback_question_plan(role: str, resume_analysis: dict[str, Any]) -> dict[str, Any]:
    attack_vectors = resume_analysis.get("attack_vectors", [])
    
    opening = f"Tell me about the most complex {role} system you actually built and owned."
    
    sequences = [
        f"Walk me through a real example of: {attack_vectors[0]}" if attack_vectors else "Tell me about your system architecture decisions",
        "What tradeoffs did you consider in your design?",
        "How do you debug production issues under pressure?",
        "Performance optimization — what's your approach?",
    ]
    
    scenarios = [
        "A deployment breaks a critical service dependency — how do you recover without data loss?",
        "Production latency spikes 5x — what's your troubleshooting approach?"
    ]
    
    return {
        "opening_question": opening,
        "question_sequences": sequences,
        "scenario_questions": scenarios,
        "closing_question": "What part of system design or production debugging do you want to improve?",
        "time_distribution": ["5m opening", "20m attack_vectors", "15m design", "5m closing"],
    }


async def build_question_plan(
    resume_analysis: dict[str, Any],
    role: str,
    duration_minutes: int,
    company_requirements: dict[str, Any],
) -> dict[str, Any]:
    
    prompt = (
        "You are QuestionArchitectAgent. Design a targeted technical interview.\n"
        "Rules:\n"
        "- Focus on attack_vectors from resume analysis (probe suspicious claims)\n"
        "- Validate genuine_strengths with stress tests\n"
        "- Ask scenario-based questions, never theory\n"
        "- Avoid 'what is' or textbook questions\n"
        "Return STRICT JSON only with keys: opening_question, question_sequences, scenario_questions, "
        "closing_question, time_distribution.\n\n"
        f"ROLE: {role}\n"
        f"DURATION: {duration_minutes} minutes\n"
        f"REQUIREMENTS:\n{json.dumps(company_requirements, ensure_ascii=False)}\n\n"
        f"RESUME ANALYSIS:\n{json.dumps(resume_analysis, ensure_ascii=False)}"
    )

    result = await call_llm(prompt=prompt, model="llama3-70b-8192")
    fallback = _fallback_question_plan(role, resume_analysis)

    if isinstance(result, dict):
        if "error" in result:
            return QuestionPlanSchema.model_validate(fallback).model_dump()
        if "text" in result:
            parsed = _safe_json(result.get("text", ""))
        else:
            parsed = result
    else:
        parsed = _safe_json(str(result))

    if not parsed:
        return QuestionPlanSchema.model_validate(fallback).model_dump()

    try:
        return QuestionPlanSchema.model_validate(parsed).model_dump()
    except Exception:
        return QuestionPlanSchema.model_validate(fallback).model_dump()
