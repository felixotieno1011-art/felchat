from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from app.auth.routes import router as auth_router
from app.chat.routes import router as chat_router
from app.logs.routes import router as logs_router
from app.account.routes import router as account_router
from app.core.redis import close_redis
import logging

logger = logging.getLogger(__name__)
BASE_DIR = Path(__file__).resolve().parent.parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await close_redis()


app = FastAPI(title="FelChat API", version="1.0.0", lifespan=lifespan)

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(logs_router)
app.include_router(account_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


@app.get("/")
async def serve_index():
    return FileResponse(str(BASE_DIR / "static" / "index.html"))


@app.get("/manifest.json")
async def manifest():
    return FileResponse(str(BASE_DIR / "static" / "manifest.json"), media_type="application/manifest+json")


@app.get("/sw.js")
async def service_worker():
    return FileResponse(str(BASE_DIR / "static" / "sw.js"), media_type="application/javascript")


@app.get("/.well-known/assetlinks.json")
async def assetlinks():
    return FileResponse(str(BASE_DIR / "static" / "assetlinks.json"), media_type="application/json")
