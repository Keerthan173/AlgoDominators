from backend.agents.schemas import DepthProberSchema
from backend.services.groq_service import fast_call


async def generate_depth_probe(question: str, candidate_answer: str) -> dict:
    prompt = (
        "You are DepthProberAgent. Generate one precise technical follow-up question to test depth. "
        "Return JSON only with key follow_up_question.\n\n"
        f"Question: {question}\n"
        f"Candidate answer: {candidate_answer}"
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
