import asyncio
import time

import httpx

from app.core.config import settings

URL = (
    "https://router.huggingface.co/hf-inference/models/"
    f"{settings.HF_EMBEDDING_MODEL}/pipeline/feature-extraction"
)


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {settings.HF_TOKEN}",
        "Content-Type": "application/json",
    }


def _clean(data) -> list[float]:
    # API returns [384 floats] or [[384 floats]]
    if data and isinstance(data[0], list):
        return data[0]
    return data


def embed_sync(text: str, retries: int = 5) -> list[float]:
    """Used by ingest scripts."""
    for attempt in range(retries):
        res = httpx.post(URL, headers=_headers(), json={"inputs": text}, timeout=60)
        if res.status_code == 200:
            return _clean(res.json())
        if res.status_code in (429, 503):
            time.sleep(3 * (attempt + 1))
            continue
        res.raise_for_status()
    raise RuntimeError("Embedding API unavailable after retries")


async def embed_async(text: str, retries: int = 3) -> list[float] | None:
    """Used by the chat route. Returns None on failure so chat still works."""
    async with httpx.AsyncClient(timeout=30) as client:
        for attempt in range(retries):
            try:
                res = await client.post(URL, headers=_headers(), json={"inputs": text})
            except httpx.HTTPError:
                return None
            if res.status_code == 200:
                return _clean(res.json())
            if res.status_code in (429, 503):
                await asyncio.sleep(2 * (attempt + 1))
                continue
            return None
    return None
