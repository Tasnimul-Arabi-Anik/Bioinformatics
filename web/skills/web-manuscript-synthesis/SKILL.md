---
name: "web-manuscript-synthesis"
description: "Use when drafting manuscript sections from evidence only. Require claim audit, citation links, route/database provenance, and explicit limitations."
---

# web-manuscript-synthesis

Draft only from indexed evidence, references, and route provenance. Every claim needs an evidence pointer and limitation status in the claim audit.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
