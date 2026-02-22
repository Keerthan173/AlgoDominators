from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone, timedelta
import re
from typing import Any

import httpx


KNOWN_STACK_SIGNALS = {
    "python": "Python",
    "java": "Java",
    "javascript": "JavaScript",
    "typescript": "TypeScript",
    "go": "Go",
    "golang": "Go",
    "rust": "Rust",
    "c++": "C++",
    "c#": "C#",
    "sql": "SQL",
    "postgres": "PostgreSQL",
    "mysql": "MySQL",
    "redis": "Redis",
    "kafka": "Kafka",
    "docker": "Docker",
    "kubernetes": "Kubernetes",
    "k8s": "Kubernetes",
    "terraform": "Terraform",
    "aws": "AWS",
    "gcp": "GCP",
    "azure": "Azure",
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "spring": "Spring",
    "react": "React",
    "node": "Node.js",
    "microservices": "Microservices",
}

INFRA_MARKERS = {"docker", "kubernetes", "k8s", "terraform", "helm", "ansible", "ci", "cd"}
DSA_MARKERS = {"algorithms", "algorithm", "dsa", "data structures", "leetcode"}


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_leetcode_stats(raw: dict[str, Any] | None) -> dict[str, int]:
    raw = raw or {}
    stats = {
        "total_solved": max(0, int(raw.get("total_solved", 0) or 0)),
        "easy": max(0, int(raw.get("easy", 0) or 0)),
        "medium": max(0, int(raw.get("medium", 0) or 0)),
        "hard": max(0, int(raw.get("hard", 0) or 0)),
    }
    subtotal = stats["easy"] + stats["medium"] + stats["hard"]
    if stats["total_solved"] <= 0 and subtotal > 0:
        stats["total_solved"] = subtotal
    return stats


def _extract_claim_signals(resume_text: str) -> set[str]:
    lower = (resume_text or "").lower()
    claims: set[str] = set()
    for token, canonical in KNOWN_STACK_SIGNALS.items():
        if token in lower:
            claims.add(canonical)
    if any(marker in lower for marker in DSA_MARKERS):
        claims.add("Algorithms")
    return claims


