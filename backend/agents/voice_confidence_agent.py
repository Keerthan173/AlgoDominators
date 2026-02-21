from backend.agents.schemas import VoiceConfidenceSchema  # type: ignore


async def analyze_voice_confidence(transcript_text: str) -> dict:
    text = (transcript_text or "").strip()
    if not text:
        return VoiceConfidenceSchema().model_dump()

    word_count = len([part for part in text.split() if part])
    confidence_score = 0.7 if word_count > 30 else 0.5
    hesitation = "low" if word_count > 30 else "medium"
    misalignment = "low" if "I don't know" not in text.lower() else "medium"

    return VoiceConfidenceSchema(
        confidence_score=confidence_score,
        hesitation=hesitation,
        misalignment_detection=misalignment,
    ).model_dump()
