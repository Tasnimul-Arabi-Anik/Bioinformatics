"""Bounded structural inspection. Headers, sequences and quality strings are never retained."""

import gzip
import re
import zlib
from pathlib import Path

from core import require
from fastapi import HTTPException

SEQUENCES = {".fa", ".fna", ".faa", ".fasta", ".fq", ".fastq"}
EXPANDED = 40 * 1024**3
LINE = 16 * 1024**2


def format_of(name):
    base = name.lower().removesuffix(".gz")
    ext = Path(base).suffix
    if ext in SEQUENCES:
        return "FASTQ" if ext in (".fq", ".fastq") else "FASTA"
    if base == name.lower() and ext in (".csv", ".tsv", ".xlsx"):
        return "Table"
    return "Document"


def inspect_file(source, name):
    fmt = format_of(name)
    compressed = name.lower().endswith(".gz")
    stream = gzip.GzipFile(fileobj=source, mode="rb") if compressed else source
    total = count = longest = expanded = length = quality = 0
    shortest = None
    lines = crlf = lf = widest = 0

    def add(n):
        nonlocal count, total, longest, shortest
        require(n > 0, "Empty sequence record", 422)
        count += 1
        total += n
        longest = max(longest, n)
        shortest = min(shortest or n, n)

    def valid(value):
        require(re.fullmatch(rb"[A-Za-z.*?-]+", value), "Invalid sequence line", 422)

    try:
        line_no = 0
        while raw := stream.readline(LINE + 1):
            expanded += len(raw)
            require(
                expanded <= EXPANDED and len(raw) <= LINE,
                "File exceeds expanded or line size limit",
                413,
            )
            crlf += int(raw.endswith(b"\r\n"))
            lf += int(raw.endswith(b"\n") and not raw.endswith(b"\r\n"))
            line = raw.rstrip(b"\r\n")
            if fmt == "FASTA" and not line.strip():
                # Retain the original file and newline counts, including terminal blanks.
                continue
            require(line and b"\0" not in line, "Blank or binary record line", 422)
            if fmt == "FASTA":
                if line.startswith(b">"):
                    require(line[1:].strip(), "Missing FASTA header", 422)
                    if line_no:
                        add(length)
                    length = 0
                else:
                    require(line_no, "Expected FASTA header", 422)
                    valid(line)
                    length += len(line)
                    lines += 1
                    widest = max(widest, len(line))
            else:
                part = line_no % 4
                if part == 0:
                    require(
                        line.startswith(b"@") and line[1:].strip(),
                        "Expected FASTQ header",
                        422,
                    )
                elif part == 1:
                    valid(line)
                    length = len(line)
                elif part == 2:
                    require(line.startswith(b"+"), "Expected four-line FASTQ", 422)
                else:
                    require(
                        len(line) == length and re.fullmatch(rb"[!-~]+", line),
                        "Invalid FASTQ quality line",
                        422,
                    )
                    add(length)
                    quality += sum(line) - 33 * length
            line_no += 1
        if fmt == "FASTA":
            add(length)
        require(
            count and (fmt == "FASTA" or line_no % 4 == 0),
            "Empty or incomplete records",
            422,
        )
    except (OSError, EOFError, zlib.error) as exc:
        raise HTTPException(422, "Invalid or truncated compressed file") from exc
    finally:
        if compressed:
            stream.close()
    return dict(
        format=fmt,
        lines=lines,
        widest=widest,
        lf=lf,
        crlf=crlf,
        expanded_bytes=expanded,
        records=count,
        symbols=total,
        minimum=shortest,
        maximum=longest,
        mean=total / count,
        mean_q33=quality / total if fmt == "FASTQ" else None,
    )
