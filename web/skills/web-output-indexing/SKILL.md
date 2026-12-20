---
name: "web-output-indexing"
description: "Use when parsing completed pipeline outputs into compact JSON/TSV indexes for the website, assistant context packs, figures, and manuscript generation."
---

# web-output-indexing

Index only declared output locations. Do not scan large folders by default. Store compact indexes under project outputs and keep private outputs out of Git.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
