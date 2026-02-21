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
        f"On your {primary_skill} project, explain one production incident with exact root cause, "
        "query/code-path touched, and the metric change after your fix."
    )

    top_risk = attack_vectors[0] if attack_vectors else f"depth of hands-on ownership in {secondary_skill}"
    sequences = [
        f"Let's validate this claim: {top_risk}. Show the exact failure signal, logs, and first 3 debugging steps.",
        f"For {primary_skill}, describe one design trade-off with concrete throughput/latency/cost numbers.",
        f"When {secondary_skill} becomes a bottleneck, what traces, dashboards, and hypotheses do you test first?",
        "Which specific metric changed after your fix, and how did you prove it was your change and not traffic variance?",
    ]

    scenarios = [
        (
            f"A rollout touching {primary_skill} causes error rates to spike. "
            "Detail rollback criteria, migration safety checks, and how you prevent data inconsistency."
        ),
        (
            f"Latency rises 5x in a service where {secondary_skill} is critical. "
            "Break down your SQL/index/cache/API triage path and the first optimization you would ship."
        ),
    ]

    return {
        "opening_question": opening,
        "question_sequences": sequences,
        "scenario_questions": scenarios,
        "closing_question": (
            f"Which skill from your resume ({primary_skill} or {secondary_skill}) do you most want to level up next, and why?"
        ),
        "time_distribution": ["5m opening", "20m claim-validation", "15m scenarios", "5m closing"],
    }


async def build_question_plan(
    resume_analysis: dict[str, Any],
    role: str,
    duration_minutes: int,
    company_requirements: dict[str, Any],
) -> dict[str, Any]:
    
    skills = _extract_skill_phrases(resume_analysis)
    skills_context = ", ".join([skills[i] for i in range(min(5, len(skills)))]) if skills else role

    prompt = (
        "You are QuestionArchitectAgent, a merciless Principal System Architect. Design a grueling, targeted technical interview plan.\n"
        "Rules:\n"
        "- Ditch all generic questions. NEVER ask standard templates like 'tell me about your most complex system'.\n"
        f"- Explicitly frame the `opening_question` and all scenarios around the candidate's core claimed skills: {skills_context}.\n"
        "- Focus brutally on the 'attack_vectors' from the resume analysis. Probe their weakest claims by demanding specific metrics, code-paths, and debugging steps.\n"
        "- Instead of 'how do you design X', ask: 'A rollout touching [SPECIFIC_SKILL] caused error rates to spike. Detail the rollback criteria and traces used'.\n"
        "- Create entirely unique scenarios involving cascading failures, race conditions, distributed deadlocks, or OOM errors based on their exact tech stack.\n"
        "Return STRICT JSON only with keys: opening_question, question_sequences, scenario_questions, closing_question, time_distribution.\n\n"
        f"ROLE: {role}\n"
        f"DURATION: {duration_minutes} minutes\n"
        f"COMPANY REQUIREMENTS:\n{json.dumps(company_requirements, ensure_ascii=False)}\n\n"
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
