import csv
import io
import math
import statistics as stats
from collections import defaultdict

import numpy as np
from core import (
    AREAS,
    Jsonb,
    access,
    audit,
    current,
    database,
    record,
    require,
)
from fastapi import APIRouter, Depends, Response

router = APIRouter()
PAPERS = [
    (
        "Wilkins et al. Scientific Reports 9, 3059 (2019). Metagenome-assembled genomes provide new insight into the microbial diversity of two thermal pools in Kamchatka, Russia.",
        "10.1038/s41598-019-39576-6",
    ),
    (
        "Li et al. BMC Microbiology 25, 441 (2025). Correlations between gut microbiota and serum metabolomics in patients with neurogenic rosacea.",
        "10.1186/s12866-025-04173-3",
    ),
]
CARDS = {
    "summary": (
        "Summary table",
        "What are the spread and completeness of this measure?",
        "Summary bars",
        0,
    ),
    "distribution": (
        "Distribution",
        "How are observed values distributed?",
        "Histogram",
        0,
    ),
    "comparison": (
        "Group comparison",
        "How do observed group means and sample counts differ?",
        "Group means",
        0,
    ),
    "correlation": (
        "Correlation",
        "How closely do paired measures vary together?",
        "Scatter plot",
        1,
    ),
    "heatmap": (
        "Heatmap",
        "Which numeric measures co-vary across complete pairs?",
        "Pearson matrix",
        1,
    ),
    "report": (
        "Results report",
        "Which observations and missing values should be reported?",
        "Summary bars and narrative",
        0,
    ),
}
EXAMPLE_COLS = ["measure", "second", "group"]
EXAMPLE = [
    ["1", "2", "A"],
    ["2", "4", "A"],
    ["3", "6", "B"],
    ["4", "8", "B"],
    ["", "", "B"],
]


def numbers(rows, i):
    values = []
    for row in rows:
        if row[i].lower() in ("", "na", "n/a", "nan", "null", "."):
            values.append(None)
            continue
        try:
            v = float(row[i])
        except ValueError:
            require(False, "Select a numeric column", 422)
        require(
            math.isfinite(v) and abs(v) < 1e100,
            "Use finite numeric values below 1e100",
            422,
        )
        values.append(v)
    return values


def summarize(values):
    obs = [v for v in values if v is not None]
    require(obs, "No observed values", 422)
    return [
        len(obs),
        len(values) - len(obs),
        stats.mean(obs),
        stats.median(obs),
        stats.stdev(obs) if len(obs) > 1 else None,
        min(obs),
        max(obs),
    ]


def paired(x, y):
    pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
    try:
        r = stats.correlation(*zip(*pairs)) if len(pairs) > 1 else None
    except stats.StatisticsError:
        r = None
    return pairs, r


def calculate(key, cols, rows, fields):
    require(
        key in CARDS
        and all(k in cols for k in fields)
        and len(set(fields)) == len(fields),
        "Choose distinct columns from this table",
        422,
    )
    need = 2 if key in ("comparison", "correlation", "heatmap") else 1
    require(
        need <= len(fields) <= (12 if key == "heatmap" else need),
        "Check the required columns",
        422,
    )
    x = numbers(rows, cols.index(fields[0]))
    obs = [v for v in x if v is not None]
    columns = ["N", "Missing", "Mean", "Median", "Sample SD", "Min", "Max"]
    result = [summarize(x)]
    chart = dict(
        type="bar",
        labels=["Min", "Mean", "Max"],
        values=[min(obs), stats.mean(obs), max(obs)],
    )
    note = "Missing values are excluded. SD uses n − 1. Descriptive only."
    if key == "comparison":
        groups = defaultdict(list)
        for value, row in zip(x, rows):
            group = row[cols.index(fields[1])] or "(missing)"
            require(
                len(group) <= 100, "Group labels must be at most 100 characters", 422
            )
            groups[group].append(value)
        require(1 < len(groups) <= 40, "Choose a column with 2–40 groups", 422)
        columns = [fields[1]] + columns
        result = [
            [g]
            + (
                summarize(v)
                if any(a is not None for a in v)
                else [0, len(v)] + [None] * 5
            )
            for g, v in sorted(groups.items())
        ]
        chart = dict(
            type="bar", labels=[r[0] for r in result], values=[r[3] for r in result]
        )
        note += " Group means do not establish significance."
    elif key == "distribution":
        counts, edges = np.histogram(obs, bins=min(20, math.ceil(math.sqrt(len(obs)))))
        columns = ["Lower", "Upper", "Count"]
        result = [
            [float(a), float(b), int(c)] for a, b, c in zip(edges, edges[1:], counts)
        ]
        chart = dict(
            type="hist", labels=[f"{r[0]:.3g}" for r in result], values=counts.tolist()
        )
        note = f"{len(obs)} observed, {len(x) - len(obs)} missing. Upper edge excluded except in last bin."
    elif key == "correlation":
        pairs, r = paired(x, numbers(rows, cols.index(fields[1])))
        require(
            r is not None,
            "Pearson correlation needs two nonconstant complete pairs or more",
            422,
        )
        columns = ["Complete pairs", "Excluded", "Pearson r"]
        result = [[len(pairs), len(rows) - len(pairs), r]]
        chart = dict(
            type="scatter", points=pairs[:: max(1, math.ceil(len(pairs) / 3000))]
        )
        note = "All complete pairs used for r. Up to 3,000 points displayed. Association does not imply causation."
    elif key == "heatmap":
        series = [numbers(rows, cols.index(f)) for f in fields]
        columns = ["Measure", *fields]
        result = [
            [f] + [paired(a, b)[1] for b in series] for f, a in zip(fields, series)
        ]
        chart = dict(type="matrix", labels=fields, values=[r[1:] for r in result])
        note = "Pairwise complete Pearson correlations. Blanks indicate undefined values. Pair counts can differ."
    elif key == "report":
        n, missing, mean, median, *_ = result[0]
        note = (
            f"{fields[0]} had {n} observations and {missing} missing values. Mean {mean:.5g}, median {median:.5g}. "
            + note
        )
    return dict(columns=columns, rows=result, chart=chart, note=note)


def seed(db):
    for area in AREAS:
        for key, (title, question, chart, paper) in CARDS.items():
            fields = ["measure"]
            if key == "comparison":
                fields.append("group")
            if key in ("heatmap", "correlation"):
                fields.append("second")
            example = calculate(key, EXAMPLE_COLS, EXAMPLE, fields)
            citation, doi = PAPERS[paper]
            body = dict(
                title=title,
                question=question,
                chart=chart,
                fields=fields,
                citation=citation,
                doi=doi,
                limitations=example["note"]
                if key not in ("report", "distribution")
                else "Report counts and missingness. Check scale and units.",
                example=dict(columns=example["columns"], rows=example["rows"]),
                source="Publication-inspired display, not a reproduction.",
            )
            db.execute(
                """insert into library(kind,area,key,version,body,status)
                values('card',%s,%s,1,%s,'published') on conflict do nothing""",
                (area, key, Jsonb(body)),
            )


def csv_bytes(body):
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in [body["columns"], *body["rows"]]:
        writer.writerow(
            [
                "'" + v
                if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                else v
                for v in row
            ]
        )
    return buf.getvalue().encode("utf-8-sig")


@router.get("/outputs/{task}/{rid}")
def output(rid: int, t=Depends(access), db=Depends(database), user=Depends(current)):
    r = record(db, t["id"], "output", rid)
    audit(db, user["id"], f"Downloaded table #{rid}", t["id"])
    return Response(
        csv_bytes(r["body"]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=Table-{rid}.csv"},
    )
