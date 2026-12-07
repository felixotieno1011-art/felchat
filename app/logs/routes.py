from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.logs.service import analyze_log_file
from app.account.service import record_activity
from app.clients.llm.groq import llm_client
from app.security.ratelimit import check_rate_limit
import logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/logs", tags=["logs"])

MAX_FILE_SIZE = 5 * 1024 * 1024
CHUNK_SIZE = 64 * 1024


async def log_rate_limit(current_user: User = Depends(get_current_user)):
    await check_rate_limit(f"logs:{current_user.id}", limit=5, window=300)


@router.post("/analyze", dependencies=[Depends(log_rate_limit)])
async def analyze_log(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith((".log", ".txt")):
        await file.close()
        raise HTTPException(
            status_code=400,
            detail="Only .log or .txt files allowed",
        )

    content = bytearray()

    try:
        while True:
            remaining = MAX_FILE_SIZE + 1 - len(content)

            chunk = await file.read(min(CHUNK_SIZE, remaining))

            if not chunk:
                break

            content.extend(chunk)

            if len(content) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=413,
                    detail="File too large. Maximum size is 5MB.",
                )
    finally:
        await file.close()

    text = content.decode("utf-8", errors="ignore")

    report = analyze_log_file(text)

    if report["total_lines"] == 0:
        raise HTTPException(status_code=400, detail="File is empty")

    system_prompt = (
        "You are FelChat, a cybersecurity analyst. "
        "Explain these log findings and highlight any brute-force successes."
    )

    user_prompt = f"Findings:\n{report}"

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        ai_analysis = await llm_client.chat(messages)

        user_id = getattr(current_user, "id", None)
        if user_id is not None:
            await record_activity(
                user_id,
                "log",
                f"Log analysis: {file.filename}",
                f"Findings: {report}\n\nSummary: {ai_analysis}",
            )

        return {
            "report": report,
            "ai_analysis": ai_analysis,
        }

    except Exception as e:
        logger.error("Groq Log Analysis Error: %s", str(e))

        return {
            "report": report,
            "ai_analysis": "Could not generate AI summary at this time.",
        }
