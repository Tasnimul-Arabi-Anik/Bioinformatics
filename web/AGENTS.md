# AGENTS.md - Bioinformatics Web Platform Rules

## Mission

`web/` is the user-facing orchestration layer for the Bioinformatics control repo. It connects users to approved metagenome, WGS, and phage workflows through authenticated, typed, auditable actions.

## Source/Data Boundary

- Keep source code, docs, tests, schemas, templates, and small fixtures in Git.
- Keep user uploads, private metadata, chats, pipeline outputs, logs, generated figures, manuscripts, and run artifacts outside Git under `/mnt/storage/projects` or in the local app database.
- Shared databases remain under `/mnt/storage/db`; expose only read-only registry metadata.

## Runtime Safety

- Do not let chat execute arbitrary shell commands.
- All analysis actions must go through allowlisted tools/wrappers.
- Validate inputs before preparing a run.
- Record command manifests, run manifests, assertions, and audit events.
- Treat all project data as private by default.

## Development Rules

- Prefer Next.js frontend, FastAPI API, typed schemas, and small testable services.
- Keep milestone 1 mock-only for assistant and pipeline execution.
- Update top-level website docs when changing architecture, storage, security, agent tools, or UI flows.
- Run API storage tests and public-safety checks before committing.

## Current release

Read PROJECT_GOAL.md, ROADMAP.md, TASKS.md and docs/development-guide.md before proposing changes. Work in a branch using synthetic data and disposable services. This is an analysis-first web product with typed local file inspection and descriptive statistics. The old pipeline and assistant mocks are historical test fixtures. Keep their routers unmounted. Repository coding agents contribute software only. Never grant them runtime project membership or access to local model credentials.

Protect the distinction between a fixed card, a proposed plan and an approved run. Model output can supply draft reporting instructions. Only authenticated approval can queue calculations. Neither text nor library edits can change executable code. Preserve the reviewed cloud preview, immutable result links and project permissions. Update the website docs and run the relevant acceptance tests.
