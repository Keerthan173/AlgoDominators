import re
from typing import Any

from backend.agents.schemas import SessionReportSchema  # type: ignore


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _compute_depth_score(evaluations: list[dict[str, Any]]) -> tuple[float, dict[str, Any]]:
    if not evaluations:
        return 0.0, {"average_score": 0.0, "surface_count": 0, "buzzword_count": 0}

    numeric_scores = [float(item.get("score", 0)) for item in evaluations if isinstance(item, dict)]
    average_score = (sum(numeric_scores) / len(numeric_scores)) if numeric_scores else 0.0
    surface_count = sum(1 for item in evaluations if str(item.get("understanding_level", "")).lower() == "surface")
    buzzword_count = sum(1 for item in evaluations if bool(item.get("buzzword_heavy")))

    per_question_penalty = ((surface_count * 1.0) + (buzzword_count * 1.5)) / max(len(evaluations), 1)
    depth_score = _clamp(average_score - per_question_penalty, 0.0, 10.0)
    return round(depth_score, 2), {
        "average_score": round(average_score, 2),
        "surface_count": surface_count,
        "buzzword_count": buzzword_count,
    }


def _tokens(text: str) -> list[str]:
    raw = re.findall(r"[a-zA-Z0-9_+#.-]+", str(text or "").lower())
    stop = {"probe", "no", "concrete", "evidence", "in", "resume", "the", "and", "or", "with"}
    return [tok for tok in raw if len(tok) > 2 and tok not in stop]


def _matches_attack_vector(attack_vector: str, question: str, answer: str) -> bool:
    av_tokens = _tokens(attack_vector)
    if not av_tokens:
        return False
    combined = f"{question} {answer}".lower()
    hits = sum(1 for tok in av_tokens if tok in combined)
    return hits >= min(2, len(av_tokens))


def _compute_claim_consistency_score(
    attack_vectors: list[str],
    transcript: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
) -> tuple[int, dict[str, Any]]:
    claim_consistency_score = 70
    resolved_count = 0
    unresolved_count = 0

    for attack_vector in attack_vectors:
        resolved = False
        for idx, qa in enumerate(transcript):
            question = str(_as_dict(qa).get("question", ""))
            answer = str(_as_dict(qa).get("answer", ""))
            if not _matches_attack_vector(attack_vector, question, answer):
                continue
            ev = evaluations[idx] if idx < len(evaluations) and isinstance(evaluations[idx], dict) else {}
            if float(ev.get("score", 0)) >= 6 and str(ev.get("understanding_level", "")).lower() == "deep":
                resolved = True
                break

        if resolved:
            claim_consistency_score += 8
            resolved_count += 1
        else:
            claim_consistency_score -= 8
            unresolved_count += 1

    claim_consistency_score = int(_clamp(float(claim_consistency_score), 0.0, 100.0))
    return claim_consistency_score, {
        "resolved_count": resolved_count,
        "unresolved_count": unresolved_count,
        "attack_vector_count": len(attack_vectors),
    }


