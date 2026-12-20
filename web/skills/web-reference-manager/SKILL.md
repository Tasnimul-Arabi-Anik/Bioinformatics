---
name: "web-reference-manager"
description: "Use when building introduction/reference support, BibTeX export, citation linking, literature notes, and manuscript bibliography sections."
---

# web-reference-manager

Store references in the app database and export BibTeX to project storage. Link references to claims; do not use uncited background as evidence for results.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
