import hashlib
import os
import secrets
from pathlib import Path

import psycopg
import redis
from fastapi import Depends, HTTPException, Request
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict

ROOT = Path(os.getenv("BIOWEB_PROJECTS_ROOT", "/mnt/storage/projects"))
MODEL = os.getenv("BIOWEB_MODEL", "qwen4:35b-a3b-q4_K_M")
AREAS = ("Bacterial Genomics", "Metagenomics", "Phage Genomics")
SECTIONS = (
    "Title",
    "Authors and affiliations",
    "Abstract",
    "Keywords",
    "Introduction",
    "Materials and Methods",
    "Results",
    "Discussion",
    "Conclusion",
    "Data availability",
    "Acknowledgements",
    "References",
    "Supplementary information",
)
CACHE = redis.Redis.from_url(
    os.getenv("REDIS_URL", "unix:///queue/redis.sock"), socket_timeout=8
)
PUBLIC = "id,email,name,role,suspended,quota,preferences"


class Payload(BaseModel):
    model_config = ConfigDict(
        extra="forbid", str_strip_whitespace=True, str_max_length=50000
    )


def require(ok, detail="Permission denied", status=403):
    if not ok:
        raise HTTPException(status, detail)


def token():
    return secrets.token_urlsafe(32)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def connect():
    return psycopg.connect(
        os.environ["DATABASE_URL"], row_factory=dict_row, connect_timeout=5
    )


def database():
    with connect() as db:
        yield db


def audit(db, actor, action, task=None):
    db.execute(
        "insert into activity(actor,task,action) values(%s,%s,%s)",
        (actor, task, action),
    )
    if task and action != "Viewed workspace":
        db.execute("update tasks set updated=now() where id=%s", (task,))


def current(req: Request, db=Depends(database)):
    user = db.execute(
        f"""select {PUBLIC} from sessions s join accounts a on a.id=s.person
        where s.digest=%s and s.expires>now() and not a.suspended""",
        (digest(req.cookies.get("br_session", "")),),
    ).fetchone()
    require(user, "Please sign in again", 401)
    return user


def admin(user=Depends(current)):
    require(user["role"] == "administrator")
    return user


ACCESS = """select t.*, case when owner=%s then 'owner' else c.permission end as permission
    from tasks t left join collaborators c on c.task=t.id and c.person=%s
    where (t.owner=%s or c.person is not null)"""


def access(task: str, db=Depends(database), user=Depends(current)):
    t = db.execute(ACCESS + " and t.id=%s", (user["id"],) * 3 + (task,)).fetchone()
    require(t, "Task unavailable", 404)
    return t


def edit(t=Depends(access), user=Depends(current)):
    require(
        t["permission"] in ("owner", "editor")
        and user["role"] != "reviewer"
        and not t["archived"]
    )
    return t


def owner(t=Depends(access)):
    require(t["permission"] == "owner")
    return t


def confined(*parts):
    path = ROOT.resolve()
    for part in parts:
        require(part not in ("", ".", "..") and "/" not in part and "\\" not in part)
        path = path / part
        require(not path.is_symlink(), "Unsafe storage path")
    return path


def used(db, user_id):
    return int(
        db.execute(
            """select coalesce(sum(bytes),0) n from files f join tasks t
        on t.id=f.task where t.owner=%s""",
            (user_id,),
        ).fetchone()["n"]
    )


def record(db, task, kind, rid):
    r = db.execute(
        "select * from records where task=%s and kind=%s and id=%s", (task, kind, rid)
    ).fetchone()
    require(r, "Linked record unavailable", 404)
    return r


def latest(db, task, kind):
    return db.execute(
        """select * from (select distinct on (key) * from records
        where task=%s and kind=%s order by key,version desc) q order by id""",
        (task, kind),
    ).fetchall()


def save(db, user, task, kind, key, body, base=None):
    db.execute("select id from tasks where id=%s for update", (task,))
    version = db.execute(
        "select coalesce(max(version),0) n from records where task=%s and kind=%s and key=%s",
        (task, kind, key),
    ).fetchone()["n"]
    if base is not None:
        require(
            base == version,
            "A newer revision exists. Copy your changes and reload.",
            409,
        )
    r = db.execute(
        """insert into records(task,kind,key,version,author,body)
        values(%s,%s,%s,%s,%s,%s) returning *""",
        (task, kind, key, version + 1, user["id"], Jsonb(body)),
    ).fetchone()
    audit(db, user["id"], f"Saved {kind} #{r['id']}", task)
    return r
