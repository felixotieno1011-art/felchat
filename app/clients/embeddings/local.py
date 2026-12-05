import asyncio
import threading

from app.core.config import settings

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                from fastembed import TextEmbedding
                _model = TextEmbedding(settings.HF_EMBEDDING_MODEL)
    return _model


def embed_sync(text: str) -> list[float]:
    return next(iter(_get_model().embed([text]))).tolist()


async def embed_async(text: str) -> list[float] | None:
    try:
        return await asyncio.to_thread(embed_sync, text)
    except Exception:
        return None
