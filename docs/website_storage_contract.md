# Website Storage Contract

Status: Private BioResearch release

The private release uses opaque account and task IDs. Each user has a profile directory. Additional task directories include references, reviewer_comments, exports, figures/all, figures/manuscript and figures/supplementary. Task manifests capture creation-time metadata. PostgreSQL is authoritative for membership, current names, versions, evidence, figures, manuscripts, references, review rounds and chats. Only uploaded originals and storage manifests are materialized permanently on the HDD. Download packages are assembled on demand. Legacy linked inputs are supported only by historical fixtures.

## Canonical Root

User project data belongs under:

```text
/mnt/storage/projects/user_<opaque_id>/project_<slug_or_uuid>/
```

Do not use emails, real names, institution names, or accessions as user directory names.

## Project Layout

```text
project.yaml
project_manifest.json
permissions.json
inputs/{uploaded,linked,manifests}/
metadata/{master_metadata.csv,samplesheets,route_decisions,database_decisions}/
chats/{planning,data,pipeline_runs,manuscript,figures,references}/
runs/run_<timestamp>_<route>/{run_manifest.json,command_manifest.json,status.json,logs,outputs,assertions}/
outputs/{indexed_outputs.json,tables,summaries}/
figures/{source_tables,svg,pdf,png,figure_manifests,captions}/
manuscript/{outline.md,introduction.md,methods.md,results.md,discussion.md,references.bib,claim_audit.tsv}
audit/{events.jsonl,provenance.jsonl}
```

## Path Confinement

All storage helpers must resolve paths and reject any path that escapes the project root. Never concatenate untrusted path segments into shell commands.

## Git Boundary

No raw sequencing data, output files, logs, generated figures, private manuscripts, project-specific metadata, or secrets may be committed. Git tracks only source code, docs, templates, schemas, and compact public-safe summaries.

## Input Manifests

Input records are appended to `inputs/manifests/input_files.jsonl`. Uploaded files are written with generated names under `inputs/uploaded/`; linked-input records use generated logical paths under `inputs/linked/` and may store only non-local external source URIs as metadata.

Incomplete transfers live under generated names ending in .part and reserve quota. The server validates each chunk before finalizing. Only completed uploads can be selected. File labels and groups are editable. The approved plan retains a snapshot of labels, file versions and hashes. The calculation worker reads originals without write access. Run metadata, output records, figure specifications and report drafts live in PostgreSQL. See [current limits](../web/docs/storage.md).

Each task member has an independent saved view in PostgreSQL. Pinned session mappings and original CLI histories stay on the workstation outside application volumes. Protect those separately from project snapshots. The website stores the messages submitted through its own chat, approved prompts and replies.
