import json, os, sqlite3, time, uuid, re
from pathlib import Path
from cryptography.fernet import Fernet
from dotenv import load_dotenv

import sys

if not getattr(sys, "frozen", False):
    load_dotenv(Path.cwd() / ".env")
HOME = Path(os.getenv("NEXUS_HOME", Path.home() / ".nexus-agent")).resolve()
HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
if os.name != "nt":
    HOME.chmod(0o700)
key = HOME / "vault.key"
if not key.exists():
    with os.fdopen(
        os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as f:
        f.write(Fernet.generate_key())
vault = Fernet(key.read_bytes())
db = sqlite3.connect(HOME / "local.db", check_same_thread=False, isolation_level=None)
db.row_factory = sqlite3.Row
db.executescript("""
PRAGMA journal_mode=WAL;
PRAGMA secure_delete=ON;
CREATE TABLE IF NOT EXISTS items(kind TEXT,id TEXT PRIMARY KEY,project TEXT,updated REAL,data TEXT);
CREATE INDEX IF NOT EXISTS by_project ON items(kind,project,updated);
CREATE TABLE IF NOT EXISTS secrets(id TEXT PRIMARY KEY, data BLOB);
CREATE TABLE IF NOT EXISTS history(seq INTEGER PRIMARY KEY,project TEXT,path TEXT,action TEXT,at REAL,previous BLOB);
""")


def uid():
    return uuid.uuid4().hex


def save(kind, item):
    item["updated"] = time.time()
    db.execute(
        "INSERT INTO items VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET updated=excluded.updated,data=excluded.data WHERE items.kind=excluded.kind AND items.project=excluded.project",
        (kind, item["id"], item.get("project", ""), item["updated"], json.dumps(item)),
    )
    return item


def get(kind, id):
    row = db.execute(
        "SELECT data FROM items WHERE kind=? AND id=?", (kind, id)
    ).fetchone()
    if not row:
        raise ValueError("Item not found")
    return json.loads(row[0])


def items(kind, project="", limit=10000):
    return [
        json.loads(r[0])
        for r in db.execute(
            "SELECT data FROM items WHERE kind=? AND project=? ORDER BY updated DESC LIMIT ?",
            (kind, project, limit),
        )
    ]


def remove(kind, id):
    db.execute("DELETE FROM items WHERE kind=? AND id=?", (kind, id))


def secret(id):
    row = db.execute("SELECT data FROM secrets WHERE id=?", (id,)).fetchone()
    return json.loads(vault.decrypt(row[0])) if row else {}


def store_secret(id, values):
    db.execute(
        "INSERT OR REPLACE INTO secrets VALUES(?,?)",
        (id, vault.encrypt(json.dumps(values).encode())),
    )


def sanitize(obj):
    # Apply redaction to data only. Keep JSON field names, numbers and types intact.
    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, str):
            return redact(x, values)
        return x

    values = credentials()
    return walk(obj)


def credentials():
    values = set()
    for row in db.execute("SELECT id FROM secrets"):
        v = secret(row[0])
        for x in [v.get("key"), *v.get("headers", {}).values()]:
            if x:
                values.add(x)
    return sorted(values, key=len, reverse=True)


def redact(s, values=None):
    for value in credentials() if values is None else values:
        s = s.replace(value, "[redacted]")
    return re.sub(
        r'(?i)(bearer\s+|(?:api[_-]?key|password|access_token)\s*[:=]\s*["\x27]?)[^"\x27\s,}]+',
        r"\1[redacted]",
        s,
    )


if not items("project"):
    save("project", dict(id=uid(), name="Personal"))
if not items("prefs"):
    save(
        "prefs",
        dict(
            id="prefs",
            theme="light",
            accent="#007aff",
            motion=True,
            glass=True,
            iterations=12,
            retention=0,
            terminal=True,
            research=True,
            writes=True,
            memory=True,
            provider="local",
            mode="Agent",
            project=items("project")[0]["id"],
        ),
    )


def prefs():
    return get("prefs", "prefs")


def memories(pid):
    days = prefs()["retention"]
    if days:
        db.execute(
            "DELETE FROM items WHERE kind='memory' AND updated<?",
            (time.time() - days * 86400,),
        )
    return items("memory", pid)


def root(pid):
    get("project", pid)
    p = HOME / "projects" / pid
    if p.is_symlink() or p.parent.is_symlink():
        raise ValueError("Invalid project directory")
    p.mkdir(parents=True, exist_ok=True)
    return p


def snapshot(pid, path, action, previous=None):
    db.execute(
        "INSERT INTO history(project,path,action,at,previous) VALUES(?,?,?,?,?)",
        (pid, path, action, time.time(), previous),
    )


def history(pid):
    return [
        dict(r)
        for r in db.execute(
            "SELECT seq,path,action,at,previous IS NOT NULL AS restorable FROM history WHERE project=? ORDER BY seq DESC LIMIT 300",
            (pid,),
        )
    ]
