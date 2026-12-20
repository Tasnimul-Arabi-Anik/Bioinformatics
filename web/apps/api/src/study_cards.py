"""The executable choices are defined here. Library edits can change copy only."""

import platform

import numpy as np
from analysis import PAPERS
from core import AREAS, Jsonb, Payload, admin, audit, current, database, require, token
from fastapi import APIRouter, Depends
from pydantic import Field

router = APIRouter()
GENERAL = "General Bioinformatics"
COMPARE = "Comparative Genomics"
STATS = "Statistics & Visualization"
CATEGORIES = [*AREAS, COMPARE, GENERAL, STATS]
VERSION = "1.0"
SOFTWARE = f"BioResearch {VERSION} · Python {platform.python_version()} · NumPy {np.__version__}"
QC = {"length", "reads", "files", "layout", "storage"}
CUSTOM = {
    "storage": (
        "File size and compression",
        "Compare stored and expanded sizes for each upload. Check how much space the files would take when unpacked.",
        "Stored and expanded bytes",
        [],
    ),
    "layout": (
        "FASTA formatting audit",
        "Check file layout, line widths, compression and mixed line endings. Use this to document the input before comparing reports.",
        "Line endings per file",
        [],
    ),
    "length": (
        "Sequence file overview",
        "Check record counts and length ranges for each uploaded file.",
        "Record length range",
        [],
    ),
    "reads": (
        "Read quality overview",
        "Compare mean encoded quality and read lengths by file. Each file is summarized independently.",
        "Mean quality by file",
        [],
    ),
    "files": (
        "Compare file summaries",
        "Compare record counts, total lengths and mean lengths across samples.",
        "Record counts by file",
        [],
    ),
    "cohort": (
        "Compare sample tables",
        "Compare one reported measurement across completed sample tables, with missing counts and spread.",
        "Mean by sample",
        ["measure"],
    ),
    "profile": (
        "Measurement profile",
        "How variable is a reported measure, and how many observations are missing?",
        "Summary and distribution",
        ["measure"],
    ),
    "agreement": (
        "Expected and observed results",
        "Compare two reported columns against a reference. Quantify missing pairs and the size of discrepancies.",
        "Paired values and differences",
        ["observed", "expected"],
    ),
}
DESCRIPTIONS = {
    "storage": "Compare the stored byte count with the size of the expanded file",
    "layout": "Count LF and CRLF line endings and measure the widest data line",
    "summary": "Calculate count, mean, median, sample SD and range",
    "distribution": "Count observations in equal-width bins",
    "comparison": "Summarize the chosen measure within each group",
    "correlation": "Calculate Pearson r on complete pairs",
    "heatmap": "Calculate a pairwise Pearson correlation matrix",
    "report": "Describe the mean, median and missingness",
    "profile": "Summarize the measure and bin its distribution",
    "agreement": "Calculate signed and absolute differences for complete pairs",
    "length": "Count records and summarize their lengths",
    "reads": "Summarize lengths and compute mean Phred+33 scores",
    "files": "Compare record counts and lengths across files",
    "cohort": "Calculate descriptive statistics separately for each sample table",
}
SOURCES = {
    AREAS[0]: (
        "profile",
        "Isolate measurement review",
        "Review completeness and variability in an existing measurements table. Separate technical checks from scientific conclusions.",
    ),
    AREAS[1]: (
        "agreement",
        "Published results comparison",
        "How closely do observed summaries match a publication's reported values? Check denominators and document missing pairs.",
    ),
    AREAS[2]: (
        "agreement",
        "Benchmark discrepancy review",
        "Quantify differences between reported and expected measurements, keeping predictions separate from observations.",
    ),
}


def study_body(key):
    title, question, chart, fields = CUSTOM[key]
    citation = doi = ""
    example = dict(
        columns=["Sample", "Records", "Mean length"],
        rows=[["A", 3, 120], ["B", 4, 105]],
    )
    if key == "storage":
        example = dict(
            columns=["Sample", "Stored bytes", "Expanded bytes"],
            rows=[["A", 472, 1220], ["B", 585, 585]],
        )
    if key == "layout":
        example = dict(
            columns=["Sample", "Data lines", "Widest line", "LF", "CRLF"],
            rows=[["A", 30, 80, 31, 0]],
        )
    if key == "reads":
        example = dict(columns=["Sample", "Mean Q"], rows=[["A", 30], ["B", 34]])
    if key == "agreement":
        example = dict(
            columns=["Pairs", "Mean difference", "Mean absolute difference"],
            rows=[[2, 0, 1]],
        )
    elif key not in QC:
        example = dict(
            columns=["Sample", "N", "Missing", "Mean"],
            rows=[["A", 4, 1, 2.5], ["B", 3, 0, 3]],
        )
    return dict(
        engine=key,
        title=title,
        question=question,
        chart=chart,
        fields=fields,
        citation=citation,
        doi=doi,
        example=example,
        source="Built-in descriptive study",
        limitations=(
            "Structural checks only. These metrics cannot establish identity or biological function."
            + (" Quality assumes Phred+33." if key == "reads" else "")
        )
        if key in QC
        else "Use comparable units and sampling definitions. Descriptive results cannot establish significance or causality.",
    )


