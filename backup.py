import io, zipfile, json, sqlite3, tempfile, os
from pathlib import Path
from database import DB, DATA_DIR, conn
from security import encrypt_bytes, decrypt_bytes
def create_backup(uid,key):
    buf=io.BytesIO()
    with conn() as c:
        projects=[dict(x) for x in c.execute("SELECT * FROM projects WHERE user_id=?",(uid,)).fetchall()]
        photos=[dict(x) for x in c.execute("SELECT * FROM photographs WHERE user_id=?",(uid,)).fetchall()]
        activity=[dict(x) for x in c.execute("SELECT * FROM activity WHERE user_id=?",(uid,)).fetchall()]
    payload={"projects":projects,"photographs":photos,"activity":activity}
    raw=json.dumps(payload,default=lambda x:{"__bytes__":x.hex()} if isinstance(x,bytes) else str(x)).encode()
    encrypted=encrypt_bytes(key,raw)
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z: z.writestr("journal.enc",encrypted)
    out=DATA_DIR/"backups"/"fraximus_backup.fjbackup"
    out.parent.mkdir(exist_ok=True); out.write_bytes(buf.getvalue()); return str(out)
def restore_backup(uid,key,archive):
    with zipfile.ZipFile(io.BytesIO(archive)) as z: enc=z.read("journal.enc")
    raw=decrypt_bytes(key,enc)
    payload=json.loads(raw)
    def decode(v):
        if isinstance(v,dict) and "__bytes__" in v: return bytes.fromhex(v["__bytes__"])
        return v
    with conn() as c:
        for p in payload["projects"]:
            vals={k:decode(v) for k,v in p.items()}
            c.execute("INSERT OR REPLACE INTO projects(id,user_id,code,title,category,priority,status,description,notes,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)",tuple(vals[k] for k in ["id","user_id","code","title","category","priority","status","description","notes","created_at","updated_at"]))
        for ph in payload["photographs"]:
            vals={k:decode(v) for k,v in ph.items()}
            c.execute("INSERT OR REPLACE INTO photographs(id,user_id,project_id,filename,caption,ciphertext,created_at) VALUES(?,?,?,?,?,?,?)",tuple(vals[k] for k in ["id","user_id","project_id","filename","caption","ciphertext","created_at"]))
