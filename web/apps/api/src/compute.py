"""Single, restartable local calculation worker. No model or shell execution."""

import hashlib
import time

import analysis
from core import (
    CACHE,
    Jsonb,
    access,
    audit,
    connect,
    edit,
    latest,
    require,
    save,
    token,
)
from fastapi import HTTPException
from inspection import inspect_file
from runs import get_run
from study_cards import QC, published
from tables import file_info, table


def sample_name(f, i):
    return f"S{i + 1}" + (" · " + f["sample"] if f["sample"] else "")


def verify(db, t, files):
    paths = []
    for f in files:
        item, path = file_info(db, t, f["id"])
        require(
            item["sha"] == f["sha"] and path.is_file(), "Input no longer available", 409
        )
        with path.open("rb") as stream:
            require(
                hashlib.file_digest(stream, "sha256").hexdigest() == f["sha"],
                "Input checksum changed",
                409,
            )
        paths.append(path)
    return paths


def sequence_summary(key, files, paths):
    rows = []
    for i, (f, path) in enumerate(zip(files, paths)):
        with path.open("rb") as stream:
            info = inspect_file(stream, f["name"])
        if key == "storage":
            rows.append([sample_name(f, i), f["bytes"], info["expanded_bytes"]])
            continue
        if key == "layout":
            rows.append(
                [
                    sample_name(f, i),
                    f["bytes"],
                    info["expanded_bytes"],
                    info["lines"],
                    info["widest"],
                    info["lf"],
                    info["crlf"],
                ]
            )
            continue
        rows.append(
            [
                sample_name(f, i),
                info["records"],
                info["symbols"],
                info["minimum"],
                info["mean"],
                info["maximum"],
                info["mean_q33"],
            ]
        )
    if key == "storage":
        return dict(
            columns=["Sample", "Stored bytes", "Expanded bytes"],
            rows=rows,
            chart=dict(
                type="bar",
                labels=[
                    f"S{i + 1} {size}"
                    for i in range(len(rows))
                    for size in ("Stored", "Expanded")
                ],
                values=[v for row in rows for v in row[1:]],
            ),
            axes=["File and representation", "Bytes"],
            note="Counts include headers and line endings. Plain files have equal sizes. Small compressed files may be larger than their expanded content.",
        )
    if key == "layout":
        return dict(
            columns=[
                "Sample",
                "Stored bytes",
                "Expanded bytes",
                "Data lines",
                "Widest line",
                "LF",
                "CRLF",
            ],
            rows=rows,
            chart=dict(
                type="bar",
                labels=[
                    f"S{i + 1} {k}" for i in range(len(rows)) for k in ("LF", "CRLF")
                ],
                values=[v for r in rows for v in r[-2:]],
            ),
            axes=["File and ending", "Line count"],
            note="Newline counts include headers. Data line lengths exclude line endings. An unterminated last line contributes no newline.",
        )
    labels = [f"S{i + 1}" for i in range(len(files))]
    fields = [
        "Sample",
        "Records",
        "Symbols",
        "Minimum length",
        "Mean length",
        "Maximum length",
        "Mean Q33",
    ]
    if key == "length" and len(files) == 1:
        chart = dict(
            type="bar", labels=["Minimum", "Mean", "Maximum"], values=rows[0][3:6]
        )
        axes = ["Statistic", "Record length"]
    else:
        metric = {"reads": 6, "length": 4, "files": 1}[key]
        chart = dict(type="bar", labels=labels, values=[r[metric] for r in rows])
        axes = ["File", fields[metric]]
    note = "Lengths count symbols per record. Mean Q33 assumes Phred+33 for FASTQ and is blank for FASTA."
    return dict(columns=fields, rows=rows, chart=chart, note=note, axes=axes)


