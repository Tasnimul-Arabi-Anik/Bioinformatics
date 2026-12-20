"""Reviewable, immutable work orders for the local calculation worker."""

import json

from chat import LOCAL_MODELS, private_owner, Question, enqueue
from core import (
    AREAS,
    CACHE,
    MODEL,
    Jsonb,
    Payload,
    access,
    audit,
    current,
    database,
    edit,
    record,
    require,
)
from docx import Document
from publishing import document_bytes
from fastapi import APIRouter, Depends, Response
from inspection import format_of
from pydantic import Field
from study_cards import approved_note, published, GENERAL, STATS
from tables import file_info, table

router = APIRouter()


class Proposal(Payload):
    card: int
    category: str = ""
    files: list[str] = Field(min_length=1, max_length=24)
    fields: list[str] = Field(default_factory=list, max_length=12)
    instructions: str = Field(default="", max_length=1500)
    model: str = MODEL
    profile: str = AREAS[1]
    references: list[int] = Field(default_factory=list, max_length=30)
    parent: int | None = None
    review: int | None = None
    use_session: bool = True


def get_run(db, task, rid, lock=False):
    row = db.execute(
        "select * from study_runs where task=%s and id=%s"
        + (" for update" if lock else ""),
        (task, rid),
    ).fetchone()
    require(row, "Run unavailable", 404)
    return row


def list_runs(db, t, user):
    rows = db.execute(
        """select r.*,c.state as assistant_state,c.answer as assistant_answer,c.model as assistant_model from study_runs r
        left join conversations c on c.id=r.assistant and c.task=r.task
        and (c.model!='codex' or (c.author=%s and %s))
        where r.task=%s order by r.id desc""",
        (user["id"], private_owner(db, t, user), t["id"]),
    ).fetchall()
    for row in rows:
        if not row["assistant_state"]:
            row["assistant"] = None
    return rows


@router.get("/runs/{task}")
def history(t=Depends(access), db=Depends(database), user=Depends(current)):
    return list_runs(db, t, user)


@router.get("/reports/{task}/{rid}")
def report(rid: int, t=Depends(access), db=Depends(database), user=Depends(current)):
    run = get_run(db, t["id"], rid)
    require(run["state"] == "completed", "Report is not ready", 409)
    audit(db, user["id"], f"Downloaded run #{rid}", t["id"])
    return Response(
        json.dumps(run, default=str, indent=2, ensure_ascii=False),
        media_type="application/json",
        headers={"Content-Disposition": f"attachment; filename=Run-{rid}.json"},
    )


@router.get("/reports/{task}/{rid}/word")
def word_report(
    rid: int, t=Depends(access), db=Depends(database), user=Depends(current)
):
    run = get_run(db, t["id"], rid)
    require(run["state"] == "completed", "Report is not ready", 409)
    plan = run["plan"]
    card = plan["card"]
    doc = Document()
    doc.add_heading(card["body"]["title"], 0)
    doc.add_paragraph(f"Run {rid} · Card v{card['version']} · Draft for review")
    for section in ("Materials and Methods", "Results", "Discussion", "References"):
        doc.add_heading(section, 1)
        doc.add_paragraph(run["report"][section])
    if run["assistant"]:
        answer = db.execute(
            """select answer from conversations where id=%s and task=%s and state='done'
            and (model!='codex' or (author=%s and %s))""",
            (run["assistant"], t["id"], user["id"], private_owner(db, t, user)),
        ).fetchone()
        if answer:
            doc.add_heading("Assistant interpretation for review", 1)
            doc.add_paragraph(answer["answer"])
    doc.add_heading("Evidence", 1)
    for rid in run["artifacts"]["outputs"]:
        body = record(db, t["id"], "output", rid)["body"]
        doc.add_heading(f"Table {rid}", 2)
        grid = doc.add_table(rows=0, cols=len(body["columns"]))
        grid.style = "Table Grid"
        for row in [body["columns"], *body["rows"]]:
            for cell, value in zip(grid.add_row().cells, row):
                cell.text = str(value if value is not None else "—")
    for fid in run["artifacts"]["figures"]:
        from publishing import render
        from docx.shared import Inches
        from io import BytesIO

        style = record(db, t["id"], "figure", fid)["body"]
        data = record(db, t["id"], "output", style["output"])["body"]
        doc.add_picture(BytesIO(render(style, data["chart"], "png")), width=Inches(5.7))
        doc.add_paragraph(style["caption"], style="Caption")
    audit(db, user["id"], f"Downloaded draft for run #{run['id']}", t["id"])
    return Response(
        document_bytes(doc),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename=Study-{run['id']}.docx"},
    )


def check_model(db, user, t, model):
    if model == "codex":
        require(
            private_owner(db, t, user),
            "Codex requires the connected owner",
        )
    else:
        require(model in (*LOCAL_MODELS, "none"), "Unknown model", 422)


