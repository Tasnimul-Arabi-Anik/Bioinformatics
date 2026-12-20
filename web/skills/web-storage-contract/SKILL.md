---
name: "web-storage-contract"
description: "Use when creating, reading, or validating paths under /mnt/storage/projects. Enforce path confinement, no PII in paths, no writes to Git-tracked data folders, and safe artifact manifests."
---

# web-storage-contract

Read `docs/website_storage_contract.md`. Generate paths server-side, resolve real paths, reject traversal, and keep project data under `/mnt/storage/projects/user_<opaque>/project_<slug_or_uuid>/`.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
