import asyncio
import json
import os
from pathlib import Path
from typing import Any
from urllib import error, request

from dotenv import load_dotenv  # type: ignore

ENV_PATH = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(dotenv_path=ENV_PATH)

CEREBRAS_BASE_URL = os.getenv("CEREBRAS_BASE_URL", "https://api.cerebras.ai/v1")


def _extract_json(text: str) -> dict[str, Any] | None:
    cleaned = text.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        return {"data": parsed}
    except json.JSONDecodeError:
        return None


async def call_cerebras_llm(prompt: str, model: str) -> dict[str, Any]:
    api_key = os.getenv("CEREBRAS_API_KEY")
    if not api_key:
        return {"error": "Missing CEREBRAS_API_KEY"}

    def _request() -> dict[str, Any]:
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
        }
        body = json.dumps(payload).encode("utf-8")
        base = CEREBRAS_BASE_URL.rstrip("/")
        req = request.Request(
            f"{base}/chat/completions",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        with request.urlopen(req, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))

    try:
        response_json = await asyncio.to_thread(_request)
        content = response_json.get("choices", [{}])[0].get("message", {}).get("content", "")
        parsed = _extract_json(content)
        if parsed is not None:
            return parsed
        return {"text": content}
    except error.HTTPError as http_error:
        detail = http_error.read().decode("utf-8", errors="ignore") if hasattr(http_error, "read") else str(http_error)
        return {"error": f"Cerebras API error: {detail or str(http_error)}"}
    except Exception as exc:
        return {"error": f"Cerebras call failed: {exc}"}
