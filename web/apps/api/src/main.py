import csv
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import accounts
import analysis
import chat
import publishing
import runs
import study_cards
import tables
from core import (
    AREAS,
    CACHE,
    MODEL,
    PUBLIC,
    SECTIONS,
    Jsonb,
    Payload,
    access,
    admin,
    audit,
    connect,
    current,
    database,
    require,
    token,
    used,
)
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field

origins = {
    "http://localhost:3100",
    "http://127.0.0.1:3100",
    os.getenv("BIOWEB_TAIL_ORIGIN"),
}


@asynccontextmanager
async def lifespan(app):
    os.umask(0o077)
    with connect() as db:
        db.execute((Path(__file__).parent / "db/workspace.sql").read_text())
        analysis.seed(db)
        study_cards.seed(db)
        # Editorial suggestions require explicit review, including on first install.
        for category, note in {
            "Writing": "Keep results separate from interpretation. Identify the table or figure behind each factual sentence.",
            "Statistics": "Report the number of observations, missing values and units alongside each summary. Label descriptive comparisons clearly.",
            "Figures": "Include units in axis labels. Define abbreviations and state the source table in the caption.",
            "References": "Use bracketed citation numbers in library order. Mark any source still awaiting verification.",
            "Review": "Check each response against its original comment, manuscript revision and supporting table.",
            "Corrections": "If a value conflicts with the evidence, flag it for the author and preserve the original output.",
        }.items():
            body = dict(category=category, area="All", text=note)
            db.execute(
                """insert into library(kind,area,key,version,body,status)
                values('guidance','All',%s,1,%s,'pending') on conflict do nothing""",
                ("starter-" + category, Jsonb(body)),
            )
    yield


app = FastAPI(
    title="BioResearch",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
)
for module in (accounts, tables, study_cards, runs, analysis, publishing, chat):
    app.include_router(module.router)


@app.middleware("http")
async def guard(req: Request, call_next):
    origin = req.headers.get("origin")
    if (origin and origin not in origins) or (
        req.method != "GET" and req.headers.get("x-bioresearch") != "1"
    ):
        return JSONResponse({"detail": "Invalid request origin"}, 403)
    if int(req.headers.get("content-length", "0")) > tables.LIMIT + 65536:
        return JSONResponse({"detail": "Upload exceeds 32 MiB"}, 413)
    response = await call_next(req)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(RequestValidationError)
def invalid(req, exc):
    e = exc.errors()[0]
    return JSONResponse({"detail": str(e["loc"][-1]) + " • " + e["msg"]}, 422)


@app.get("/health")
def health(db=Depends(database)):
    db.execute("select 1")
    return {"status": "ok" if CACHE.ping() else "degraded"}


@app.get("/library")
def catalog(user=Depends(current), db=Depends(database)):
    return dict(
        areas=AREAS,
        studies=study_cards.published(db),
        categories=study_cards.CATEGORIES,
        compute=bool(CACHE.get("compute")),
        sections=SECTIONS,
        model=MODEL,
        models=chat.models(user),
        connections=chat.linked(db, user),
        worker=bool(CACHE.get("worker")),
        cards=db.execute(
            "select * from library where kind='card' and status='published' order by id"
        ).fetchall(),
        guidance=db.execute(
            "select * from library where kind='guidance' and status='published' and key not like 'session-%' order by id"
        ).fetchall(),
    )


@app.get("/projects/{task}")
def workspace(t=Depends(access), user=Depends(current), db=Depends(database)):
    task = t["id"]
    members = []
    if t["permission"] == "owner":
        members = db.execute(
            """select email,name,permission from accounts join collaborators on id=person
            where task=%s""",
            (task,),
        ).fetchall()
    files = db.execute(
        "select * from files where task=%s order by created desc", (task,)
    ).fetchall()
    records = db.execute(
        "select * from records where task=%s order by id", (task,)
    ).fetchall()
    audit(db, user["id"], "Viewed workspace", task)
    transfers = db.execute(
        """select id,name,size,received,updated from transfers where task=%s
        and (author=%s or %s) order by updated desc""",
        (task, user["id"], t["permission"] == "owner"),
    ).fetchall()
    view = db.execute(
        "select body from task_views where task=%s and person=%s", (task, user["id"])
    ).fetchone()
    return dict(
        view=view and view["body"],
        files=files,
        records=records,
        members=members,
        transfers=transfers,
        runs=runs.list_runs(db, t, user),
    )


class TaskView(Payload):
    step: int = Field(ge=1, le=6)
    category: str = ""
    profile: str = AREAS[1]
    model: str = MODEL
    selected: list[str] = Field(default_factory=list, max_length=24)
    card: int | None = None
    focus: int | None = None
    parent: int | None = None
    review: int | None = None
    instructions: str = Field(default="", max_length=1500)
    fields: list[str] = Field(default_factory=list, max_length=12)


@app.post("/projects/{task}/view")
def save_view(
    data: TaskView, t=Depends(access), user=Depends(current), db=Depends(database)
):
    require(
        data.profile in (*AREAS, study_cards.GENERAL, study_cards.STATS)
        and (not data.category or data.category in study_cards.CATEGORIES),
        "Invalid selection",
        422,
    )
    require(
        all(len(k) <= 128 for k in data.selected)
        and all(len(k) <= 500 for k in data.fields),
        "Selection too long",
        422,
    )
    db.execute(
        """insert into task_views(task,person,body) values(%s,%s,%s)
    on conflict(task,person) do update set body=excluded.body""",
        (t["id"], user["id"], Jsonb(data.model_dump())),
    )
    return {"ok": True}