def seed(db):
    for area, key in [
        (GENERAL, "length"),
        (COMPARE, "files"),
        (COMPARE, "cohort"),
        (AREAS[0], "length"),
        (AREAS[0], "profile"),
        (AREAS[1], "reads"),
        (AREAS[1], "cohort"),
        (AREAS[1], "agreement"),
        (AREAS[2], "length"),
        (AREAS[2], "layout"),
        (AREAS[2], "agreement"),
        (AREAS[1], "length"),
        *((area, "layout") for area in (AREAS[0], AREAS[1], GENERAL)),
        *((area, "storage") for area in (*AREAS, GENERAL)),
        *((area, "reads") for area in (AREAS[0], AREAS[2], GENERAL)),
    ]:
        body = study_body(key)
        if key == "length" and area in AREAS:
            body.update(
                title=("Bacterial", "Metagenome", "Phage")[AREAS.index(area)]
                + " sequence file check",
                question="Summarize record lengths and counts for each supplied file. Review the range and inspect unexpected differences.",
            )
        if key == "agreement":
            body.update(title=SOURCES[area][1], question=SOURCES[area][2])
        if key == "cohort" and area == AREAS[1]:
            body.update(
                citation=PAPERS[0][0],
                doi=PAPERS[0][1],
                source="Publication-inspired comparison of reported measurements",
            )
        db.execute(
            """insert into library(kind,area,key,version,body,status)
            values('study',%s,%s,1,%s,'published') on conflict do nothing""",
            (area, key, Jsonb(body)),
        )


def describe(row):
    b = row["body"]
    key = b.get("engine", row["key"])
    sequence = key in QC
    multi = sequence or key == "cohort"
    formats = (
        ["FASTA"]
        if key == "layout"
        else ["FASTQ"]
        if key == "reads"
        else ["FASTA", "FASTQ"]
        if sequence
        else ["Table"]
    )
    stages = [
        (
            "Verify inputs",
            "Confirm project access and compare SHA-256 checksums with the selected file versions.",
            "BioResearch",
            "Verified input list",
        ),
        (
            "Inspect records",
            "Check record structure and length limits."
            if sequence
            else "Check table headers, field types and missing values.",
            "Python",
            "Validated records",
        ),
        (
            "Calculate measurements",
            DESCRIPTIONS[key] + ".",
            "Python" if sequence else "Python · NumPy",
            "Descriptive measurements",
        ),
        (
            "Save results",
            "Keep the calculation, input versions and card together.",
            "PostgreSQL",
            "CSV table and provenance",
        ),
        (
            "Prepare figures",
            "Create editable figures linked to each saved table.",
            "Matplotlib",
            b["chart"],
        ),
        (
            "Index evidence",
            "Link methods, results and limitations to the saved evidence.",
            "BioResearch",
            "Evidence and reference links",
        ),
    ]
    return dict(
        id=row["id"],
        key=key,
        area=row["area"],
        version=row["version"],
        body=b,
        category=STATS if row["kind"] == "card" else row["area"],
        formats=formats,
        minimum=2 if key in ("files", "cohort") else 1,
        maximum=24 if multi else 1,
        stages=[dict(name=n, description=d, tool=t, output=o) for n, d, t, o in stages],
        software=SOFTWARE,
        database="No external database required",
        resources="One local worker · streaming file checks"
        if sequence
        else "One local worker · up to 100,000 rows per table",
    )


def published(db, cid=None):
    rows = db.execute(
        """select * from library where kind in ('card','study') and status='published'
        and (%s::bigint is null or id=%s) order by kind desc,id""",
        (cid, cid),
    ).fetchall()
    cards = []
    for row in rows:
        note = row["body"].get("guidance")
        if note and not approved_note(db, row["area"], note):
            continue
        if row["body"].get("engine", row["key"]) in DESCRIPTIONS:
            cards.append(describe(row))
    return cards


def approved_note(db, area, lid=None):
    return db.execute(
        """select l.id,l.version,l.body->>'text' note from session_links s join library l
        on l.area=s.area and l.key=s.guidance_key where s.area=%s and l.status='published'
        and (%s::bigint is null or l.id=%s)""",
        (area, lid, lid),
    ).fetchone()


@router.get("/analysis/cards")
def catalog(user=Depends(current), db=Depends(database)):
    return dict(categories=CATEGORIES, cards=published(db))


class Variation(Payload):
    card: int | None = None
    area: str
    title: str = Field(default="", max_length=120)
    question: str = Field(default="", max_length=1000)


@router.post("/admin/studies")
def draft(data: Variation, user=Depends(admin), db=Depends(database)):
    require(data.area in CATEGORIES, "Invalid area", 422)
    if data.card:
        base = published(db, data.card)
        require(base and base[0]["area"] == data.area, "Source card unavailable", 409)
        original = base[0]
        body = dict(original["body"], engine=original["key"], derived_from=data.card)
        require(data.title and data.question, "Enter a title and question", 422)
        body.update(title=data.title, question=data.question)
    else:
        require(data.area in SOURCES, "Choose a linked area", 422)
        note = approved_note(db, data.area)
        require(note, "Approve the linked guidance first", 409)
        key, title, question = SOURCES[data.area]
        body = study_body(key)
        body.update(
            title=title + " · reviewed guidance",
            question=question,
            guidance=note["id"],
            guidance_version=note["version"],
            source="Reviewed session guidance",
            guidance_note=note["note"],
        )
    item = db.execute(
        """insert into library(kind,area,key,version,body,status,author)
        values('study',%s,%s,1,%s,'pending',%s) returning id""",
        (data.area, token(), Jsonb(body), user["id"]),
    ).fetchone()
    audit(db, user["id"], "Drafted study card")
    return item
