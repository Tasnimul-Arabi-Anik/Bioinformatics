---
name: "web-auth-rbac"
description: "Use when implementing login, sessions, organization/project membership, roles, permissions, project isolation, and admin-only actions."
---

# web-auth-rbac

All non-health routes require authentication. Milestone 1 may use local dev auth headers only. Every project route must verify membership before reading or writing state.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