class Guidance(Payload):
    category: Literal[
        "Writing", "Statistics", "Figures", "References", "Review", "Corrections"
    ]
    area: str
    text: str = Field(min_length=1, max_length=2000)


@app.post("/chat/feedback/submit")
def feedback(data: Guidance, user=Depends(current), db=Depends(database)):
    require(data.area in (*AREAS, "All"))
    db.execute(
        """insert into library(kind,area,key,version,body,status,author)
        values('guidance',%s,%s,1,%s,'pending',%s)""",
        (data.area, token(), Jsonb(data.model_dump()), user["id"]),
    )
    audit(db, user["id"], "Submitted guidance for review")


def publications():
    base = Path("/inventory")
    if not all(
        (base / name).is_file() for name in ("publications.tsv", "manifest.tsv")
    ):
        return []
    with (base / "manifest.tsv").open() as f:
        matched = {r["doi"] for r in csv.DictReader(f, delimiter="\t")}
    with (base / "publications.tsv").open() as f:
        return [
            dict(
                title=r["title"],
                doi=r["doi"],
                authors=r["authors_year"],
                journal=r["journal"],
                manifest=r["doi"] in matched,
            )
            for r in csv.DictReader(f, delimiter="\t")
        ]


def inventory():
    folder = Path("/inventory")
    tools = []
    if (folder / "tools/environments.tsv").is_file():
        with (folder / "tools/environments.tsv").open() as f:
            tools = [row[:3] for row in list(csv.reader(f, delimiter="\t"))[1:]]
    dbs = sorted(
        d.name
        for d in (folder / "db").glob("*")
        if d.is_dir() and not d.name.startswith(("_", "."))
    )
    return dict(tools=tools, databases=dbs)


@app.get("/admin")
def dashboard(user=Depends(admin), db=Depends(database)):
    options = chat.models(user)
    model = any(o["online"] and o["id"] == MODEL for o in options)
    users = db.execute(f"select {PUBLIC} from accounts order by created").fetchall()
    for u in users:
        u["used"] = used(db, u["id"])
    return dict(
        users=users,
        codex_owner=chat.operator(user),
        feedback=db.execute(
            "select id,area,rating,note,created,resolved from feedback order by resolved,created desc limit 200"
        ).fetchall(),
        connections=chat.linked(db, user),
        health=dict(
            PostgreSQL=True,
            Redis=CACHE.ping(),
            Worker=bool(CACHE.get("worker")),
            Compute=bool(CACHE.get("compute")),
            Ollama=model,
        ),
        library=db.execute(
            "select * from library where key not like 'session-%' or key in (select guidance_key from session_links) order by id desc"
        ).fetchall(),
        publications=publications(),
        inventory=inventory(),
        imports=[dict(id=k, name=v.name) for k, v in tables.approved().items()],
        events=db.execute("""select u.name,split_part(e.action,' • ',1) action,e.created from activity e left join accounts u on u.id=e.actor
            order by e.id desc limit 100""").fetchall(),
    )


class AccountChange(Payload):
    suspended: bool
    quota: int = Field(ge=0, le=10**14)


@app.post("/admin/users/{uid}")
def change_user(
    uid: str, data: AccountChange, user=Depends(admin), db=Depends(database)
):
    require(uid != user["id"] or not data.suspended, "Cannot suspend yourself", 400)
    db.execute(
        "update accounts set suspended=%s,quota=%s where id=%s",
        (data.suspended, data.quota, uid),
    )
    if data.suspended:
        db.execute("delete from sessions where person=%s", (uid,))
    audit(db, user["id"], "Updated quota or suspension • " + uid)


class Decision(Payload):
    action: Literal["publish", "retire", "revise"]
    text: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=120)
    limitations: str = Field(default="", max_length=1500)
    doi: str = ""
    checked: bool = False


@app.post("/admin/library/{rid}")
def moderate(rid: int, data: Decision, user=Depends(admin), db=Depends(database)):
    db.execute("lock table library in share row exclusive mode")
    r = db.execute("select * from library where id=%s", (rid,)).fetchone()
    require(r, "Entry unavailable", 404)
    group = (r["kind"], r["area"], r["key"])
    where = " where kind=%s and area=%s and key=%s"
    if data.action == "revise":
        body = r["body"]
        require(data.text, "Enter revised guidance or question", 422)
        body["question" if r["kind"] in ("card", "study") else "text"] = data.text
        if r["kind"] in ("card", "study"):
            body.update(
                title=data.title or body["title"],
                limitations=data.limitations or body["limitations"],
            )
            if data.doi and data.doi != body["doi"]:
                p = next((p for p in publications() if p["doi"] == data.doi), None)
                require(
                    p and data.checked, "Verify the citation before attaching it", 422
                )
                body.update(
                    doi=p["doi"],
                    citation=" · ".join([p["authors"], p["journal"], p["title"]]),
                )
        v = db.execute(
            "select max(version)+1 n from library" + where, group
        ).fetchone()["n"]
        db.execute(
            """insert into library(kind,area,key,version,body,status,author)
            values(%s,%s,%s,%s,%s,'pending',%s)""",
            (*group, v, Jsonb(body), user["id"]),
        )
    elif data.action == "retire":
        db.execute("update library set status='retired' where id=%s", (rid,))
    else:
        db.execute(
            "update library set status='retired'" + where + " and status='published'",
            group,
        )
        db.execute("update library set status='published' where id=%s", (rid,))
    audit(db, user["id"], data.action + " library item " + str(rid))
