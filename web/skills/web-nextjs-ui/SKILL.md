---
name: "web-nextjs-ui"
description: "Use when building the Next.js frontend, route groups, project sidebar, section tabs, chat panels, artifact viewers, and manuscript/figure pages."
---

# web-nextjs-ui

Build a quiet project dashboard, not a landing page. Use the layout in `docs/website_ui_product_spec.md`: left project nav, center content, right section-aware chat. Keep real writes behind API calls.

## Non-Negotiables

- Keep user data, outputs, logs, chats, generated figures, manuscripts, databases, and secrets out of Git.
- Prefer typed schemas, allowlists, provenance, and small tests over broad custom frameworks.
- If a change touches file upload, auth, project storage, job execution, shell, or external APIs, use `web-security-review` before finalizing.
