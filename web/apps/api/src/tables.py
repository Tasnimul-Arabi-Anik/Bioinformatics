import csv
import hashlib
import io
import json
import os
import re
import shutil
import uuid
import zipfile
from pathlib import Path

from core import (
    Jsonb,
    Payload,
    access,
    admin,
    audit,
    confined,
    current,
    database,
    digest,
    edit,
    require,
    used,
)
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from inspection import format_of, inspect_file
from openpyxl import load_workbook
from PIL import Image

router = APIRouter()
LIMIT = 32 * 1024**2
TABLES = {".csv", ".tsv", ".xlsx"}
FORMATS = TABLES | {".jpg", ".jpeg", ".png", ".pdf"}


def parse(data, ext):
    try:
        if ext == ".xlsx":
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                require(
                    sum(f.file_size for f in z.infolist()) <= 64 * 1024**2,
                    "Expanded workbook exceeds 64 MiB",
                    413,
                )
            book = load_workbook(
                io.BytesIO(data), read_only=True, data_only=True, keep_links=False
            )
            sheet = book.worksheets[0]
            require(
                (sheet.max_column or 1) <= 200 and (sheet.max_row or 1) <= 100001,
                "Workbook too large",
                413,
            )
            stream = sheet.values
        else:
            stream = csv.reader(
                io.StringIO(data.decode("utf-8-sig")),
                delimiter="," if ext == ".csv" else "\t",
                strict=True,
            )
        cols = [str(x or "").strip() for x in next(stream)]
        require(
            0 < len(cols) <= 200
            and all(cols)
            and len(set(cols)) == len(cols)
            and max(map(len, cols)) <= 128,
            "Use unique, nonempty column names (up to 200 columns)",
            422,
        )
        rows = []
        for row in stream:
            if not row:
                continue
            require(len(row) == len(cols), "Row width differs from header", 422)
            require(
                len(rows) < 100000 and (len(rows) + 1) * len(cols) <= 1000000,
                "Table exceeds 100,000 rows or one million cells",
                413,
            )
            values = ["" if x is None else str(x).strip() for x in row]
            require(
                all(len(x) <= 10000 and "\0" not in x for x in values),
                "Invalid or oversized cell",
                422,
            )
            rows.append(values)
        require(rows, "No data rows", 422)
        return cols, rows
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            422, "Cannot read table. Check the workbook or UTF-8 delimiters."
        ) from exc


def file_info(db, t, fid):
    f = db.execute(
        "select * from files where task=%s and id=%s", (t["id"], fid)
    ).fetchone()
    require(f, "File unavailable", 404)
    return f, confined(
        t["owner"],
        t["id"],
        "inputs",
        "uploaded",
        f["id"] + Path(f["name"]).suffix.lower(),
    )


def table(db, t, fid):
    f, path = file_info(db, t, fid)
    require(path.suffix in TABLES, "Select a result table", 422)
    data = path.read_bytes()
    require(digest_bytes(data) == f["sha"], "File checksum mismatch", 409)
    return f, *parse(data, path.suffix)


def digest_bytes(data):
    import hashlib

    return hashlib.sha256(data).hexdigest()


def validate_name(name, size):
    ext = Path(name).suffix.lower()
    sequence = format_of(name) in ("FASTA", "FASTQ")
    require(
        (sequence or ext in FORMATS)
        and len(name) <= 160
        and not re.search(r"[\\/\x00-\x1f]", name)
        and not name.startswith("."),
        "Unsupported or unsafe file name",
        422,
    )
    limit = 20 * 10**9 if sequence else LIMIT
    require(0 < size <= limit, "File is empty or exceeds the size limit", 413)
    return ext


