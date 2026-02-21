from backend.agents.schemas import DepthProberSchema  # type: ignore
from backend.services.groq_service import fast_call  # type: ignore


async def generate_depth_probe(question: str, candidate_answer: str) -> dict:
    prompt = (
        "You are a friendly technical interviewer listening to a candidate's answer.\n"
        "Generate exactly ONE short, conversational follow-up question that asks them to elaborate on a specific detail or clarify a minor edge case.\n"
        "Do not interrogate them. Keep it under 2 sentences.\n"
        "Do not ask overly generic questions. Focus on practical implications instead of hypothetical extreme failures.\n"
        "Return EXACTLY THIS JSON format and nothing else: {\"follow_up_question\": \"your question...\"}\n\n"
        f"Original Context Question: {question}\n"
        f"Candidate's Current Answer: {candidate_answer}"
    )

    result = await fast_call(prompt)
    fallback = DepthProberSchema(
        follow_up_question="Can you explain the trade-offs and failure modes of your approach in production?"
    ).model_dump()

    if "error" in result:
        return fallback

    try:
        return DepthProberSchema.model_validate(result).model_dump()
    except Exception:
        return fallback
