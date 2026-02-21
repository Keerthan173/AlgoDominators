import asyncio
import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv  # type: ignore
from groq import Groq  # type: ignore

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_PATH)


GROQ_BASE_URL = "https://api.groq.com/openai/v1"
MODEL_FALLBACKS = {
    "llama3-70b-8192": "llama-3.3-70b-versatile",
    "llama3-8b-8192": "llama-3.1-8b-instant",
}


def _extract_json(text: str) -> dict[str, Any] | None:
    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()  # type: ignore

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        return {"data": parsed}
    except json.JSONDecodeError:
        return None


async def call_llm(prompt: str, model: str = "llama3-70b-8192") -> dict[str, Any]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return {"error": "Missing GROQ_API_KEY"}

    return await _call_with_groq(api_key=api_key, prompt=prompt, model=model)


async def _call_with_groq(api_key: str, prompt: str, model: str) -> dict[str, Any]:
    client_base_url = GROQ_BASE_URL.removesuffix("/openai/v1")
    client = Groq(api_key=api_key, base_url=client_base_url)

    try:
        completion = await asyncio.to_thread(
            client.chat.completions.create,
            model=model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
        )
        content = completion.choices[0].message.content or ""

        parsed = _extract_json(content)
        if parsed is not None:
            return parsed

        return {"text": content}
    except Exception as error:
        error_text = str(error)
        if "model_decommissioned" in error_text and model in MODEL_FALLBACKS:
            fallback_model = MODEL_FALLBACKS[model]
            try:
                completion = await asyncio.to_thread(
                    client.chat.completions.create,
                    model=fallback_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.2,
                )
                content = completion.choices[0].message.content or ""
                parsed = _extract_json(content)
                if parsed is not None:
                    return parsed
                return {"text": content}
            except Exception as fallback_error:
                return {"error": str(fallback_error)}

        return {"error": error_text}


async def fast_call(prompt: str) -> dict[str, Any]:
    return await call_llm(prompt=prompt, model="llama3-8b-8192")


async def transcribe_audio(file_bytes: bytes, filename: str) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return "Error: Missing GROQ_API_KEY"

    client = Groq(api_key=api_key)
    try:
        transcription = await asyncio.to_thread(
            client.audio.transcriptions.create,
            file=(filename, file_bytes),
            model="whisper-large-v3",
            response_format="text",
        )
        return str(transcription)
    except Exception as error:
        return f"Transcription error: {str(error)}"