def ingest(db, t, user, name, data, origin, chunks=None):
    source = data if isinstance(data, Path) else None
    size = source.stat().st_size if source else len(data)
    ext = validate_name(name, size)
    fmt = format_of(name)
    inspection = dict(format=fmt)
    if source:
        with source.open("rb") as stream:
            if chunks is None:
                sha = hashlib.file_digest(stream, "sha256").hexdigest()
            else:
                checksum = hashlib.sha256()
                for expected in chunks:
                    block = stream.read(CHUNK)
                    require(
                        block and digest_bytes(block) == expected,
                        "Saved chunk failed verification. Discard this transfer and restart.",
                        409,
                    )
                    checksum.update(block)
                require(stream.tell() == size, "Transfer length changed", 409)
                sha = checksum.hexdigest()
        if fmt in ("Document", "Table"):
            data = source.read_bytes()
    else:
        sha = digest_bytes(data)
    if fmt in ("FASTA", "FASTQ"):
        with source.open("rb") if source else io.BytesIO(data) as stream:
            inspection = inspect_file(stream, name)
    elif ext in TABLES:
        cols, rows = parse(data, ext)
        inspection.update(rows=len(rows), columns=cols)
    elif ext == ".pdf":
        require(data.startswith(b"%PDF-"), "Expected a PDF", 422)
    else:
        try:
            im = Image.open(io.BytesIO(data))
            require(
                im.format == ("PNG" if ext == ".png" else "JPEG"),
                "Image type mismatch",
                422,
            )
            im.verify()
        except Exception as exc:
            raise HTTPException(422, "Unreadable image") from exc
    quota = db.execute(
        "select quota from accounts where id=%s for update", (t["owner"],)
    ).fetchone()["quota"]
    existing = db.execute(
        "select * from files where task=%s and sha=%s", (t["id"], sha)
    ).fetchone()
    if existing:
        return dict(**existing, duplicate=True)
    require(
        used(db, t["owner"]) + reserved(db, t["owner"]) + size <= quota,
        "Task owner storage quota exceeded",
        413,
    )
    version = db.execute(
        "select count(*)+1 n from files where task=%s and name=%s", (t["id"], name)
    ).fetchone()["n"]
    fid = uuid.uuid4().hex
    f = db.execute(
        """insert into files(id,task,name,version,bytes,sha,origin,inspection) values(%s,%s,%s,%s,%s,%s,%s,%s)
        returning *""",
        (fid, t["id"], name, version, size, sha, origin, Jsonb(inspection)),
    ).fetchone()
    path = confined(t["owner"], t["id"], "inputs", "uploaded", fid + ext)
    if source and origin == "upload":
        os.link(source, path)
    else:
        with path.open("xb") as target:
            if source:
                with source.open("rb") as stream:
                    shutil.copyfileobj(stream, target, 1024**2)
            else:
                target.write(data)
    with confined(t["owner"], t["id"], "inputs", "manifests", "input_files.jsonl").open(
        "a"
    ) as log:
        log.write(
            json.dumps(
                dict(f, stored_relative_path="inputs/uploaded/" + path.name),
                default=str,
            )
            + "\n"
        )
    audit(db, user["id"], "Added file • " + name, t["id"])
    return f


