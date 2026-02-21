from contextlib import asynccontextmanager
from pathlib import Path
import sys

from fastapi import FastAPI  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore

# Ensure `backend.*` imports work when launched from inside `backend/` (e.g. `uvicorn main:app`).
if __package__ in (None, ""):  # type: ignore
    sys.path.append(str(Path(__file__).resolve().parent.parent))

from backend.api.analytics import router as analytics_router  # type: ignore
from backend.api.auth import router as auth_router  # type: ignore
from backend.api.company import router as company_router  # type: ignore
from backend.api.evaluate import router as evaluate_router  # type: ignore
from backend.api.health import router as health_router  # type: ignore
from backend.api.sessions import live_router as interview_live_router  # type: ignore
from backend.api.sessions import router as interview_router  # type: ignore
from backend.api.questions import router as questions_router  # type: ignore
from backend.api.report import router as report_router  # type: ignore
from backend.api.roi import router as roi_router  # type: ignore
from backend.api.resume import router as resume_router  # type: ignore
from backend.api.voice import router as voice_router  # type: ignore
from backend.db import init_db  # type: ignore


@asynccontextmanager
async def lifespan(_: FastAPI):
    await init_db()
    yield


app = FastAPI(title="InterviewAI Backend", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(analytics_router)
app.include_router(company_router)
app.include_router(evaluate_router)
app.include_router(resume_router)
app.include_router(questions_router)
app.include_router(interview_router)
app.include_router(report_router)
app.include_router(roi_router)
app.include_router(voice_router)
app.include_router(interview_live_router)
