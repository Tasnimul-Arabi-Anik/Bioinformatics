import os
import uuid
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from core import (
    ACCESS,
    CACHE,
    ROOT,
    Jsonb,
    Payload,
    admin,
    audit,
    confined,
    current,
    database,
    digest,
    owner,
    require,
    token,
    used,
)
from fastapi import APIRouter, Depends, Request, Response
from pydantic import EmailStr, Field, SecretStr
from services.storage_guard import create_project_layout

router = APIRouter()
passwords = PasswordHasher()
dummy = passwords.hash(token())


class Login(Payload):
    email: EmailStr
    passphrase: SecretStr = Field(alias="password", min_length=12, max_length=256)


class Registration(Login):
    name: str = Field(min_length=1, max_length=100)
    invitation: str = Field(min_length=20, max_length=128)


class Invitation(Payload):
    email: EmailStr
    role: Literal["administrator", "researcher", "reviewer"]


class Preferences(Payload):
    name: str = Field(min_length=1, max_length=100)
    assistant: bool
    context: bool


class ChangePassword(Payload):
    previous: SecretStr = Field(alias="current_password")
    passphrase: SecretStr = Field(alias="password", min_length=12, max_length=256)


def issue(db, email, role, actor):
    code = token()
    db.execute(
        """insert into invitations(digest,email,role,expires,issuer)
        values (%s,%s,%s,now()+interval '7 days',%s)""",
        (digest(code), email, role, actor),
    )
    return code


@router.post("/auth/invite")
def invite(data: Invitation, user=Depends(admin), db=Depends(database)):
    code = issue(db, data.email.lower(), data.role, user["id"])
    audit(db, user["id"], "Issued " + data.role + " invitation")
    return {"invitation": code}


def begin(db, uid, req, res):
    confined(uid).mkdir(mode=0o700, exist_ok=True)
    confined(uid, "profile").mkdir(mode=0o700, exist_ok=True)
    value = token()
    db.execute("delete from sessions where expires<=now()")
    db.execute(
        "insert into sessions values (%s,%s,now()+interval '12 hours')",
        (digest(value), uid),
    )
    res.set_cookie(
        "br_session",
        value,
        httponly=True,
        samesite="strict",
        secure=req.headers.get("origin", "").startswith("https://"),
        max_age=43200,
        path="/api" if req.headers.get("x-br-proxy") else "/",
    )
    audit(db, uid, "Signed in")
    return {"ok": True}


def throttle(key):
    key = "signin:" + digest(key)
    attempts = CACHE.incr(key)
    if attempts == 1:
        CACHE.expire(key, 300)
    require(attempts <= 12, "Too many attempts. Wait five minutes.", 429)


def verify(hashed, password):
    try:
        return passwords.verify(hashed or dummy, password.get_secret_value())
    except VerifyMismatchError:
        return False


@router.post("/auth/register")
def register(data: Registration, req: Request, res: Response, db=Depends(database)):
    email = data.email.lower()
    throttle(email)
    invitation = db.execute(
        """select * from invitations where digest=%s and redeemed is null
        and expires>now() and (email is null or email=%s) for update""",
        (digest(data.invitation), email),
    ).fetchone()
    require(invitation, "Invalid or expired invitation", 400)
    uid = "user_" + uuid.uuid4().hex
    created = db.execute(
        """insert into accounts(id,email,name,role,password,quota)
        values (%s,%s,%s,%s,%s,%s) on conflict do nothing returning id""",
        (
            uid,
            email,
            data.name,
            invitation["role"],
            passwords.hash(data.passphrase.get_secret_value()),
            int(os.getenv("BIOWEB_QUOTA_GB", "20")) * 10**9,
        ),
    ).fetchone()
    require(created, "Account already registered", 409)
    db.execute(
        "update invitations set redeemed=now() where digest=%s",
        (digest(data.invitation),),
    )
    return begin(db, uid, req, res)


@router.post("/auth/login")
def login(data: Login, req: Request, res: Response, db=Depends(database)):
    email = data.email.lower()
    throttle(email)
    account = db.execute("select * from accounts where email=%s", (email,)).fetchone()
    if (
        not verify(account and account["password"], data.passphrase)
        or not account
        or account["suspended"]
    ):
        audit(db, account and account["id"], "Failed sign-in")
        db.commit()
        require(False, "Invalid credentials or inactive account", 401)
    return begin(db, account["id"], req, res)


