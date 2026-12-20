---
name: "web-figure-generation"
description: "Use when generating manuscript-ready figures from standardized source tables. Require SVG/PDF/PNG outputs, figure manifest, source table, and caption draft."
---

# web-figure-generation

Generate figures from explicit source tables and manifests. Do not infer biological claims from fixture data. Keep generated figure files under project storage, not Git.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
