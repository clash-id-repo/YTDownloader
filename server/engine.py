import asyncio, json, os, re, time
from pathlib import Path
from database import next_job, update_job, is_cancel_requested

DOWNLOAD_DIR = Path(os.getenv("DOWNLOAD_DIR", str(Path.home() / "storage/downloads/YTDownloader")))
MAX_HEIGHT = int(os.getenv("MAX_HEIGHT", "720"))
active_proc = None

def safe_filename(s):
    return re.sub(r'[\\/:*?"<>|]+', "_", s or "youtube_download")[:140].strip(" .") or "youtube_download"

def command(job, folder):
    template = str(folder / "%(title).140B [%(id)s].%(ext)s")
    args = [
        "yt-dlp", "--no-warnings", "--no-color", "--newline", "--progress",
        "--progress-delta", "1", "--no-playlist",
        "--progress-template",
        "download:PROGRESS:%(progress.percent)s|%(progress.speed)s|%(progress.eta)s|%(progress.downloaded_bytes)s|%(progress.total_bytes_estimate)s",
        "--print", "after_move:__FILE__%(filepath)s",
        "-o", template
    ]
    if job["format"] == "mp3":
        args += ["-f", "bestaudio/best", "-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        args += ["-f", f"bestvideo[height<={MAX_HEIGHT}]+bestaudio/best[height<={MAX_HEIGHT}]", "--merge-output-format", "mp4"]
    args.append(job["url"])
    return args

def human_bytes(value):
    try: n = float(value)
    except (TypeError, ValueError): return "—"
    if n <= 0: return "—"
    for unit in ("B","KB","MB","GB","TB"):
        if n < 1024 or unit == "TB": return f"{n:.1f} {unit}"
        n /= 1024

def human_eta(value):
    try: n = max(0, int(float(value)))
    except (TypeError, ValueError): return "Menghitung..."
    h, rem = divmod(n, 3600); m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

async def worker():
    global active_proc
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    while True:
        job = next_job()
        if not job:
            await asyncio.sleep(1)
            continue
        folder = DOWNLOAD_DIR
        output = None
        try:
            active_proc = await asyncio.create_subprocess_exec(
                *command(job, folder), stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT, limit=1024*1024
            )
            update_job(job["id"], status="processing")
            while True:
                if is_cancel_requested(job["id"]):
                    if active_proc.returncode is None: active_proc.terminate()
                    await active_proc.wait()
                    update_job(job["id"], status="cancelled")
                    break
                line = await active_proc.stdout.readline()
                if not line: break
                s = line.decode("utf-8", "replace").strip()
                fm = re.search(r"__FILE__(.+)$", s)
                pm = re.search(r"PROGRESS:([^\r\n]*)", s)
                if fm:
                    output = fm.group(1).strip()
                elif pm:
                    p = pm.group(1).split("|")
                    if len(p) >= 3:
                        try: pct = float(p[0]) if p[0] not in ("NA","None","") else 0
                        except ValueError: pct = 0
                        update_job(job["id"], percent=max(0,min(100,pct)),
                                   speed=human_bytes(p[1])+"/s" if p[1] not in ("NA","None","") else "Menghitung...",
                                   eta=human_eta(p[2]),
                                   downloaded=human_bytes(p[3]) if len(p)>3 else "—",
                                   total=human_bytes(p[4]) if len(p)>4 else "—")
            code = await active_proc.wait()
            if get_status_cancelled(job["id"]): continue
            if code != 0: raise RuntimeError(f"yt-dlp berhenti dengan kode {code}")
            if not output or not Path(output).is_file():
                candidates = [p for p in folder.iterdir() if p.is_file() and not p.name.endswith((".part",".ytdl"))]
                if candidates: output = str(max(candidates, key=lambda p:p.stat().st_mtime))
            if not output or not Path(output).is_file(): raise RuntimeError("File hasil tidak ditemukan")
            update_job(job["id"], status="completed", percent=100, file_path=output)
        except Exception as e:
            update_job(job["id"], status="failed", error=str(e)[-700:])
        finally:
            if active_proc and active_proc.returncode is None:
                active_proc.terminate()
                try: await asyncio.wait_for(active_proc.wait(), timeout=5)
                except asyncio.TimeoutError:
                    active_proc.kill(); await active_proc.wait()
            active_proc = None

def get_status_cancelled(jid):
    from database import get_job
    j = get_job(jid)
    return bool(j and j["status"] in ("cancelled","cancel_requested"))
