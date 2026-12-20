import io
import json
import re
import threading
import zipfile
from typing import Literal

import bibtexparser
import numpy as np
import rispy
from analysis import csv_bytes
from core import (
    SECTIONS,
    Payload,
    access,
    audit,
    current,
    database,
    edit,
    latest,
    record,
    require,
    save,
    token,
)
from docx import Document
from fastapi import APIRouter, Depends, HTTPException, Response
from matplotlib.figure import Figure
from pydantic import Field

router = APIRouter()
render_lock = threading.Lock()


class Revision(Payload):
    base: int = 0
    evidence: list[int] = Field(default_factory=list, max_length=100)


def evidence(db, t, ids):
    for rid in ids:
        record(db, t["id"], "output", rid)


class Section(Revision):
    section: str
    text: str


@router.post("/manuscript/{task}")
def manuscript(
    data: Section, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    require(data.section in SECTIONS, "Unknown section", 422)
    evidence(db, t, data.evidence)
    return save(
        db, user, t["id"], "section", data.section, data.model_dump(), data.base
    )


class Comment(Payload):
    section: str
    text: str = Field(min_length=1, max_length=4000)


@router.post("/manuscript/{task}/comments")
def comment(
    data: Comment, t=Depends(access), user=Depends(current), db=Depends(database)
):
    require(data.section in SECTIONS and not t["archived"])
    return save(
        db,
        user,
        t["id"],
        "comment",
        token(),
        dict(**data.model_dump(), by=user["name"]),
    )


class Review(Revision):
    key: str = ""
    submission: str = Field(min_length=1, max_length=150)
    round: int = Field(ge=1, le=100)
    reviewer: str = Field(min_length=1, max_length=100)
    section: str
    original: str = Field(min_length=1)
    response: str = ""
    revision: int | None = None
    resolved: bool = False
    run: int | None = None
    figure: int | None = None


@router.post("/reviews/{task}")
def review(
    data: Review, t=Depends(access), user=Depends(current), db=Depends(database)
):
    require(not t["archived"] and data.section in SECTIONS)
    if t["permission"] == "commenter" or user["role"] == "reviewer":
        require(not (data.key or data.response or data.resolved or data.revision))
    if data.run is not None:
        from runs import get_run

        get_run(db, t["id"], data.run)
    if data.figure is not None:
        record(db, t["id"], "figure", data.figure)
    if data.revision:
        require(
            record(db, t["id"], "section", data.revision)["key"] == data.section,
            "Select the matching section",
            422,
        )
    require(
        not data.resolved or data.response,
        "Please add a response before resolving",
        422,
    )
    evidence(db, t, data.evidence)
    return save(
        db, user, t["id"], "review", data.key or token(), data.model_dump(), data.base
    )


class Style(Payload):
    key: str = ""
    base: int = 0
    output: int
    collection: Literal["all", "manuscript", "supplementary"] = "all"
    number: str = Field(min_length=1, max_length=24)
    caption: str = Field(max_length=3000)
    xlabel: str = Field(max_length=120)
    ylabel: str = Field(max_length=120)
    legend: str = Field(default="", max_length=100)
    color: str = Field(pattern=r"^#[a-fA-F0-9]{6}$")
    width: float = Field(ge=3, le=12)
    height: float = Field(ge=3, le=12)
    dpi: Literal[300, 600] = 300


@router.post("/figures/{task}")
def figure(data: Style, t=Depends(edit), user=Depends(current), db=Depends(database)):
    record(db, t["id"], "output", data.output)
    require(
        data.width * data.height * data.dpi**2 <= 26000000,
        "Reduce dimensions or resolution below 26 megapixels",
        422,
    )
    return save(
        db, user, t["id"], "figure", data.key or token(), data.model_dump(), data.base
    )


def render(data, chart, fmt, preview=False):
    from matplotlib import rc_context
    from matplotlib.colors import LinearSegmentedColormap

    with render_lock, rc_context({"text.parse_math": False}):
        fig = Figure(figsize=(data["width"], data["height"]), layout="constrained")
        ax = fig.subplots()
        color = data["color"]
        kind = chart["type"]
        if kind == "matrix":
            cmap = LinearSegmentedColormap.from_list(
                "custom", ["#cc6355", "white", color]
            )
            image = ax.imshow(
                np.array(chart["values"], dtype=float), vmin=-1, vmax=1, cmap=cmap
            )
            fig.colorbar(image, ax=ax, label=data["legend"] or "Pearson r")
            labels = chart["labels"]
            ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
            ax.set_yticks(range(len(labels)), labels)
        else:
            if kind == "scatter":
                ax.scatter(
                    *zip(*chart["points"]),
                    color=color,
                    s=20,
                    alpha=0.7,
                    label=data["legend"],
                )
            else:
                labels = chart["labels"]
                ax.bar(
                    range(len(labels)),
                    [v if v is not None else np.nan for v in chart["values"]],
                    color=color,
                    width=1 if kind == "hist" else 0.72,
                    label=data["legend"],
                )
                ax.set_xticks(
                    range(len(labels)), labels, rotation=40 if len(labels) > 5 else 0
                )
            if data["legend"]:
                ax.legend()
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_axisbelow(True)
            ax.grid(axis="y", color="#e4e9ee")
        ax.set_xlabel(data["xlabel"])
        ax.set_ylabel(data["ylabel"])
        buf = io.BytesIO()
        fig.savefig(buf, format=fmt, dpi=90 if preview else data["dpi"])
        fig.clear()
        return buf.getvalue()


@router.get("/figures/{task}/{rid}/{fmt}")
def export_figure(
    rid: int,
    fmt: Literal["png", "svg", "pdf"],
    preview: bool = False,
    t=Depends(access),
    db=Depends(database),
):
    data = record(db, t["id"], "figure", rid)["body"]
    out = record(db, t["id"], "output", data["output"])["body"]
    mime = {"png": "image/png", "svg": "image/svg+xml", "pdf": "application/pdf"}[fmt]
    content = render(data, out["chart"], fmt, preview)
    return Response(
        content,
        media_type=mime,
        headers={}
        if preview and fmt == "png"
        else {"Content-Disposition": f"attachment; filename=Figure-{rid}.{fmt}"},
    )


class Reference(Payload):
    title: str = Field(default="", max_length=1200)
    authors: str = Field(default="", max_length=4000)
    journal: str = Field(default="", max_length=500)
    year: str = Field(default="", max_length=20)
    doi: str = Field(default="", max_length=256)
    verified: bool = False


class Import(Payload):
    format: Literal["BibTeX", "RIS"]
    text: str = Field(min_length=1, max_length=50000)


def add_reference(db, t, user, data, source):
    db.execute("select id from tasks where id=%s for update", (t["id"],))
    data.doi = re.sub(
        r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", data.doi, flags=re.IGNORECASE
    ).lower()
    require(data.title or data.doi, "Title or DOI required", 422)
    require(
        not data.doi or re.fullmatch(r"10\.\d{4,9}/\S+", data.doi), "Invalid DOI", 422
    )
    for existing in latest(db, t["id"], "reference"):
        b = existing["body"]
        if (data.doi and b["doi"] == data.doi) or (
            data.title and b["title"].casefold() == data.title.casefold()
        ):
            return None
    return save(
        db,
        user,
        t["id"],
        "reference",
        token(),
        dict(**data.model_dump(), source=source),
    )


@router.post("/references/{task}")
def reference(
    data: Reference, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    r = add_reference(
        db, t, user, data, {"format": "Manual", "fields": data.model_dump()}
    )
    require(r, "Duplicate reference", 409)
    return r


@router.post("/references/{task}/import")
def import_refs(
    data: Import, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    try:
        rows = (
            bibtexparser.loads(data.text).entries
            if data.format == "BibTeX"
            else rispy.loads(data.text)
        )
        require(0 < len(rows) <= 200, "Import 1–200 references", 422)
        n = 0
        for r in rows:
            ref = Reference(
                title=r.get("title") or r.get("primary_title", ""),
                authors=r.get("author") or " and ".join(r.get("authors", [])),
                year=r.get("year", ""),
                doi=r.get("doi", ""),
                journal=r.get("journal") or r.get("secondary_title", ""),
            )
            n += int(
                bool(
                    add_reference(
                        db, t, user, ref, {"format": data.format, "fields": r}
                    )
                )
            )
        return {"added": n, "duplicates": len(rows) - n}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Invalid reference file") from exc


@router.post("/references/{task}/{rid}/verify")
def verify_ref(rid: int, t=Depends(edit), user=Depends(current), db=Depends(database)):
    r = record(db, t["id"], "reference", rid)
    return save(
        db,
        user,
        t["id"],
        "reference",
        r["key"],
        dict(r["body"], verified=True),
        r["version"],
    )


def bibliography(refs):
    bib = bibtexparser.bibdatabase.BibDatabase()
    ris = []
    for i, r in enumerate(refs, 1):
        b = r["body"]
        fields = {
            k: " ".join(v.split())
            for k, v in b.items()
            if k in ("title", "year", "authors", "doi", "journal") and v
        }
        row = {"ENTRYTYPE": "article", "ID": f"ref{i}"}
        for k, v in fields.items():
            row["author" if k == "authors" else k] = re.sub(r"[{}\\]", "", v)
        bib.entries.append(row)
        ris.append(
            dict(
                type_of_reference="JOUR",
                title=fields.get("title", ""),
                year=fields.get("year", ""),
                authors=fields.get("authors", "").split(" and "),
                doi=fields.get("doi", ""),
                secondary_title=fields.get("journal", ""),
            )
        )
    return bibtexparser.dumps(bib), rispy.dumps(ris)


def document_bytes(doc):
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def links(doc, b):
    if not b["evidence"] and re.search(
        r"\d", re.sub(r"\[\d+\]", "", b.get("text", ""))
    ):
        doc.add_paragraph(
            "Check numerical claims • no supporting table linked", style="Caption"
        )
    if b["evidence"]:
        doc.add_paragraph(
            "Evidence • " + ", ".join(f"Table {i}" for i in b["evidence"]),
            style="Caption",
        )


@router.get("/outputs/{task}/publication/package")
def package(t=Depends(access), db=Depends(database), user=Depends(current)):
    task = t["id"]
    sections = {r["key"]: r["body"] for r in latest(db, task, "section")}
    refs = latest(db, task, "reference")
    # The immutable first record ID determines the citation number, including after verification.
    keys = db.execute(
        "select key,min(id) n from records where task=%s and kind='reference' group by key order by n",
        (task,),
    ).fetchall()
    order = {r["key"]: i for i, r in enumerate(keys)}
    refs.sort(key=lambda r: order[r["key"]])
    doc = Document()
    doc.add_heading(sections.get("Title", {}).get("text") or t["title"], 0)
    if "Title" in sections:
        links(doc, sections["Title"])
    for name in SECTIONS[1:]:
        b = sections.get(name)
        if b and b["text"] or name == "References" and refs:
            doc.add_heading(name, 1)
            if b:
                doc.add_paragraph(b["text"])
                links(doc, b)
            if name == "References":
                for i, r in enumerate(refs, 1):
                    ref = r["body"]
                    doc.add_paragraph(
                        f"[{i}] "
                        + " ".join(
                            ref[k]
                            for k in ("authors", "year", "title", "journal", "doi")
                        )
                        + ("" if ref["verified"] else " [Unverified]")
                    )
    responses = Document()
    responses.add_heading("Response to reviewers", 0)
    reviews = sorted(
        [r["body"] for r in latest(db, task, "review")],
        key=lambda b: (b["submission"], b["round"], b["reviewer"]),
    )
    for b in reviews:
        responses.add_heading(
            f"{b['submission']} · Round {b['round']} · {b['reviewer']}", 1
        )
        responses.add_paragraph(
            b["section"] + (" · Resolved" if b["resolved"] else " · Open")
        )
        for key in ("run", "figure"):
            if b.get(key):
                responses.add_paragraph(f"{key.title()} #{b[key]}")
        responses.add_paragraph(b["original"], style="Quote")
        responses.add_paragraph(b["response"])
        if b["revision"]:
            revision = record(db, task, "section", b["revision"])
            responses.add_paragraph(
                f"Revision {revision['version']} • " + revision["body"]["text"]
            )
        links(responses, b)
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for folder in ("Figures", "Supplementary_Figures", "Supplementary_Tables"):
            z.writestr(folder + "/", "")
        for run in db.execute(
            "select * from study_runs where task=%s and state='completed' order by id",
            (task,),
        ).fetchall():
            z.writestr(
                f"Runs/Run-{run['id']}.json",
                json.dumps(run, default=str, ensure_ascii=False, indent=2),
            )
        for r in latest(db, task, "output"):
            z.writestr(
                f"Supplementary_Tables/Table-{r['id']}.csv", csv_bytes(r["body"])
            )
            z.writestr(
                f"Supplementary_Tables/Table-{r['id']}.json",
                json.dumps(r["body"], ensure_ascii=False),
            )
        for r in latest(db, task, "figure"):
            b = r["body"]
            if b["collection"] == "all":
                continue
            folder = (
                "Figures"
                if b["collection"] == "manuscript"
                else "Supplementary_Figures"
            )
            out = record(db, task, "output", b["output"])["body"]
            z.writestr(f"{folder}/Figure-{r['id']}.png", render(b, out["chart"], "png"))
            doc.add_paragraph(
                f"Figure {b['number']}. {b['caption']} (Table {b['output']})",
                style="Caption",
            )
        bib, ris = bibliography(refs)
        z.writestr(
            "Reference_metadata.json",
            json.dumps([r["body"] for r in refs], ensure_ascii=False),
        )
        z.writestr("References.bib", bib)
        z.writestr("References.ris", ris)
        z.writestr("Manuscript.docx", document_bytes(doc))
        z.writestr("Response_to_Reviewers.docx", document_bytes(responses))
    audit(db, user["id"], "Exported publication", task)
    return Response(
        archive.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=Publication.zip"},
    )
