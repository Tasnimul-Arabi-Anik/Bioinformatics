---
name: "web-agent-tools"
description: "Use when designing assistant tools. Require one action per tool, typed schemas, predictable outputs, confirmation for writes, and no arbitrary shell execution."
---

# web-agent-tools

Read `docs/website_agent_tool_contract.md`. Never expose shell tools. Model actions must map to typed allowlisted API tools with provenance and confirmation for state changes.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
