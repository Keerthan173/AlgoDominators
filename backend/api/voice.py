from fastapi import APIRouter, UploadFile, File  # type: ignore
from backend.services.groq_service import transcribe_audio  # type: ignore

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/transcribe")
async def transcribe_voice(audio_file: UploadFile = File(...)):
    if not audio_file.filename:
        return {"error": "No filename provided"}

    content = await audio_file.read()
    transcript = await transcribe_audio(content, audio_file.filename)
    return {"transcript": transcript, "provider": "groq-whisper"}
