import os, re, asyncio, json
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import database
from engine import worker

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / "config.env")
API_KEY = os.getenv("API_KEY", "").strip()
MAX_LINKS = int(os.getenv("MAX_LINKS_PER_BATCH", "100"))

app = FastAPI(title="YT Downloader API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def auth(x_api_key: str | None):
    if not API_KEY or API_KEY == "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET":
        raise HTTPException(503, "API_KEY belum dikonfigurasi di server/config.env")
    if not x_api_key or not __import__("hmac").compare_digest(x_api_key, API_KEY):
        raise HTTPException(401, "API key tidak valid")

def valid_youtube_url(raw):
    try:
        p = urlparse(raw.strip())
        host = (p.hostname or "").lower()
        allowed = {"youtube.com","www.youtube.com","m.youtube.com","music.youtube.com","youtu.be","www.youtu.be"}
        if p.scheme not in ("http","https") or host not in allowed: return False
        if host.endswith("youtu.be"): return bool(re.fullmatch(r"/[\\w-]{11}",p.path))
        if p.path == "/watch": return bool(re.fullmatch(r"[\\w-]{11}",parse_qs(p.query).get("v",[""])[0]))
        return bool(re.fullmatch(r"/(shorts|embed|live)/[\\w-]{11}",p.path))
    except Exception: return False

class Batch(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=100)
    format: str = Field(pattern="^(mp3|mp4)$")

@app.on_event("startup")
async def startup():
    database.init_db()
    app.state.worker_task = asyncio.create_task(worker())

@app.on_event("shutdown")
async def shutdown():
    task = getattr(app.state, "worker_task", None)
    if task: task.cancel()

@app.get("/api/health")
def health(x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    return {"ok": True, "service": "yt-downloader", "version": "1.0.0"}

@app.post("/api/jobs")
def create_jobs(body: Batch, x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    if len(body.urls) > MAX_LINKS: raise HTTPException(400, f"Maksimal {MAX_LINKS} link per batch")
    clean = list(dict.fromkeys(u.strip() for u in body.urls))
    invalid = [u for u in clean if not valid_youtube_url(u)]
    if invalid: raise HTTPException(400, "Ada URL YouTube yang tidak valid: " + invalid[0][:160])
    ids = database.add_jobs([{"url":u,"format":body.format} for u in clean])
    return {"created":len(ids), "job_ids":ids}

@app.get("/api/jobs")
def jobs(x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    return {"jobs":database.list_jobs()}

@app.get("/api/jobs/{jid}")
def job(jid: str, x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    item = database.get_job(jid)
    if not item: raise HTTPException(404, "Job tidak ditemukan")
    return item

@app.post("/api/jobs/{jid}/cancel")
def cancel(jid: str, x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    if not database.cancel_job(jid): raise HTTPException(409, "Job tidak dapat dibatalkan")
    return {"ok":True}

@app.post("/api/jobs/{jid}/retry")
def retry(jid: str, x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    if not database.retry_job(jid): raise HTTPException(409, "Hanya download gagal yang dapat diulang")
    return {"ok":True}

@app.get("/api/search")
async def search(q: str, x_api_key: str | None = Header(default=None)):
    auth(x_api_key)
    q = q.strip()
    if not q or len(q)>180: raise HTTPException(400,"Kata kunci kosong atau terlalu panjang")
    proc = await asyncio.create_subprocess_exec(
        "yt-dlp","--no-warnings","--skip-download","--dump-single-json",
        "--flat-playlist","ytsearch5:"+q, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    out, err = await proc.communicate()
    if proc.returncode: raise HTTPException(502,err.decode("utf-8","replace")[-400:])
    try: data=json.loads(out.decode("utf-8","replace"))
    except Exception: raise HTTPException(502,"Hasil pencarian tidak dapat dibaca")
    results=[]
    for x in (data.get("entries") or [])[:5]:
        vid=x.get("id")
        if vid and re.fullmatch(r"[\\w-]{11}",vid):
            results.append({"url":"https://www.youtube.com/watch?v="+vid,
                            "title":x.get("title") or "Video YouTube",
                            "duration":x.get("duration")})
    return {"results":results}
