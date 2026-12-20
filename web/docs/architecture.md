# Architecture

The workspace page mounts the React workspace shell. The Next.js server proxies approved same-origin calls to FastAPI. PostgreSQL stores permissions, file manifests, immutable records, versioned library entries, plans, runs, conversations and moderation. Redis holds wake-up notifications and service heartbeats. The queue itself survives Redis restarts.

| Source | Responsibility |
| --- | --- |
| apps/api/src/main.py | Startup, schema, router registration and administration |
| accounts.py and core.py | Sessions, membership, access, storage confinement and audit |
| tables.py and inspection.py | Resumable transfer, parsing, structural checks and sample labels |
| study_cards.py and analysis.py | Published descriptions and numerical functions |
| runs.py and compute.py | Human approval, restartable computation and evidence |
| publishing.py | Figures, editor, responses, references and publication package |
| chat.py and worker.py | Conversation permissions, previews and serialized model access |
| apps/frontend/src/components | Project shell, studies, evidence, assistant and review UI |

The calculation container reads project data through a read-only mount. It uses sockets and has no network. The chat worker receives authorized text through PostgreSQL and has no input or inventory mount. Only the API reads inventory metadata. See [the storage contract](storage.md) and [the security model](security.md).
