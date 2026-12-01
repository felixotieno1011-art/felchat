import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import datetime
import httpx
from sqlalchemy import delete
from sentence_transformers import SentenceTransformer
from app.core.db import SessionLocal
from app.rag.models import Document


async def main():
    end_date = datetime.datetime.now(datetime.timezone.utc)
    start_date = end_date - datetime.timedelta(days=90)
    start_str = start_date.strftime("%Y-%m-%dT%H:%M:%S.000")
    end_str = end_date.strftime("%Y-%m-%dT%H:%M:%S.000")

    print(f"1. Fetching recent CVEs from NIST ({start_date.date()} to {end_date.date()})...")
    url = (
        "https://services.nvd.nist.gov/rest/json/cves/2.0"
        f"?pubStartDate={start_str}&pubEndDate={end_str}&resultsPerPage=500"
    )
    async with httpx.AsyncClient(timeout=120.0) as client:
        res = await client.get(url)
        if res.status_code != 200:
            print(f"   NVD API failed: {res.status_code}. Existing data left untouched.")
            return
        vulns = res.json().get("vulnerabilities", [])
    if not vulns:
        print("   No CVEs returned. Existing data left untouched.")
        return
    print(f"   Found {len(vulns)} recent CVEs.")

    print("2. Loading local embedding model...")
    model = SentenceTransformer("BAAI/bge-small-en-v1.5")

    print("3. Embedding...")
    docs = []
    for i, item in enumerate(vulns):
        cve = item["cve"]
        cve_id = cve["id"]
        desc = next((d["value"] for d in cve["descriptions"] if d["lang"] == "en"), "No description.")
        try:
            vector = model.encode(desc).tolist()
            docs.append(Document(source="NVD", title=cve_id, chunk_text=desc, embedding=vector))
        except Exception as e:
            print(f"   Skipping {cve_id}: {e}")
        if (i + 1) % 50 == 0:
            print(f"   Processed {i + 1}/{len(vulns)}")

    print("4. Swapping data (single transaction, Portfolio data preserved)...")
    async with SessionLocal() as db:
        async with db.begin():
            await db.execute(delete(Document).where(Document.source == "NVD"))
            db.add_all(docs)
    print(f"✅ Ingested {len(docs)} CVEs.")


if __name__ == "__main__":
    asyncio.run(main())
