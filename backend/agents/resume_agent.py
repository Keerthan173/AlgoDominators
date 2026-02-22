import json
import re
from typing import Any

from backend.agents.schemas import ResumeAnalysisSchema  # type: ignore
from backend.services.groq_service import call_llm  # type: ignore


def _empty_analysis() -> dict[str, Any]:
    return ResumeAnalysisSchema().model_dump()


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


def _extract_evidence(resume_text: str) -> set[str]:
    tokens = re.findall(r"[a-zA-Z0-9_+#.-]{2,}", resume_text.lower())
    return set(tokens)


def _compute_fallback_analysis(resume_text: str, role: str, company_requirements: dict[str, Any]) -> dict[str, Any]:
    must_have = [str(item).strip() for item in company_requirements.get("must_have_skills", []) if str(item).strip()]
    resume_tokens = _extract_evidence(resume_text)

    matched_skills = []
    missing_skills = []
    for skill in must_have:
        skill_tokens = _extract_evidence(skill)
        if any(token in resume_tokens for token in skill_tokens):
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    attack_vectors = [f"Probe: {skill} — no concrete evidence in resume" for skill in missing_skills[:4]]
    genuine_strengths = [f"Resume mentions {skill}" for skill in matched_skills[:4]]
    skill_evidence_map = [f"{skill}: present in resume" for skill in matched_skills[:3]]
    candidate_profile = [f"Role: {role}", f"Skills matched: {len(matched_skills)}/{len(must_have)}"]
    company_fit = [f"Alignment: {len(matched_skills)}/{len(must_have)} required skills"]
    interview_strategy = [
        "Start with strongest claimed skill and request production evidence",
        "Probe each missing required skill with follow-up questions",
        "Verify claims with concrete examples",
    ]

    return ResumeAnalysisSchema(
        candidate_profile=candidate_profile,
        skill_evidence_map=skill_evidence_map,
        attack_vectors=attack_vectors,
        genuine_strengths=genuine_strengths,
        company_fit=company_fit,
        interview_strategy=interview_strategy,
    ).model_dump()


def _apply_evidence_to_analysis(
    analysis: dict[str, Any],
    evidence_summary: dict[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(evidence_summary, dict):
        return analysis

    verified = [str(item).strip() for item in evidence_summary.get("verified_strengths", []) if str(item).strip()]
    suspicious = [str(item).strip() for item in evidence_summary.get("suspicious_claims", []) if str(item).strip()]
    confidence = str(evidence_summary.get("confidence_level") or "").strip()
    notes = [str(item).strip() for item in evidence_summary.get("reasoning_notes", []) if str(item).strip()]

    if verified:
        analysis["genuine_strengths"] = [*analysis.get("genuine_strengths", []), *verified[:3]]
        analysis["skill_evidence_map"] = [*analysis.get("skill_evidence_map", []), *verified[:2]]

    if suspicious:
        analysis["attack_vectors"] = [*analysis.get("attack_vectors", []), *suspicious[:3]]

    if confidence:
        analysis["candidate_profile"] = [
            *analysis.get("candidate_profile", []),
            f"External evidence confidence: {confidence}",
        ]

    if notes:
        analysis["interview_strategy"] = [
            *analysis.get("interview_strategy", []),
            f"Evidence notes: {notes[0]}",
        ]

    for key in ["candidate_profile", "skill_evidence_map", "attack_vectors", "genuine_strengths", "company_fit", "interview_strategy"]:
        deduped: list[str] = []
        seen: set[str] = set()
        for raw in analysis.get(key, []):
            text = str(raw).strip()
            if not text:
                continue
            lower = text.lower()
            if lower in seen:
                continue
            seen.add(lower)
            deduped.append(text)
        analysis[key] = deduped[:8]

    return analysis


def _normalize_analysis(data: Any) -> dict[str, Any]:
    try:
        return ResumeAnalysisSchema.model_validate(data).model_dump()
    except Exception:
        return _empty_analysis()


async def analyze_resume(
    resume_text: str,
    role: str,
    company_requirements_json: Any,
    evidence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    requirements_text = json.dumps(company_requirements_json, ensure_ascii=False)
    evidence_text = json.dumps(evidence_summary or {}, ensure_ascii=False)

    prompt = (
        "You are ResumeAgent. Analyze resume against company requirements.\n"
        "Reason using three signals in this order: (1) resume claims, (2) external coding evidence summary, (3) consistency gaps.\n"
        "Use evidence to validate claims, flag suspicious inflation, and set interview depth strategy.\n"
        "Return JSON ONLY with exact keys: candidate_profile, skill_evidence_map, attack_vectors, "
        "genuine_strengths, company_fit, interview_strategy (all as lists of strings).\n\n"
        f"ROLE: {role}\n"
        f"COMPANY REQUIREMENTS:\n{requirements_text}\n\n"
        f"EVIDENCE SUMMARY:\n{evidence_text}\n\n"
        f"RESUME:\n{resume_text[:2000]}"
    )

    response = await call_llm(prompt=prompt, model="llama3-70b-8192")
    fallback = _compute_fallback_analysis(resume_text, role, company_requirements_json or {})
    fallback = _apply_evidence_to_analysis(fallback, evidence_summary)

    if isinstance(response, dict):
        if "error" in response:
            return fallback
        if "text" in response:
            parsed = _safe_json(response.get("text", ""))
        else:
            parsed = response
    else:
        parsed = _safe_json(str(response))

    normalized = _normalize_analysis(parsed)
    for key in ["candidate_profile", "skill_evidence_map", "attack_vectors", "genuine_strengths", "company_fit", "interview_strategy"]:
        if not normalized.get(key) or not isinstance(normalized[key], list) or len(normalized[key]) == 0:
            normalized[key] = fallback.get(key, [])

    normalized = ResumeAnalysisSchema.model_validate(normalized).model_dump()
    normalized = _apply_evidence_to_analysis(normalized, evidence_summary)
    return ResumeAnalysisSchema.model_validate(normalized).model_dump()
