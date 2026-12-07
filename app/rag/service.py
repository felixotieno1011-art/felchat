import re
import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.rag.models import Document
from app.clients.embeddings.local import embed_async

logger = logging.getLogger(__name__)


async def retrieve_context(query: str, db: AsyncSession, limit: int = 3) -> str:
    # If the user asks for an exact CVE ID, do a direct SQL lookup
    cve_match = re.search(r"(CVE-\d{4}-\d{4,7})", query, re.IGNORECASE)
    if cve_match:
        cve_id = cve_match.group(1).upper()
        stmt = select(Document).where(Document.title == cve_id)
        result = await db.execute(stmt)
        doc = result.scalars().first()
        if doc:
            return f"[{doc.title}]: {doc.chunk_text}"
        return f"{cve_id} is not in the local CVE database (it only holds a limited recent subset)."

    # Skip RAG for very short messages (like "hi", "ok")
    if len(query.strip()) < 5:
        return ""

    try:
        query_vector = await embed_async(query)
        if not query_vector:
            return ""

        stmt = (
            select(Document)
            .order_by(Document.embedding.cosine_distance(query_vector))
            .where(Document.embedding.cosine_distance(query_vector) < 0.4)
            .limit(limit)
        )
        result = await db.execute(stmt)
        docs = result.scalars().all()

        if not docs:
            return ""

        context = "--- RELEVANT SECURITY KNOWLEDGE ---\n"
        for doc in docs:
            context += f"[{doc.title}]: {doc.chunk_text}\n\n"
        return context
    except Exception as e:
        logger.error(f"RAG Error: {e}")
        await db.rollback()
        return ""
