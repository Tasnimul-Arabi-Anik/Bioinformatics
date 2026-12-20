---
name: "web-pipeline-runner"
description: "Use when connecting website actions to approved metagenome, WGS, and phagegenomics wrappers. Require project blueprint, route decision, database decision, queued job, status file, and output assertion."
---

# web-pipeline-runner

Start with route discovery and mock runs. Real execution needs route ID allowlist, command manifest, restricted worker, status file, logs, and assertion JSON.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