async def _fetch_github_evidence(github_username: str) -> dict[str, Any]:
    username = (github_username or "").strip()
    if not username:
        return {"provided": False}

    base = "https://api.github.com"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "InterviewAI-EvidenceLayer",
    }
    timeout = httpx.Timeout(8.0, connect=5.0)
    fallback = {
        "provided": True,
        "username": username,
        "status": "unverified",
        "project_seriousness": "unknown",
        "consistency": "unknown",
        "tech_signals": [],
        "reasoning_notes": ["Could not verify GitHub activity at this time."],
    }

    try:
        async with httpx.AsyncClient(timeout=timeout, headers=headers) as client:
            user_resp = await client.get(f"{base}/users/{username}")
            if user_resp.status_code >= 400:
                fallback["reasoning_notes"] = [f"GitHub profile `{username}` not found or inaccessible."]
                return fallback

            user = user_resp.json()
            repos_resp = await client.get(
                f"{base}/users/{username}/repos",
                params={"per_page": 30, "sort": "updated", "direction": "desc"},
            )
            repos = repos_resp.json() if repos_resp.status_code < 400 and isinstance(repos_resp.json(), list) else []

            deployment_repo_hits = 0
            deployment_file_hits = 0
            scanned_repos = 0
            candidate_repos = [repo for repo in repos if isinstance(repo, dict) and not bool(repo.get("fork"))]
            for repo in candidate_repos[:6]:
                repo_name = str(repo.get("name") or "").strip()
                if not repo_name:
                    continue
                scanned_repos += 1
                contents_resp = await client.get(f"{base}/repos/{username}/{repo_name}/contents")
                if contents_resp.status_code >= 400:
                    continue
                root_items = contents_resp.json()
                if not isinstance(root_items, list):
                    continue
                root_names = {str(item.get("name") or "").lower() for item in root_items if isinstance(item, dict)}
                deployment_markers = {
                    "dockerfile",
                    "docker-compose.yml",
                    "docker-compose.yaml",
                    "compose.yml",
                    "compose.yaml",
                    "kustomization.yaml",
                    "helm",
                    "terraform",
                    ".github",
                }
                if root_names.intersection(deployment_markers):
                    deployment_repo_hits += 1
                    deployment_file_hits += len(root_names.intersection(deployment_markers))
    except Exception:
        return fallback

    language_counter: Counter[str] = Counter()
    stars_total = 0
    updated_recently = 0
    infra_hits: set[str] = set()
    repo_count = len(repos)
    now = _now_utc()
    recent_cutoff = now - timedelta(days=180)

    for repo in repos:
        if not isinstance(repo, dict):
            continue
        lang = str(repo.get("language") or "").strip()
        if lang:
            language_counter[lang] += 1
        stars_total += int(repo.get("stargazers_count") or 0)

        updated_at = str(repo.get("updated_at") or "")
        if updated_at:
            try:
                updated = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                if updated >= recent_cutoff:
                    updated_recently += 1
            except ValueError:
                pass

        marker_text = " ".join(
            [
                str(repo.get("name") or ""),
                str(repo.get("description") or ""),
                " ".join([str(topic) for topic in repo.get("topics", []) if isinstance(topic, str)]),
            ]
        ).lower()
        for marker in INFRA_MARKERS:
            if marker in marker_text:
                infra_hits.add(marker)

    created_at_raw = str(user.get("created_at") or "")
    account_years = 0.0
    if created_at_raw:
        try:
            created_at = datetime.fromisoformat(created_at_raw.replace("Z", "+00:00"))
            account_years = max(0.0, (now - created_at).days / 365.25)
        except ValueError:
            account_years = 0.0

    consistency = "low"
    if updated_recently >= 5:
        consistency = "high"
    elif updated_recently >= 2:
        consistency = "medium"

    seriousness_score = 0
    seriousness_score += 2 if repo_count >= 10 else 1 if repo_count >= 4 else 0
    seriousness_score += 2 if updated_recently >= 5 else 1 if updated_recently >= 2 else 0
    seriousness_score += 1 if stars_total >= 20 else 0
    seriousness_score += 1 if account_years >= 2 else 0

    if seriousness_score >= 5:
        project_seriousness = "high"
    elif seriousness_score >= 3:
        project_seriousness = "medium"
    else:
        project_seriousness = "low"

    top_languages = [name for name, _ in language_counter.most_common(5)]
    tech_signals = top_languages + [KNOWN_STACK_SIGNALS.get(hit, hit.title()) for hit in sorted(infra_hits)]

    reasoning_notes = [
        f"Public repos reviewed: {repo_count}, recent updates (180d): {updated_recently}.",
        f"Top GitHub signals: {', '.join(top_languages) if top_languages else 'none detected'}.",
    ]
    if infra_hits:
        reasoning_notes.append("Infrastructure/deployment markers found in repository metadata.")
    if deployment_repo_hits > 0:
        reasoning_notes.append(
            f"Deployment-related files/folders detected in {deployment_repo_hits}/{max(scanned_repos, 1)} sampled repos."
        )

    return {
        "provided": True,
        "status": "verified",
        "username": username,
        "project_seriousness": project_seriousness,
        "consistency": consistency,
        "tech_signals": tech_signals[:8],
        "reasoning_notes": reasoning_notes,
        "stats": {
            "public_repos": int(user.get("public_repos") or 0),
            "followers": int(user.get("followers") or 0),
            "recent_repos_180d": updated_recently,
            "stars_total_recent_set": stars_total,
            "account_years": round(account_years, 1),
            "deployment_config_repos": deployment_repo_hits,
            "deployment_config_hits": deployment_file_hits,
            "deployment_scan_sample_size": scanned_repos,
        },
    }


