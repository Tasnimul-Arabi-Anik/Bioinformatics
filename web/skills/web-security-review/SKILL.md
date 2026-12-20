---
name: "web-security-review"
description: "Use before merging authentication, file upload, job execution, filesystem, shell, or external API changes. Check OWASP risks, path traversal, command injection, auth bypass, upload abuse, and secret leakage."
---

# web-security-review

Review OWASP Top 10, upload safety, path confinement, authz checks, and secret handling. Block arbitrary shell, client-provided paths, and downloadable shared DB files.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
