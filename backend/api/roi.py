from fastapi import APIRouter  # type: ignore

router = APIRouter(prefix="/college", tags=["roi"])


@router.get("/roi")
async def college_roi():
    return {
        "next_semester_targets": [
            {
                "college": "NIT Trichy",
                "roi_score": 9.1,
                "reason": "High interview conversion with strong backend candidates",
            },
            {
                "college": "IIIT Hyderabad",
                "roi_score": 8.7,
                "reason": "Best signal on systems and distributed engineering",
            },
            {
                "college": "PSG Tech",
                "roi_score": 8.2,
                "reason": "Good fit for applied product engineering roles",
            },
        ]
    }