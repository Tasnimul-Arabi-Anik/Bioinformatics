# Reviewer Start Here

Last updated: 2026-07-07.

This repo is a public-review control layer for local bioinformatics workspaces.
It is designed to show what is ready, what is validated, and what is missing
without tracking data or databases.

## Current Direction

- Use established pipelines first: nf-core pipelines for metagenomics, Bactopia
  and nf-core pipelines for bacterial WGS, and PhageFlow for phage analysis.
- Keep large databases centralized under `/mnt/storage/db`.
- Add small helpers only where they improve reproducibility, auditability, or
  manuscript-ready reporting.
- Treat technical route success as technical readiness only; biological claims
  require truth sets, mock communities, known expected results, or project-specific
  evidence.

## Workspace Snapshot

| Workspace | Current useful state | Main remaining gaps |
| --- | --- | --- |
| `metagenome/` | nf-core route docs, validation helpers, public reproduction registries, MAG validation reports, shared DB audits | Keep MAG validation honest; avoid turning public-paper reproduction into unbounded downloads; continue reducing local-only generated outputs |
| `wgs/` | Bactopia v4.0.0, nf-core/bacass, nf-core/bactmap compatibility, Snippy cohort route, ABRicate/DefenseFinder/MinCED validations | Reconcile database registry after shared DB centralization; validate cached Bactopia tool routes such as GTDB, CheckM2, Bakta, eggNOG, pangenome, plasmid/prophage/mobile-element routes |
| `phagegenomics/` | PhageFlow nested repo exists; phage databases and tool environments are local/shared | Add lightweight top-level phage runbook/registry without committing tool envs, logs, or large database assets |

## How To Review

1. Read the top-level safety docs.
2. Inspect each workspace `AGENTS.md`.
3. Review capability matrices before proposing new tools.
4. Check whether a gap is a documentation gap, validation gap, database gap, or
   actual tool absence.
5. Prefer strengthening route validation over installing another pipeline.

## Practical Next Priorities

1. Keep this git repo clean and public-safe.
2. Update WGS database registry entries for Bakta, eggNOG-mapper, and KmerFinder
   now that they are centralized under `/mnt/storage/db`.
3. Add bounded WGS route validations for cached Bactopia tools before new installs.
4. Add a concise phage workspace runbook that points to PhageFlow and shared DBs.
5. Continue metagenome validation only where it improves biological interpretation
   or future-agent reproducibility.
