from fastapi import APIRouter, Depends  # type: ignore
from sqlalchemy import func, select  # type: ignore
from sqlalchemy.ext.asyncio import AsyncSession  # type: ignore

from backend.db import get_db_session  # type: ignore
from backend.models.entities import Interview, SessionReport  # type: ignore

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/dashboard")
async def analytics_dashboard(session: AsyncSession = Depends(get_db_session)):
    interview_count_query = await session.execute(select(func.count()).select_from(Interview))
    total_interviews = int(interview_count_query.scalar() or 0)

    completed_count_query = await session.execute(
        select(func.count()).select_from(Interview).where(Interview.status == "completed")
    )
    completed_interviews = int(completed_count_query.scalar() or 0)

    reports_query = await session.execute(select(SessionReport.report_json))
    reports = reports_query.scalars().all()

    overall_scores: list[float] = []
    hire_signals: dict[str, int] = {}
    for report in reports:
        if not isinstance(report, dict):
            continue
        score = report.get("overall_score")
        if isinstance(score, (int, float)):
            overall_scores.append(float(score))

        signal = report.get("hire_signal")
        if isinstance(signal, str) and signal.strip():
            key = signal.strip()
            hire_signals[key] = hire_signals.get(key, 0) + 1

    average_score = round(sum(overall_scores) / len(overall_scores), 2) if overall_scores else 0.0

    recent_query = await session.execute(
        select(SessionReport.interview_id, SessionReport.report_json, SessionReport.created_at)
        .order_by(SessionReport.id.desc())
        .limit(5)
    )
    recent_rows = recent_query.all()
    recent_hire_decisions = []
    for row in recent_rows:
        report = row.report_json if isinstance(row.report_json, dict) else {}
        recent_hire_decisions.append(
            {
                "interview_id": row.interview_id,
                "hire_signal": report.get("hire_signal", "Unknown"),
                "overall_score": report.get("overall_score", 0),
                "created_at": row.created_at,
            }
        )

    system_status = "healthy"
    if completed_interviews == 0:
        system_status = "warming_up"
    elif average_score < 4:
        system_status = "needs_attention"

    return {
        "total_interviews": total_interviews,
        "completed_interviews": completed_interviews,
        "average_overall_score": average_score,
        "hire_signal_breakdown": hire_signals,
        "recent_hire_decisions": recent_hire_decisions,
        "system_status": system_status,
    }