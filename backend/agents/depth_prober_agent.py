from backend.agents.schemas import DepthProberSchema  # type: ignore
from backend.services.groq_service import fast_call  # type: ignore


async def generate_depth_probe(question: str, candidate_answer: str) -> dict:
    prompt = (
        "You are DepthProberAgent, a senior systems engineer interrogating a candidate's answer for technical flaws.\n"
        "Generate exactly ONE highly specific, advanced technical follow-up question that exposes the limits of their proposed solution.\n"
        "Focus on: what happens during network partitions, disk IO saturation, garbage collection pauses, split-brain scenarios, or sudden 100x traffic spikes.\n"
        "Do not ask generic questions (e.g. 'how do you scale it?'). Ask targeted questions (e.g. 'How does your locking mechanism behave when a node dies holding the lock?').\n"
        "Return EXACTLY THIS JSON format and nothing else: {\"follow_up_question\": \"your difficult question...\"}\n\n"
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