@router.post("/storage/{task}")
def upload(
    file: UploadFile, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    raw = file.file.read(LIMIT + 1)
    require(len(raw) <= LIMIT, "Use resumable transfers for files over 32 MiB", 413)
    return ingest(db, t, user, file.filename or "", raw, "upload")


def approved():
    from core import ROOT

    directory = ROOT / ".approved-imports"
    if not directory.is_dir() or directory.is_symlink():
        return {}
    return {
        digest(f.name): f
        for f in directory.iterdir()
        if not f.is_symlink() and f.is_file() and format_of(f.name) != "Document"
    }


class Approved(Payload):
    id: str


@router.post("/storage/{task}/import")
def import_table(
    data: Approved, t=Depends(edit), user=Depends(admin), db=Depends(database)
):
    p = approved().get(data.id)
    require(p, "Approved file unavailable", 404)
    return ingest(db, t, user, p.name, p, "approved import")


@router.get("/storage/{task}/{fid}")
def download(fid: str, t=Depends(access), user=Depends(current), db=Depends(database)):
    f, path = file_info(db, t, fid)
    audit(db, user["id"], "Downloaded file • " + f["name"], t["id"])
    return FileResponse(path, filename=f["name"], media_type="application/octet-stream")


@router.get("/storage/{task}/{fid}/preview")
def preview(
    fid: str,
    page: int = 0,
    sort: str = "",
    desc: bool = False,
    q: str = "",
    t=Depends(access),
    db=Depends(database),
):
    _, cols, rows = table(db, t, fid)
    if q:
        rows = [r for r in rows if any(q.lower() in x.lower() for x in r)]
    if sort in cols:
        i = cols.index(sort)

        def order(row):
            try:
                return 0, float(row[i])
            except ValueError:
                return 1, row[i].lower()

        rows.sort(key=order, reverse=desc)
    start = max(0, page) * 25
    return dict(columns=cols, rows=rows[start : start + 25], total=len(rows))


CHUNK = 8 * 1024**2


def reserved(db, owner):
    return int(
        db.execute(
            """select coalesce(sum(size),0) n from transfers x
        join tasks t on t.id=x.task where t.owner=%s""",
            (owner,),
        ).fetchone()["n"]
    )


class Start(Payload):
    name: str
    size: int


def partial(t, tid):
    return confined(t["owner"], t["id"], "inputs", "uploaded", tid + ".part")


def transfer(db, t, user, tid):
    x = db.execute(
        "select * from transfers where task=%s and id=%s for update", (t["id"], tid)
    ).fetchone()
    require(
        x and (user["id"] == x["author"] or t["permission"] == "owner"),
        "Transfer unavailable",
        404,
    )
    return x


@router.post("/storage/{task}/transfers")
def start(data: Start, t=Depends(edit), user=Depends(current), db=Depends(database)):
    validate_name(data.name, data.size)
    owner = t["owner"]
    quota = db.execute(
        "select quota from accounts where id=%s for update", (owner,)
    ).fetchone()["quota"]
    args = (t["id"], user["id"], data.name, data.size)
    x = db.execute(
        "select * from transfers where task=%s and author=%s and name=%s and size=%s",
        args,
    ).fetchone()
    if not x:
        require(
            used(db, owner) + reserved(db, owner) + data.size <= quota,
            "Project owner quota exceeded. Discard unused transfers or ask for more space.",
            413,
        )
        tid = uuid.uuid4().hex
        x = db.execute(
            "insert into transfers(task,author,name,size,id) values(%s,%s,%s,%s,%s) returning *",
            (*args, tid),
        ).fetchone()
        partial(t, tid).touch(exist_ok=False)
    return dict(**x, chunk_size=CHUNK)


@router.post("/storage/{task}/transfers/{tid}/chunk")
def append(
    tid: str,
    offset: int,
    file: UploadFile,
    t=Depends(edit),
    user=Depends(current),
    db=Depends(database),
):
    x = transfer(db, t, user, tid)
    require(x["author"] == user["id"])
    chunk = file.file.read(CHUNK + 1)
    require(
        x["received"] == offset
        and len(chunk) == min(CHUNK, x["size"] - offset)
        and chunk,
        "Chunk conflict. Reselect the original file to resume.",
        409,
    )
    with partial(t, tid).open("r+b") as out:
        require(
            out.seek(0, 2) >= offset, "Incomplete transfer. Discard and restart.", 409
        )
        out.seek(offset)
        out.write(chunk)
        out.truncate()
        out.flush()
        os.fsync(out.fileno())
    checksum = digest_bytes(chunk)
    db.execute(
        """update transfers set received=received+%s,chunks=chunks||%s,updated=now()
        where id=%s""",
        (len(chunk), Jsonb([checksum]), tid),
    )
    return dict(received=offset + len(chunk), sha=checksum)


@router.post("/storage/{task}/transfers/{tid}/discard")
def discard(tid: str, t=Depends(edit), user=Depends(current), db=Depends(database)):
    transfer(db, t, user, tid)
    db.execute("delete from transfers where id=%s", (tid,))
    partial(t, tid).unlink(missing_ok=True)
    audit(db, user["id"], "Discarded partial upload", t["id"])
    return {"ok": True}


@router.post("/storage/{task}/transfers/{tid}/finish")
def finish(tid: str, t=Depends(edit), user=Depends(current), db=Depends(database)):
    x = transfer(db, t, user, tid)
    require(x["author"] == user["id"])
    path = partial(t, tid)
    require(
        x["received"] == x["size"] == path.stat().st_size, "Transfer incomplete", 409
    )
    db.execute("delete from transfers where id=%s", (tid,))
    result = ingest(db, t, user, x["name"], path, "upload", x["chunks"])
    db.commit()
    path.unlink(missing_ok=True)
    return result


class Sample(Payload):
    sample: str
    cohort: str = ""


@router.post("/samples/{task}/{fid}")
def label_sample(
    fid: str, data: Sample, t=Depends(edit), user=Depends(current), db=Depends(database)
):
    require(
        all(
            len(v) <= 80 and not re.search(r"[\x00-\x1f]", v)
            for v in (data.sample, data.cohort)
        ),
        "Use short single-line labels",
        422,
    )
    require(
        db.execute(
            "update files set sample=%s,cohort=%s where task=%s and id=%s returning id",
            (data.sample, data.cohort, t["id"], fid),
        ).fetchone(),
        "File unavailable",
        404,
    )
    audit(db, user["id"], "Updated sample details", t["id"])
    return {"ok": True}
