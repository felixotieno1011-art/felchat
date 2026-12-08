import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import asyncio
import datetime
import httpx
from sqlalchemy import delete
from app.clients.embeddings.local import embed_sync
from app.core.db import SessionLocal
from app.rag.models import Document

NVD_URL = "https://services.nvd.nist.gov/rest/json/cves/2.0"
DAYS = 90
PAGE_SIZE = 2000
MAX_CVES = 3000
API_KEY = os.environ.get("NVD_API_KEY", "")  # optional, makes paging much faster
PAUSE = 1 if API_KEY else 7  # NVD allows 5 requests per 30s without a key


async def fetch_page(client, params, tries=4):
    headers = {"apiKey": API_KEY} if API_KEY else {}
    for attempt in range(tries):
        try:
            res = await client.get(NVD_URL, params=params, headers=headers)
        except httpx.HTTPError as e:
            print(f"   Network error: {e}")
            await asyncio.sleep(5 * (attempt + 1))
            continue
        if res.status_code == 200:
            return res.json()
        if res.status_code in (403, 429, 503):
            wait = 10 * (attempt + 1)
            print(f"   NVD returned {res.status_code}, retrying in {wait}s...")
            await asyncio.sleep(wait)
            continue
        print(f"   NVD API failed: {res.status_code}")
        return None
    return None


async def main():
    end = datetime.datetime.now(datetime.timezone.utc)
    start = end - datetime.timedelta(days=DAYS)
    base = {
        "pubStartDate": start.strftime("%Y-%m-%dT%H:%M:%S.000"),
        "pubEndDate": end.strftime("%Y-%m-%dT%H:%M:%S.000"),
        "resultsPerPage": PAGE_SIZE,
    }

    print(f"1. Fetching CVEs from NVD ({start.date()} to {end.date()})...")
    vulns = []
    start_index = 0
    async with httpx.AsyncClient(timeout=120.0) as client:
        while True:
            data = await fetch_page(client, {**base, "startIndex": start_index})
            if data is None:
                if not vulns:
                    print("   Nothing fetched. Existing data left untouched.")
                    return
                print("   A page failed; continuing with what was fetched.")
                break
            page = data.get("vulnerabilities", [])
            total = data.get("totalResults", 0)
            vulns.extend(page)
            start_index += len(page)
            print(f"   Fetched {len(vulns)}/{min(total, MAX_CVES)} (NVD total: {total})")
            if not page or start_index >= total or len(vulns) >= MAX_CVES:
                break
            await asyncio.sleep(PAUSE)

    print("2. Embedding...")
    seen = set()
    docs = []
    for i, item in enumerate(vulns[:MAX_CVES]):
        cve = item["cve"]
        cve_id = cve["id"]
        if cve_id in seen:
            continue
        seen.add(cve_id)
        desc = next((d["value"] for d in cve.get("descriptions", []) if d.get("lang") == "en"), "")
        if not desc or desc.startswith("** REJECT **"):
            continue
        published = (cve.get("published") or "")[:10]
        text = f"{desc} (Published: {published})" if published else desc
        try:
            docs.append(Document(source="NVD", title=cve_id, chunk_text=text, embedding=embed_sync(desc)))
        except Exception as e:
            print(f"   Skipping {cve_id}: {e}")
        if (i + 1) % 100 == 0:
            print(f"   Processed {i + 1}/{min(len(vulns), MAX_CVES)}")

    if not docs:
        print("   No usable CVEs. Existing data left untouched.")
        return

    print("3. Swapping data (single transaction, Portfolio data preserved)...")
    async with SessionLocal() as db:
        async with db.begin():
            await db.execute(delete(Document).where(Document.source == "NVD"))
            db.add_all(docs)
    print(f"✅ Ingested {len(docs)} CVEs.")


if __name__ == "__main__":
    asyncio.run(main())