@router.post("/auth/logout")
def logout(req: Request, res: Response, db=Depends(database)):
    db.execute(
        "delete from sessions where digest=%s",
        (digest(req.cookies.get("br_session", "")),),
    )
    res.delete_cookie(
        "br_session", path="/api" if req.headers.get("x-br-proxy") else "/"
    )
    return {"ok": True}


@router.post("/auth/preferences")
def preferences(data: Preferences, user=Depends(current), db=Depends(database)):
    db.execute(
        "update accounts set name=%s,preferences=%s where id=%s",
        (data.name, Jsonb(data.model_dump(exclude={"name"})), user["id"]),
    )
    audit(db, user["id"], "Updated preferences")


@router.post("/auth/password")
def change(data: ChangePassword, user=Depends(current), db=Depends(database)):
    throttle(user["id"])
    old = db.execute(
        "select password from accounts where id=%s for update", (user["id"],)
    ).fetchone()
    require(verify(old["password"], data.previous), "Incorrect password")
    db.execute(
        'update accounts set "password"=%s where id=%s',
        (passwords.hash(data.passphrase.get_secret_value()), user["id"]),
    )
    db.execute("delete from sessions where person=%s", (user["id"],))
    audit(db, user["id"], "Changed password")


@router.get("/projects")
def projects(user=Depends(current), db=Depends(database)):
    uid = user["id"]
    tasks = db.execute(ACCESS + " order by t.updated desc", (uid,) * 3).fetchall()
    ids = [t["id"] for t in tasks]
    events = db.execute(
        """select a.*,u.name from activity a join accounts u on u.id=a.actor
        where task=any(%s) and action!='Viewed workspace' order by a.id desc limit 20""",
        (ids,),
    ).fetchall()
    stats = db.execute(
        """select task,count(*) filter(where kind='section' and body->>'text'<>'') sections,
        count(*) filter(where kind='output') outputs from
            (select distinct on(task,kind,key) task,kind,body from records
             where task=any(%s) order by task,kind,key,version desc) recent group by task""",
        (ids,),
    ).fetchall()
    return dict(user=user, used=used(db, uid), tasks=tasks, events=events, stats=stats)


class Task(Payload):
    title: str = Field(min_length=1, max_length=140, pattern=r"^[^\x00-\x1f]+$")
    folder: str = Field(default="", max_length=64)
    archived: bool = False


@router.post("/projects")
def create(data: Task, user=Depends(current), db=Depends(database)):
    require(user["role"] != "reviewer")
    confined(user["id"])
    layout = create_project_layout(ROOT, user["id"], data.title, uuid.uuid4().hex)
    db.execute(
        "insert into tasks(id,owner,title,folder) values (%s,%s,%s,%s)",
        (layout.project_id, user["id"], data.title, data.folder),
    )
    audit(db, user["id"], "Created task", layout.project_id)
    return {"id": layout.project_id}


@router.post("/projects/{task}")
def update(data: Task, t=Depends(owner), db=Depends(database)):
    db.execute(
        "update tasks set title=%s,archived=%s,folder=%s where id=%s",
        (data.title, data.archived, data.folder, t["id"]),
    )
    audit(db, t["owner"], "Updated task", t["id"])


class Share(Payload):
    email: EmailStr
    permission: Literal["editor", "commenter", "remove"]


@router.post("/projects/{task}/share")
def share(data: Share, t=Depends(owner), db=Depends(database)):
    target = db.execute(
        "select id,role from accounts where email=%s", (data.email.lower(),)
    ).fetchone()
    require(
        target and target["id"] != t["owner"],
        "Choose another registered researcher",
        400,
    )
    require(
        target["role"] != "reviewer" or data.permission != "editor",
        "Reviewers can only comment",
        400,
    )
    db.execute(
        "delete from collaborators where task=%s and person=%s", (t["id"], target["id"])
    )
    if data.permission != "remove":
        db.execute(
            "insert into collaborators values(%s,%s,%s)",
            (t["id"], target["id"], data.permission),
        )
    audit(db, t["owner"], "Changed task access • " + data.permission, t["id"])
