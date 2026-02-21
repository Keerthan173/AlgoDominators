import json
import re
from typing import Any

from backend.services.groq_service import call_llm  # type: ignore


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


def _fallback_questions(role: str, resume_analysis: Any) -> list[dict[str, Any]]:
    skills = []
    if isinstance(resume_analysis, dict):
        skills = _extract_skill_phrases(resume_analysis)
        
    skill_1 = skills[0] if len(skills) > 0 else f"{role} deployment"
    skill_2 = skills[1] if len(skills) > 1 else f"core {role} backend"
    skill_3 = skills[2] if len(skills) > 2 else f"{role} database integration"

    return [
        {
            "question": f"At your highest traffic peak, your {skill_1} starts failing with OOM errors. Walk through your live debugging plan.",
            "followups": [
                "What exact metrics and logs do you check first to isolate the memory leak?",
                "How do you mitigate impact while continuing to debug?",
            ],
        },
        {
            "question": f"Design a production-safe rollout for a risky migration touching {skill_2} with zero downtime requirements.",
            "followups": [
                "How would you structure canary and rollback criteria securely?",
                "What unpredicted signals would make you halt the rollout immediately?",
            ],
        },
        {
            "question": f"A third-party dependency inside {skill_3} fails intermittently under load. Explain how you redesign for graceful degradation.",
            "followups": [
                "Where specifically do you add circuit breakers, and how are they tuned?",
                "How do you validate the user experience isn't severely broken during the degradation?",
            ],
        },
    ]


def _normalize_questions(data: Any, role: str, resume_analysis: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        return _fallback_questions(role, resume_analysis)

    questions = data.get("questions")
    if not isinstance(questions, list):
        return _fallback_questions(role, resume_analysis)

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

    return normalized or _fallback_questions(role, resume_analysis)


async def generate_questions(
    resume_analysis: Any,
    role: str,
    duration_minutes: int,
) -> list[dict[str, Any]]:
    skills = _extract_skill_phrases(resume_analysis) if isinstance(resume_analysis, dict) else []
    skills_context = ", ".join([skills[i] for i in range(min(5, len(skills)))]) if skills else "general technical architecture"
    
    analysis_text = json.dumps(resume_analysis, ensure_ascii=False)
    prompt = (
        "You are a friendly but thorough Technical Interviewer. "
        "Generate 5 practical, easy-to-understand, real-world technical scenarios. "
        "Rules:\n"
        "1. Keep questions relatively short (maximum 2 sentences) and conversational.\n"
        f"2. Explicitly frame questions around the candidate's actual claimed skills: {skills_context}.\n"
        "3. Focus on common day-to-day work scenarios rather than extreme edge cases or massive failures.\n"
        "4. Follow-ups should be gentle probes into their thought process, not aggressive attacks.\n"
        "Return STRICT JSON only matching this exact schema: {\"questions\":[{\"question\":\"...\",\"followups\":[\"...\",\"...\"]}]}.\n\n"
        f"Role context: {role}\n"
        f"Interview duration (minutes): {duration_minutes}\n"
        f"Candidate's specific vulnerabilities (Attack Vectors from Resume): {analysis_text}\n"
    )

    response = await call_llm(prompt=prompt, model="llama3-70b-8192")
    if "error" in response:
        return _fallback_questions(role, resume_analysis)

    return _normalize_questions(response, role, resume_analysis)