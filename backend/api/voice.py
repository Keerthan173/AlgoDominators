from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(prefix="/api/voice", tags=["voice"])


class VoiceTranscribeRequest(BaseModel):
    text: str


@router.post("/transcribe")
async def transcribe_voice(payload: VoiceTranscribeRequest):
    return {"transcript": payload.text, "provider": "mock-whisper"}
