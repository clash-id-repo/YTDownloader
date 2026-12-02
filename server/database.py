import sqlite3, time, uuid, os
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "data" / "queue.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def connect():
    c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA busy_timeout=30000")
    return c

def init_db():
    with connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, url TEXT NOT NULL, format TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued', title TEXT DEFAULT '',
            percent REAL DEFAULT 0, speed TEXT DEFAULT '', eta TEXT DEFAULT '',
            downloaded TEXT DEFAULT '', total TEXT DEFAULT '', file_path TEXT DEFAULT '',
            error TEXT DEFAULT '', created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL
        )""")
        c.execute("CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status,created_at)")
        c.execute("UPDATE jobs SET status='queued', percent=0, speed='', eta='' WHERE status='processing'")

def add_jobs(items):
    now = int(time.time())
    ids = []
    with connect() as c:
        for item in items:
            jid = uuid.uuid4().hex
            c.execute("INSERT INTO jobs(id,url,format,status,created_at,updated_at) VALUES(?,?,?,'queued',?,?)",
                      (jid, item["url"], item["format"], now, now))
            ids.append(jid)
    return ids

def get_job(jid):
    with connect() as c:
        row = c.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        return dict(row) if row else None

def list_jobs(limit=200):
    with connect() as c:
        return [dict(r) for r in c.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))]

def next_job():
    with connect() as c:
        row = c.execute("SELECT * FROM jobs WHERE status='queued' ORDER BY created_at LIMIT 1").fetchone()
        if not row: return None
        c.execute("UPDATE jobs SET status='processing',updated_at=? WHERE id=?", (int(time.time()), row["id"]))
        return dict(row)

def update_job(jid, **fields):
    allowed = {"status","title","percent","speed","eta","downloaded","total","file_path","error"}
    fields = {k:v for k,v in fields.items() if k in allowed}
    if not fields: return
    fields["updated_at"] = int(time.time())
    sql = ",".join(f"{k}=?" for k in fields)
    with connect() as c:
        c.execute(f"UPDATE jobs SET {sql} WHERE id=?", (*fields.values(), jid))

def cancel_job(jid):
    with connect() as c:
        cur = c.execute("UPDATE jobs SET status='cancel_requested',updated_at=? WHERE id=? AND status IN ('queued','processing')",
                        (int(time.time()), jid))
        if cur.rowcount:
            c.execute("UPDATE jobs SET status='cancelled' WHERE id=? AND status='queued'", (jid,))
        return bool(cur.rowcount)

def retry_job(jid):
    with connect() as c:
        cur = c.execute("UPDATE jobs SET status='queued',percent=0,error='',updated_at=? WHERE id=? AND status='failed'",
                        (int(time.time()), jid))
        return bool(cur.rowcount)

def is_cancel_requested(jid):
    j = get_job(jid)
    return bool(j and j["status"] == "cancel_requested")
