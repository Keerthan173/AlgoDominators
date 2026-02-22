import json
import re
from typing import Any

from backend.agents.schemas import QuestionPlanSchema  # type: ignore
from backend.services.groq_service import call_llm  # type: ignore


def _safe_json(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end != -1:
            try:
                return json.loads(text[start:end])  # type: ignore
            except Exception:
                pass
    return {}


def _extract_skill_phrases(resume_analysis: dict[str, Any]) -> list[str]:
    raw_items: list[str] = []
    for key in ["genuine_strengths", "skill_evidence_map", "attack_vectors", "candidate_profile"]:
        value = resume_analysis.get(key, [])
        if isinstance(value, list):
            raw_items.extend([str(item).strip() for item in value if str(item).strip()])

    stopwords = {
        "resume", "mentions", "probe", "present", "evidence", "concrete",
        "role", "skills", "matched", "alignment", "required", "no",
        "in", "the", "and", "or", "to", "of", "with", "candidate",
    }

    extracted: list[str] = []
    for text in raw_items:
        chunks = re.split(r"[:,-]", text)
        for chunk in chunks:
            cleaned = re.sub(r"\s+", " ", chunk).strip(" .").strip()
            if not cleaned:
                continue
            lowered = cleaned.lower()
            if lowered in stopwords:
                continue
            if len(lowered) < 3:
                continue
            if lowered.startswith("probe"):
                continue
            if len(cleaned.split()) > 9:
                continue
            extracted.append(cleaned)

    unique: list[str] = []
    seen = set()
    for item in extracted:
        key = item.lower()
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _fallback_question_plan(role: str, resume_analysis: dict[str, Any]) -> dict[str, Any]:
    attack_vectors = [str(item).strip() for item in resume_analysis.get("attack_vectors", []) if str(item).strip()]
    skills = _extract_skill_phrases(resume_analysis)
    primary_skill = skills[0] if skills else role
    secondary_skill = skills[1] if len(skills) > 1 else "production debugging"

    opening = (
        f"Hi! To get started, I see you have experience with {primary_skill}. "
        "Could you tell me a little bit about a project you've worked on recently?"
    )

    top_risk = attack_vectors[0] if attack_vectors else f"hands-on experience with {secondary_skill}"
    sequences = [
        f"I'd love to hear more about your experience with {top_risk}. Could you walk me through a basic example?",
        f"For {primary_skill}, what's a common challenge you face and how do you usually solve it?",
        f"If {secondary_skill} is running slow, what's the first thing you typically look at?",
        "When you fix a bug, how do you verify it's working properly before deploying?",
    ]

    scenarios = [
        (
            f"Imagine you are adding a new feature that uses {primary_skill}. "
            "How would you plan the development and testing phases?"
        ),
        (
            f"A user reports an issue with {secondary_skill}. "
            "Can you walk me through your typical troubleshooting steps?"
        ),
    ]

    return {
        "opening_question": opening,
        "question_sequences": sequences,
        "scenario_questions": scenarios,
        "closing_question": (
            f"Between {primary_skill} and {secondary_skill}, which one do you enjoy working with more and why?"
        ),
        "time_distribution": ["5m opening", "20m claim-validation", "15m scenarios", "5m closing"],
    }


async def build_question_plan(
    resume_analysis: dict[str, Any],
    role: str,
    duration_minutes: int,
    company_requirements: dict[str, Any],
    evidence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    
    skills = _extract_skill_phrases(resume_analysis)
    skills_context = ", ".join([skills[i] for i in range(min(5, len(skills)))]) if skills else role
    evidence_summary = evidence_summary or {}
    evidence_strengths = [str(item).strip() for item in evidence_summary.get("verified_strengths", []) if str(item).strip()]
    evidence_risks = [str(item).strip() for item in evidence_summary.get("suspicious_claims", []) if str(item).strip()]

    prompt = (
        "You are QuestionArchitectAgent, a friendly and experienced Technical Interviewer. Design a practical, conversational technical interview plan.\n"
        "Rules:\n"
        "- Ditch all overly generic template questions, but keep things approachable and easy to understand.\n"
        f"- Frame the `opening_question` and scenarios around the candidate's actual claimed skills: {skills_context}.\n"
        "- If verified strengths are available, skip beginner-level questions for those strengths.\n"
        "- If suspicious claims exist, include direct probing questions that ask for implementation-level proof.\n"
        "- Ask about practical implementations, daily tasks, and common problem-solving instead of aggressive edge cases.\n"
        "- Keep the scenarios and questions very short (maximum 2 sentences) and conversational.\n"
        "- Do not create overly complex scenarios involving cascading failures. Instead, focus on typical feature development or simple bugs.\n"
        "Return STRICT JSON only with keys: opening_question, question_sequences, scenario_questions, closing_question, time_distribution.\n\n"
        f"ROLE: {role}\n"
        f"DURATION: {duration_minutes} minutes\n"
        f"COMPANY REQUIREMENTS:\n{json.dumps(company_requirements, ensure_ascii=False)}\n\n"
        f"VERIFIED STRENGTHS:\n{json.dumps(evidence_strengths, ensure_ascii=False)}\n\n"
        f"SUSPICIOUS CLAIMS:\n{json.dumps(evidence_risks, ensure_ascii=False)}\n\n"
        f"RESUME INTELLIGENCE:\n{json.dumps(resume_analysis, ensure_ascii=False)}"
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
        normalized = QuestionPlanSchema.model_validate(parsed).model_dump()
        
        generic_markers = [
            f"most complex {role.lower()}",
            "tell me about the most complex",
            "actually built and owned",
        ]
        opening_lower = str(normalized.get("opening_question", "")).lower()
        
        if any(marker in opening_lower for marker in generic_markers):
            normalized["opening_question"] = fallback["opening_question"]

        return normalized
    except Exception:
        return QuestionPlanSchema.model_validate(fallback).model_dump()
