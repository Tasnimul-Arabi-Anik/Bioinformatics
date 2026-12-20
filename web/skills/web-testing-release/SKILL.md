---
name: "web-testing-release"
description: "Use when preparing a PR or release. Run lint, type checks, unit tests, API tests, Playwright tests, fixture-based pipeline mock tests, storage safety checks, and Git public-safety checks."
---

# web-testing-release

Run the highest-signal checks available. At minimum: API storage tests, syntax checks, route mock tests, `git status --short`, and top-level public safety check before commit.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