def _compute_external_evidence_score(evidence_summary: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    score = 40
    github = _as_dict(evidence_summary.get("github"))
    github_stats = _as_dict(github.get("stats"))
    leetcode = _as_dict(evidence_summary.get("leetcode"))
    leetcode_stats = _as_dict(leetcode.get("stats"))

    repo_count = int(github.get("repo_count") or github_stats.get("public_repos") or 0)
    recent_commits = bool(
        github.get("recent_commits")
        or int(github_stats.get("recent_repos_180d") or 0) > 0
    )
    matching_technologies = bool(
        github.get("matching_technologies")
        or evidence_summary.get("matching_technologies")
        or len(_as_list(evidence_summary.get("verified_strengths"))) > 0
    )

    total_solved = int(leetcode.get("total_solved") or leetcode_stats.get("total_solved") or 0)
    medium = int(leetcode.get("medium") or leetcode_stats.get("medium") or 0)
    hard = int(leetcode.get("hard") or leetcode_stats.get("hard") or 0)

    if repo_count >= 3:
        score += 10
    if recent_commits:
        score += 10
    if matching_technologies:
        score += 15

    if total_solved > 100:
        score += 5
    if medium > 50:
        score += 10
    if hard > 10:
        score += 10

    score = int(_clamp(float(score), 0.0, 100.0))
    return score, {
        "repo_count": repo_count,
        "recent_commits": recent_commits,
        "matching_technologies": matching_technologies,
        "total_solved": total_solved,
        "medium": medium,
        "hard": hard,
    }


def _hire_signal_from_rules(credibility_score: int, depth_score: float) -> str:
    if credibility_score > 75 and depth_score >= 7:
        return "strong_yes"
    if credibility_score > 65 and depth_score >= 6:
        return "lean_yes"
    if credibility_score < 50:
        return "lean_no"
    return "hold"


async def analyze_session(
    transcript: list[dict[str, Any]],
    evaluations: list[dict[str, Any]],
    voice_signals: list[dict[str, Any]],
    company_requirements: dict[str, Any],
    resume_analysis: dict[str, Any] | None = None,
    evidence_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    resume_analysis = _as_dict(resume_analysis)
    evidence_summary = _as_dict(evidence_summary)

    depth_score, depth_meta = _compute_depth_score(evaluations)
    attack_vectors = [str(item).strip() for item in _as_list(resume_analysis.get("attack_vectors")) if str(item).strip()]
    claim_consistency_score, claim_meta = _compute_claim_consistency_score(attack_vectors, transcript, evaluations)
    external_evidence_score, evidence_meta = _compute_external_evidence_score(evidence_summary)

    credibility_score = int(round(
        (0.40 * (depth_score * 10.0))
        + (0.35 * claim_consistency_score)
        + (0.25 * external_evidence_score)
    ))
    credibility_score = int(_clamp(float(credibility_score), 0.0, 100.0))
    hire_signal = _hire_signal_from_rules(credibility_score, depth_score)

    reasoning = [
        (
            f"Interview Depth Score rule: base average {depth_meta['average_score']}/10, "
            f"surface penalties={depth_meta['surface_count']} and buzzword penalties={depth_meta['buzzword_count']}, "
            f"final depth={depth_score}/10 after clamping."
        ),
        (
            f"Claim Consistency rule: start=70, resolved attack vectors={claim_meta['resolved_count']}, "
            f"unresolved attack vectors={claim_meta['unresolved_count']}, "
            f"final claim consistency={claim_consistency_score}/100."
        ),
        (
            f"External Evidence rule: repo_count={evidence_meta['repo_count']}, recent_commits={evidence_meta['recent_commits']}, "
            f"matching_technologies={evidence_meta['matching_technologies']}, total_solved={evidence_meta['total_solved']}, "
            f"medium={evidence_meta['medium']}, hard={evidence_meta['hard']}, final external evidence={external_evidence_score}/100."
        ),
        (
            f"Credibility rule: credibility_score={credibility_score}/100 from weighted depth, claim consistency, and external evidence. "
            f"Decision rule triggered hire_signal='{hire_signal}'."
        ),
    ]

    red_flags: list[str] = []
    if claim_meta["unresolved_count"] > 0:
        red_flags.append(f"{claim_meta['unresolved_count']} unverified claim(s) were not defended with deep explanations.")
    if depth_meta["buzzword_count"] > 0:
        red_flags.append("Buzzword-heavy responses reduced explanation credibility.")
    if depth_meta["surface_count"] > 0:
        red_flags.append("Surface-level answers reduced confidence in implementation ownership.")

    standout_moments = [
        f"{claim_meta['resolved_count']} unverified claim(s) were recovered with deep explanations."
    ] if claim_meta["resolved_count"] > 0 else []

    company_fit = [
        "Credibility aligned with role expectations."
        if hire_signal in {"lean_yes", "strong_yes"}
        else "Credibility gaps conflict with role expectations."
    ]

    onboarding_focus = [
        "Validate high-risk claims with practical exercises in next round."
        if hire_signal in {"lean_no", "hold"}
        else "Focus onboarding on domain-specific ramp-up."
    ]

    voice_confidence_profile = []
    if voice_signals:
        avg_voice = round(
            sum(float(_as_dict(item).get("confidence_score", 0.5)) for item in voice_signals) / len(voice_signals),
            2,
        )
        voice_confidence_profile.append(f"Average voice confidence score: {avg_voice}")
    else:
        voice_confidence_profile.append("Voice confidence data unavailable.")

    report = SessionReportSchema(
        overall_score=round(depth_score, 2),
        hire_signal=hire_signal,
        resume_fit_score=credibility_score,
        resume_fit_interpretation=(
            "Likely inflated resume"
            if credibility_score <= 40
            else "Partially reliable"
            if credibility_score <= 70
            else "Highly credible candidate"
        ),
        ai_reasoning_trace=[],
        ai_reasoning_events=[],
        pattern_observed="",
        hiring_verdict_explanation=[],
        reasoning=reasoning,
        skill_map=[f"Attack vectors reviewed: {claim_meta['attack_vector_count']}"] if claim_meta["attack_vector_count"] else [],
        voice_confidence_profile=voice_confidence_profile,
        standout_moments=standout_moments,
        red_flags=red_flags,
        company_fit=company_fit,
        onboarding_focus=onboarding_focus,
        credibility_score=credibility_score,
    ).model_dump()
    return report
