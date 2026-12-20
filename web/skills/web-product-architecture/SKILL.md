---
name: "web-product-architecture"
description: "Use when designing or changing the Bioinformatics web platform architecture, app shell, user flows, project sections, or module boundaries."
---

# web-product-architecture

Read `docs/website_architecture.md` and keep `web/` as source-only. Do not move analysis-control responsibilities out of `metagenome/`, `wgs/`, or `phagegenomics/`. Preserve the milestone order: mock first, context packs second, real wrapper integration last.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