@router.post("/analysis/plans/{task}")
def propose(
    data: Proposal, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    task = t["id"]
    cards = published(db, data.card)
    require(cards, "Card retired or guidance unavailable", 409)
    card = cards[0]
    check_model(db, user, t, data.model)
    category = data.category or card["category"]
    require(
        category in (card["area"], card["category"]),
        "Card is outside this analysis",
        422,
    )
    require(
        data.model != "codex" or category not in (GENERAL, STATS),
        "Choose local Qwen for this analysis",
        422,
    )
    require(
        data.profile in AREAS
        or (category in (GENERAL, STATS) and data.profile == category),
        "Invalid assistant area",
        422,
    )
    profile = (
        category
        if category in (GENERAL, STATS)
        else (card["area"] if card["area"] in AREAS else data.profile)
    )
    require(
        len(set(data.files)) == len(data.files)
        and card["minimum"] <= len(data.files) <= card["maximum"],
        "Choose the required number of distinct files",
        422,
    )
    needed = len(card["body"]["fields"])
    require(
        needed <= len(data.fields) <= (12 if card["key"] == "heatmap" else needed)
        and len(set(data.fields)) == len(data.fields),
        "Check the required columns",
        422,
    )
    files = []
    for fid in data.files:
        f, _ = file_info(db, t, fid)
        require(
            format_of(f["name"]) in card["formats"], "Incompatible input format", 422
        )
        if needed:
            cols = f["inspection"].get("columns") or table(db, t, fid)[1]
            require(
                all(k in cols for k in data.fields),
                "Choose columns present in every selected table",
                422,
            )
        files.append(
            {
                k: f[k]
                for k in (
                    "id",
                    "name",
                    "bytes",
                    "sha",
                    "version",
                    "origin",
                    "sample",
                    "cohort",
                )
            }
        )
    if data.parent is not None:
        get_run(db, task, data.parent)
    if data.review is not None:
        record(db, task, "review", data.review)
    for ref in data.references:
        require(
            record(db, task, "reference", ref)["body"]["verified"],
            "Verify every selected source first",
            422,
        )
    guide = approved_note(db, profile) if data.use_session else None
    plan = dict(
        card=card,
        category=category,
        references=data.references,
        files=files,
        fields=data.fields,
        instructions=data.instructions,
        model=data.model,
        profile=profile,
        guidance=guide and guide["id"],
        guidance_version=guide and guide["version"],
    )
    r = db.execute(
        """insert into study_runs(task,author,card,plan,parent,review)
        values(%s,%s,%s,%s,%s,%s) returning *""",
        (task, user["id"], data.card, Jsonb(plan), data.parent, data.review),
    ).fetchone()
    audit(db, user["id"], f"Proposed plan #{r['id']}", task)
    return r


class Approval(Payload):
    consultation: Question | None = None


@router.post("/runs/{task}/{rid}/approve")
def approve(
    rid: int,
    data: Approval,
    t=Depends(edit),
    user=Depends(current),
    db=Depends(database),
):
    r = get_run(db, t["id"], rid, True)
    require(r["state"] == "proposed", "Plan is no longer awaiting approval", 409)
    require(published(db, r["card"]), "Card retired or guidance unavailable", 409)
    if data.consultation:
        q = data.consultation
        require(
            q.plan_id == rid
            and q.study is None
            and q.evidence is None
            and not q.section,
            "Review this plan only",
            422,
        )
        check_model(db, user, t, q.model)
        enqueue(q, t, user, db, commit=False)
    db.execute("select id from accounts where id=%s for update", (user["id"],))
    n = db.execute(
        "select count(*) n from study_runs where approved_by=%s and state in ('queued','running')",
        (user["id"],),
    ).fetchone()["n"]
    require(n < 5, "Wait for a running job to finish", 429)
    db.execute(
        "update study_runs set state='queued',approved_by=%s,approved=now() where id=%s",
        (user["id"], rid),
    )
    audit(db, user["id"], f"Approved run #{rid}", t["id"])
    db.commit()
    CACHE.rpush("compute-wake", "1")
    if data.consultation:
        CACHE.rpush("wake", "1")
    return {"ok": True}


@router.post("/runs/{task}/{rid}/cancel")
def cancel(rid: int, t=Depends(edit), user=Depends(current), db=Depends(database)):
    r = get_run(db, t["id"], rid, True)
    require(
        r["state"] in ("proposed", "queued", "running"), "Run already finished", 409
    )
    db.execute(
        "update study_runs set state='cancelled',finished=now() where id=%s", (rid,)
    )
    audit(db, user["id"], f"Cancelled run #{rid}", t["id"])
    return {"ok": True}
