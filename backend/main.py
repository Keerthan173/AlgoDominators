from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.analytics import router as analytics_router
from backend.api.auth import router as auth_router
from backend.api.company import router as company_router
from backend.api.evaluate import router as evaluate_router
from backend.api.health import router as health_router
from backend.api.interview import live_router as interview_live_router
from backend.api.interview import router as interview_router
from backend.api.questions import router as questions_router
from backend.api.report import router as report_router
from backend.api.roi import router as roi_router
from backend.api.resume import router as resume_router
from backend.api.voice import router as voice_router
from backend.db import init_db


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