def _interpret_leetcode(stats: dict[str, int]) -> dict[str, Any]:
    total = stats["total_solved"]
    easy = stats["easy"]
    medium = stats["medium"]
    hard = stats["hard"]

    if total <= 0:
        return {"provided": False}

    medium_hard = medium + hard
    hard_ratio = hard / max(total, 1)
    medium_hard_ratio = medium_hard / max(total, 1)

    seriousness = "low"
    if total >= 250 and medium_hard_ratio >= 0.45:
        seriousness = "high"
    elif total >= 120 and medium_hard_ratio >= 0.35:
        seriousness = "medium"

    notes = [
        f"LeetCode solved: {total} (Easy {easy}, Medium {medium}, Hard {hard}).",
    ]
    if medium_hard_ratio >= 0.45:
        notes.append("Strong medium/hard distribution suggests deeper algorithm practice.")
    elif hard_ratio < 0.05 and total >= 150:
        notes.append("Large solved count but low hard-problem exposure.")

    return {
        "provided": True,
        "seriousness": seriousness,
        "stats": stats,
        "reasoning_notes": notes,
    }


def _unique(items: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for item in items:
        normalized = str(item or "").strip()
        if not normalized:
            continue
        key = normalized.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(normalized)
    return out


async def build_evidence_summary(
    resume_text: str,
    github_username: str | None = None,
    leetcode_stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    github_username = str(github_username or "").strip()
    normalized_leetcode = _normalize_leetcode_stats(leetcode_stats)
    github = await _fetch_github_evidence(github_username)
    leetcode = _interpret_leetcode(normalized_leetcode)
    claims = _extract_claim_signals(resume_text)

    github_signals = {str(item).strip() for item in github.get("tech_signals", []) if str(item).strip()}
    verified_strengths: list[str] = []
    suspicious_claims: list[str] = []

    for claim in sorted(claims):
        if claim in github_signals:
            verified_strengths.append(f"Resume claim `{claim}` is reflected in GitHub activity.")
            continue
        if claim in {"Kubernetes", "Docker", "Terraform", "AWS", "GCP", "Azure"} and github.get("provided"):
            suspicious_claims.append(f"Resume claims `{claim}` but GitHub metadata shows limited deployment/infrastructure evidence.")

    if leetcode.get("provided"):
        seriousness = leetcode.get("seriousness", "low")
        if seriousness in {"medium", "high"}:
            verified_strengths.append("LeetCode distribution suggests sustained DSA practice.")
        else:
            suspicious_claims.append("LeetCode record exists but depth appears limited; validate algorithm fluency live.")

    if github.get("provided") and github.get("project_seriousness") in {"medium", "high"}:
        verified_strengths.append(
            f"GitHub activity indicates {github.get('project_seriousness')} project seriousness with {github.get('consistency')} consistency."
        )

    signal_count = len(verified_strengths) + len(suspicious_claims)
    confidence_level = "low"
    if signal_count >= 4:
        confidence_level = "high"
    elif signal_count >= 2:
        confidence_level = "medium"

    confidence_reasons: list[str] = []
    if github.get("provided") and github.get("status") == "verified":
        confidence_reasons.append("GitHub profile activity was verified.")
    if leetcode.get("provided"):
        confidence_reasons.append("LeetCode stats were provided by candidate input.")
    if not confidence_reasons:
        confidence_reasons.append("No external coding activity evidence was provided.")

    reasoning_notes = _unique(
        [*github.get("reasoning_notes", []), *leetcode.get("reasoning_notes", []), *confidence_reasons]
    )

    return {
        "provided": bool(github_username or normalized_leetcode["total_solved"] > 0),
        "github": github,
        "leetcode": leetcode,
        "verified_strengths": _unique(verified_strengths)[:6],
        "suspicious_claims": _unique(suspicious_claims)[:6],
        "confidence_level": confidence_level,
        "confidence_reasoning": confidence_reasons[:3],
        "reasoning_notes": reasoning_notes[:8],
    }
