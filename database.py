import sqlite3, uuid, datetime, os
from pathlib import Path

DATA_DIR = Path(os.getenv("FRAXIMUS_DATA_DIR", str(Path(__file__).resolve().parent / "data"))).expanduser().resolve()
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB = DATA_DIR / "fraximus.db"

def conn():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA busy_timeout=30000")
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA synchronous=FULL")
    return c

def init_db():
    with conn() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, email TEXT UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL, kdf_salt TEXT NOT NULL, email_verified INTEGER DEFAULT 1, totp_enabled INTEGER DEFAULT 0, totp_secret BLOB, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS email_codes(user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE, code_hash TEXT NOT NULL, expires_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS recovery_codes(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,code_hash TEXT NOT NULL,used INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS projects(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,code TEXT NOT NULL,title TEXT NOT NULL,category TEXT NOT NULL,priority TEXT NOT NULL,status TEXT NOT NULL,description BLOB,notes BLOB,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,UNIQUE(user_id,code));
        CREATE TABLE IF NOT EXISTS photographs(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,filename TEXT,caption TEXT,ciphertext BLOB NOT NULL,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,action TEXT,detail TEXT,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS login_attempts(identity TEXT PRIMARY KEY, failures INTEGER NOT NULL DEFAULT 0, locked_until TEXT);
        """)

def create_user(username,email,pwh,salt):
    try:
        uid=str(uuid.uuid4())
        with conn() as c:
            c.execute("INSERT INTO users VALUES(?,?,?,?,?,1,0,NULL,?)",(uid,username,email,pwh,salt,datetime.datetime.now(datetime.timezone.utc).isoformat()))
        return uid
    except sqlite3.IntegrityError:
        return None

def _dict(r): return dict(r) if r else None

def get_user(identity):
    with conn() as c:
        r=c.execute("SELECT * FROM users WHERE username=? OR email=?",(identity,identity)).fetchone()
    return _dict(r)

def get_user_by_id(uid):
    with conn() as c: r=c.execute("SELECT * FROM users WHERE id=?",(uid,)).fetchone()
    return _dict(r)

def verify_user(uid):
    with conn() as c: c.execute("UPDATE users SET email_verified=1 WHERE id=?",(uid,))

def create_email_code(uid):
    import secrets, hashlib
    code=f"{secrets.randbelow(1000000):06d}"
    h=hashlib.sha256(code.encode()).hexdigest()
    expiry=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=15)).isoformat()
    with conn() as c: c.execute("INSERT OR REPLACE INTO email_codes VALUES(?,?,?)",(uid,h,expiry))
    return code

def verify_email_code(uid,code):
    import hashlib
    with conn() as c:
        r=c.execute("SELECT * FROM email_codes WHERE user_id=?",(uid,)).fetchone()
        if not r or datetime.datetime.fromisoformat(r["expires_at"])<datetime.datetime.now(datetime.timezone.utc): return False
        if hashlib.sha256(code.encode()).hexdigest()!=r["code_hash"]: return False
        c.execute("UPDATE users SET email_verified=1 WHERE id=?",(uid,)); c.execute("DELETE FROM email_codes WHERE user_id=?",(uid,))
        return True

def set_totp_secret(uid,secret):
    with conn() as c: c.execute("UPDATE users SET totp_secret=? WHERE id=?",(secret,uid))

def enable_totp(uid):
    with conn() as c: c.execute("UPDATE users SET totp_enabled=1 WHERE id=?",(uid,))

def replace_recovery_codes(uid,hashes):
    with conn() as c:
        c.execute("DELETE FROM recovery_codes WHERE user_id=?",(uid,))
        c.executemany("INSERT INTO recovery_codes(user_id,code_hash) VALUES(?,?)",[(uid,h) for h in hashes])

def consume_recovery_code(uid, code):
    import hashlib, hmac
    digest=hashlib.sha256(code.strip().encode()).hexdigest()
    with conn() as c:
        rows=c.execute("SELECT id,code_hash FROM recovery_codes WHERE user_id=? AND used=0",(uid,)).fetchall()
        for row in rows:
            if hmac.compare_digest(digest,row["code_hash"]):
                c.execute("UPDATE recovery_codes SET used=1 WHERE id=? AND used=0",(row["id"],))
                return c.total_changes > 0
    return False

def login_is_locked(identity):
    now=datetime.datetime.now(datetime.timezone.utc)
    with conn() as c:
        row=c.execute("SELECT locked_until FROM login_attempts WHERE identity=?",(identity.lower(),)).fetchone()
    if not row or not row["locked_until"]: return False
    try: return datetime.datetime.fromisoformat(row["locked_until"]) > now
    except ValueError: return False

def record_login_failure(identity):
    now=datetime.datetime.now(datetime.timezone.utc)
    key=identity.lower()
    with conn() as c:
        row=c.execute("SELECT failures FROM login_attempts WHERE identity=?",(key,)).fetchone()
        failures=(row["failures"] if row else 0)+1
        locked=(now+datetime.timedelta(minutes=15)).isoformat() if failures>=5 else None
        c.execute("INSERT INTO login_attempts(identity,failures,locked_until) VALUES(?,?,?) ON CONFLICT(identity) DO UPDATE SET failures=excluded.failures,locked_until=excluded.locked_until",(key,failures,locked))

def clear_login_failures(identity):
    with conn() as c: c.execute("DELETE FROM login_attempts WHERE identity=?",(identity.lower(),))

def save_project(uid,code,title,category,priority,status,desc,notes,project_id=None):
    now=datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        with conn() as c:
            if project_id:
                c.execute("UPDATE projects SET title=?,category=?,priority=?,status=?,description=?,notes=?,updated_at=? WHERE id=? AND user_id=?",(title,category,priority,status,desc,notes,now,project_id,uid))
            else:
                c.execute("INSERT INTO projects(user_id,code,title,category,priority,status,description,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",(uid,code,title,category,priority,status,desc,notes,now,now))
        return True
    except sqlite3.IntegrityError: return False

def list_projects(uid):
    with conn() as c: rows=c.execute("SELECT * FROM projects WHERE user_id=? ORDER BY updated_at DESC",(uid,)).fetchall()
    return [_dict(x) for x in rows]

def get_project(uid,pid):
    with conn() as c: r=c.execute("SELECT * FROM projects WHERE user_id=? AND id=?",(uid,pid)).fetchone()
    return _dict(r)

def delete_project(uid,pid):
    with conn() as c: c.execute("DELETE FROM projects WHERE user_id=? AND id=?",(uid,pid))

def save_photo_record(uid,pid,filename,caption,ciphertext):
    with conn() as c: c.execute("INSERT INTO photographs(user_id,project_id,filename,caption,ciphertext,created_at) VALUES(?,?,?,?,?,?)",(uid,pid,filename,caption,ciphertext,datetime.datetime.now(datetime.timezone.utc).isoformat()))

def list_photo_records(uid,pid=None):
    with conn() as c:
        rows=c.execute("SELECT * FROM photographs WHERE user_id=?"+(" AND project_id=?" if pid else "")+" ORDER BY created_at DESC", (uid,pid) if pid else (uid,)).fetchall()
    return [_dict(x) for x in rows]

def get_photo_record(uid,pid):
    with conn() as c: r=c.execute("SELECT * FROM photographs WHERE user_id=? AND id=?",(uid,pid)).fetchone()
    return _dict(r)

def delete_photo_record(uid,pid):
    with conn() as c: c.execute("DELETE FROM photographs WHERE user_id=? AND id=?",(uid,pid))

def log_event(uid,action,detail):
    with conn() as c: c.execute("INSERT INTO activity(user_id,action,detail,created_at) VALUES(?,?,?,?)",(uid,action,detail,datetime.datetime.now(datetime.timezone.utc).isoformat()))

def list_events(uid):
    with conn() as c: return [_dict(x) for x in c.execute("SELECT * FROM activity WHERE user_id=? ORDER BY id DESC LIMIT 100",(uid,)).fetchall()]