def calculate(db, t, plan, paths):
    files = plan["files"]
    key = plan["card"]["key"]
    fields = plan["fields"]
    if key in QC:
        return [sequence_summary(key, files, paths)]
    if key == "cohort":
        rows = []
        for i, f in enumerate(files):
            _, cols, data = table(db, t, f["id"])
            stats = analysis.summarize(analysis.numbers(data, cols.index(fields[0])))
            rows.append([sample_name(f, i), f["cohort"], *stats])
        return [
            dict(
                columns=[
                    "Sample",
                    "Group",
                    "N",
                    "Missing",
                    "Mean",
                    "Median",
                    "Sample SD",
                    "Min",
                    "Max",
                ],
                rows=rows,
                chart=dict(
                    type="bar",
                    labels=[f"S{i + 1}" for i in range(len(rows))],
                    values=[r[4] for r in rows],
                ),
                axes=["Sample", fields[0]],
                note="Each table contributes one summary. Missing values are excluded within each sample. Check units before comparison.",
            )
        ]
    _, cols, data = table(db, t, files[0]["id"])
    if key == "agreement":
        x, y = [analysis.numbers(data, cols.index(c)) for c in fields]
        pairs = [(a, b) for a, b in zip(x, y) if a is not None and b is not None]
        require(pairs, "No complete pairs to compare", 422)
        delta = [a - b for a, b in pairs]
        return [
            dict(
                columns=[
                    "Pairs",
                    "Excluded",
                    "Mean difference",
                    "Mean absolute difference",
                    "Max absolute difference",
                ],
                rows=[
                    [
                        len(pairs),
                        len(x) - len(pairs),
                        sum(delta) / len(delta),
                        sum(map(abs, delta)) / len(delta),
                        max(map(abs, delta)),
                    ]
                ],
                chart=dict(
                    type="scatter", points=pairs[:: max(1, (len(pairs) + 2999) // 3000)]
                ),
                axes=fields,
                note="Differences are observed minus expected. All complete pairs contribute. The plot shows up to 3,000 pairs.",
            )
        ]
    results = []
    for method in ["summary", "distribution"] if key == "profile" else [key]:
        result = analysis.calculate(method, cols, data, fields)
        result["axes"] = {
            "distribution": [fields[0] + " (lower edge)", "Count"],
            "comparison": [fields[-1], "Mean " + fields[0]],
            "heatmap": ["", ""],
            "correlation": fields,
        }.get(method, ["Statistic", fields[0]])
        results.append(result)
    return results


def authorize(db, run):
    user = db.execute(
        "select id,role from accounts where id=%s and not suspended",
        (run["approved_by"],),
    ).fetchone()
    require(user, "Approving account unavailable")
    t = edit(access(run["task"], db, user), user)
    require(published(db, run["card"]), "Card or guidance retired", 409)
    return t, user


def stage(db, run, index):
    row = db.execute(
        "update study_runs set stage=%s where id=%s and state='running' returning id",
        (index, run["id"]),
    ).fetchone()
    require(row, "Run cancelled", 409)
    db.commit()
    CACHE.set("compute", "online", ex=3600)


def concise(value):
    return (
        f"{value:.6g}"
        if isinstance(value, float)
        else str(value if value is not None else "unavailable")
    )


def summarize(body):
    columns = body["columns"]
    rows = body["rows"]
    description = []
    for r in rows[:3]:
        description.append(
            ", ".join(f"{k} {concise(v)}" for k, v in zip(columns, r)) + "."
        )
    if len(rows) > 3:
        description.append(f"Showing the first 3 of {len(rows)} rows.")
    return " ".join(description)


def persist(db, run, results):
    task = run["task"]
    rid = run["id"]
    locked = get_run(db, task, rid, True)
    require(locked["state"] == "running", "Run cancelled", 409)
    t, user = authorize(db, run)
    plan = run["plan"]
    card = plan["card"]
    files = plan["files"]
    outputs = []
    figures = []
    findings = []
    for result in results:
        xlabel, ylabel = result.pop("axes")
        require(
            result["rows"]
            and all(len(r) == len(result["columns"]) for r in result["rows"]),
            "Output validation failed",
            422,
        )
        body = dict(
            **result,
            card=card,
            fields=plan["fields"] or [ylabel],
            file=files[0],
            files=files,
            run=rid,
        )
        out = save(db, user, task, "output", token(), body)
        oid = out["id"]
        outputs.append(oid)
        findings.append(f"Table {oid}. " + summarize(result))
        style = dict(
            collection="all",
            number=str(oid),
            caption=f"{card['body']['title']} · Table {oid}. " + result["note"],
            color="#147769",
            width=7,
            height=4,
            dpi=300,
            legend="",
            xlabel=xlabel[:120],
            ylabel=ylabel[:120],
            output=oid,
        )
        figures.append(save(db, user, task, "figure", token(), style)["id"])
    refs = [
        r["body"]
        for r in latest(db, task, "reference")
        if r["body"]["verified"]
        and (
            r["id"] in plan.get("references", [])
            or (
                r["body"]["doi"]
                and r["body"]["doi"].lower() == card["body"]["doi"].lower()
            )
        )
    ]
    citations = [
        " ".join(x[k] for k in ("authors", "year", "title", "journal", "doi") if x[k])
        for x in refs
    ]
    if card["body"]["doi"] and not any(
        x["doi"].lower() == card["body"]["doi"].lower() for x in refs
    ):
        citations.append(
            "Card source for review · "
            + card["body"]["citation"]
            + " · "
            + card["body"]["doi"]
        )
    field_text = " using " + ", ".join(plan["fields"]) if plan["fields"] else ""
    methods = f"{card['body']['title']} (v{card['version']}) processed {len(files)} input file(s){field_text}. The saved checksums matched. The local worker applied this operation. {card['stages'][2]['description']}. {card['software']}. No external database was queried."
    interpretation = " ".join(
        dict.fromkeys([x["note"] for x in results] + [card["body"]["limitations"]])
    )
    if card["key"] == "length":
        methods = f"The local worker checked SHA-256 for {len(files)} file(s) against the upload manifest and counted symbols within each record. It computed minimum, mean and maximum record length independently for each file. {card['software']}. No external database was queried."
        if len(files) == 1:
            row = results[0]["rows"][0]
            findings = [
                f"Table {outputs[0]}. The file contained {row[1]:,} record(s) and {row[2]:,} symbols. Record lengths ranged from {row[3]:,} to {row[5]:,} with a mean of {row[4]:,.2f}."
            ]
            interpretation = (
                (
                    "With one record, the mean and both endpoints are identical by definition. "
                    if row[1] == 1
                    else ""
                )
                + "These measurements describe the uploaded file. They cannot confirm sample identity, genome completeness, functional properties or evolutionary relationships."
            )
    report = {
        "Materials and Methods": methods,
        "Results": "\n".join(findings),
        "Discussion": interpretation,
        "References": "\n".join(citations)
        or "No verified source is linked to this card. Check the reference library before publication.",
    }
    artifacts = dict(
        outputs=outputs,
        figures=figures,
        checks=["Input SHA-256 matched", "Rows matched table schema"],
        operation=card["key"],
        databases_used=[],
        software=card["software"],
    )
    db.execute(
        """update study_runs set state='completed',finished=now(),stage=%s,artifacts=%s,
        report=%s where id=%s""",
        (len(card["stages"]), Jsonb(artifacts), Jsonb(report), rid),
    )
    audit(db, user["id"], f"Completed run #{rid}", task)


def process(db):
    run = db.execute("""update study_runs set state='running',started=now(),stage=0 where id=(
        select id from study_runs where state in ('running','queued') order by approved,id limit 1)
        returning *""").fetchone()
    db.commit()
    if not run:
        return False
    try:
        t, _ = authorize(db, run)
        stage(db, run, 0)
        paths = verify(db, t, run["plan"]["files"])
        stage(db, run, 1)
        results = calculate(db, t, run["plan"], paths)
        stage(db, run, 3)
        persist(db, run, results)
        db.commit()
    except Exception as exc:
        db.rollback()
        message = (
            exc.detail
            if isinstance(exc, HTTPException)
            else "Could not finish this run. Check the files or contact an administrator."
        )
        print("Calculation stopped", run["id"], type(exc).__name__)
        if db.execute(
            """update study_runs set state='failed',message=%s,finished=now()
            where id=%s and state='running' returning id""",
            (message, run["id"]),
        ).fetchone():
            audit(db, run["approved_by"], f"Failed run #{run['id']}", run["task"])
        db.commit()
    return True


if __name__ == "__main__":
    with connect() as db:
        while not db.execute("select to_regclass('study_runs') ready").fetchone()[
            "ready"
        ]:
            db.commit()
            time.sleep(2)
        while not db.execute("select pg_try_advisory_lock(7530082) ok").fetchone()[
            "ok"
        ]:
            time.sleep(4)
        while True:
            CACHE.set("compute", "online", ex=90)
            if not process(db):
                CACHE.blpop("compute-wake", timeout=3)
