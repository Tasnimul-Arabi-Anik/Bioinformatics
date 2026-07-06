# Publication Code Screening

Before writing new downstream analysis code for a publication reproduction, screen for author-provided scripts, workflow notebooks, or parameter files.

## Required Sources To Check

For each candidate paper, check these sources where available:

- article data/code availability statement;
- supplementary files on the journal site;
- GitHub, GitLab, Zenodo, Figshare, OSF, Dryad, Bitbucket, and institutional repositories;
- BioProject, SRA, ENA, MGnify, MetaboLights, or other accession pages;
- repository links in the paper methods or README files.

Use exact DOI, title, accession, and key phrase searches. Do not clone large repositories by default. Prefer lightweight checks such as repository file listings, raw README files, and `git ls-remote`.

Also inspect supplement link labels and file extensions before assuming code exists. DOC/DOCX/PDF/XLSX/TSV/PNG/TIF supplements usually indicate tables, prose, or figures rather than executable analysis scripts. If a paper says it used "in-house scripts" but does not publish those files, record this as a non-reusable lead rather than available code.

## What To Record

For every screened publication, record:

- code screening status: `CODE_AVAILABLE`, `DOC_ONLY`, `NO_CODE_FOUND`, `LICENSE_BLOCKED`, `ACCESS_BLOCKED`, or `NOT_SCREENED`;
- code URL and repository host;
- commit SHA, release tag, DOI, or retrieval date;
- license or stated reuse terms;
- whether executable scripts, notebooks, workflow docs, parameter docs, or only prose are present;
- whether code is safe and biologically appropriate to reuse;
- if not reused, the reason.

## Reuse Policy

Prefer author-provided code when it is runnable, licensed or clearly reusable, biologically aligned with the figure target, and not a large fragile framework. Do not execute arbitrary downloaded code until it has been inspected. Do not install tools just because the author used them; the tool must answer the biological question and fit the workspace constraints.

When author code is documentation-only, use it to set parameters and interpret differences, but keep reproducible execution in the workspace's nf-core wrappers or small audited scripts. When author code conflicts with public data shape, record the conflict explicitly.

## Registry Fields

The publication registry should use these fields when available:

- `code_screening_status`
- `author_code_url`
- `author_code_commit`
- `author_code_license`
- `author_code_reuse_decision`

Future agents should not create new one-off analysis scripts until these fields have been considered for the target publication.
