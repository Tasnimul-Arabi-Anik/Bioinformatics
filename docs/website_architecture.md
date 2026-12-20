# Website architecture

The private BioResearch release runs from `web/compose.yaml`. Next.js serves the workspace on loopback port 3100. Its same-origin API handler forwards allowlisted request headers to FastAPI on loopback port 8100. Tailscale Serve can expose the workspace privately on 8443. FetchM is separate.

A dedicated PostgreSQL volume stores accounts, hashed invitations and sessions, membership, immutable records, card versions, transcripts, queues and activity. The API applies `web/apps/api/src/db/workspace.sql` idempotently at startup. No legacy database is upgraded in place. The Redis socket handles rate limits and worker notifications. PostgreSQL holds durable queue state. A single worker rechecks membership before calling local Ollama on loopback port 11435 or the local operator-only Codex bridge. The bridge uses the workstation CLI session over a host Unix socket. Authentication, authorization, analysis, figure rendering and document generation are server-side.

See [the operations guide](../web/README.md) for configuration, snapshot recovery, validation and deployment commands.

A separate calculation worker has no network and reads project inputs through a read-only mount. PostgreSQL stores proposals, approvals, versions, evidence and draft reports. The calculation and chat workers use distinct advisory locks and queues. See [module ownership](../web/docs/architecture.md) and [the study lifecycle](../web/docs/analysis-cards.md).

The task URL selects one of six steps. Personal progress lives in task_views. A plan consultation is optional at approval. Manuscript generation is a separate, explicit request linked to completed evidence. The bridge checks a local pin before continuing a private area thread.
