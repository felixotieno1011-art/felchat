import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import httpx
from sqlalchemy import delete
from app.clients.embeddings.local import embed_sync
from app.core.db import SessionLocal
from app.rag.models import Document

REPOS = [
    "felixotieno1011-art/zero-trust-gateway",
    "felixotieno1011-art/cloud-native-siem",
    "felixotieno1011-art/recon-platform",
    "felixotieno1011-art/honeypot-factory",
    "felixotieno1011-art/felchat",
]


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        if end >= len(text):
            break
        start = end - overlap
    return chunks


async def main():
    print("1. Fetching project READMEs from GitHub...")
    docs = []
    async with httpx.AsyncClient(timeout=30.0) as client:
        for repo in REPOS:
            url = f"https://raw.githubusercontent.com/{repo}/main/README.md"
            res = await client.get(url)
            if res.status_code != 200:
                print(f"   Could not fetch {repo} ({res.status_code})")
                continue
            print(f"   Fetched {repo}")
            for chunk in chunk_text(res.text):
                docs.append(Document(
                    source="Portfolio",
                    title=repo.split("/")[-1],
                    chunk_text=chunk,
                    embedding=embed_sync(chunk),
                ))

    if not docs:
        print("   Nothing fetched. Existing portfolio data left untouched.")
        return

    print("2. Swapping data (single transaction)...")
    async with SessionLocal() as db:
        async with db.begin():
            await db.execute(delete(Document).where(Document.source == "Portfolio"))
            db.add_all(docs)
    print(f"✅ Ingested {len(docs)} portfolio chunks.")


if __name__ == "__main__":
    asyncio.run(main())
