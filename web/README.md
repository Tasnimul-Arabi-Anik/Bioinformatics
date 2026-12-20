# BioResearch

BioResearch is an invite-only bioinformatics workbench on a private PC. Upload supported files, compare fixed study cards and approve a local calculation. Every successful study saves evidence, editable figures and a draft report. Open [the dashboard](http://localhost:3100).

[Project goal](PROJECT_GOAL.md) · [Roadmap](ROADMAP.md) · [Contributor tasks](TASKS.md) · [Contributing](CONTRIBUTING.md) · [Architecture](docs/architecture.md)

## First sign-in

Open the private file `~/.local/share/bioresearch/first-invitation.txt` on this PC. Select **I have an invitation code**. Enter the code, name, email and a password of at least 12 characters. The one-time invitation expires in seven days. Only the first administrator can use it. The host operator can replace an expired initial invitation before registration with `bash scripts/first-invitation.sh`. The command invalidates any earlier unused bootstrap code.

Administrators create email-bound invitations in Administration and deliver them privately. A project owner can share a project with a registered address in My Projects. Editors can modify the task contents. Commenters can read, download, discuss and add reviewer comments. Reviewers can only receive commenter access. Archive and restore from the task settings. Archiving keeps all content and quota usage.

## Start an analysis

Select **New Analysis**. Add FASTA, FASTQ or completed measurements under **Data & Samples**. Choose a compatible card, inspect its steps and select **Review plan**. In **Running Jobs**, select **Approve & run**. Use **Results** for CSV tables, **Figures** for PNG, PDF and SVG, and **Research Reports** for Word drafts with evidence. Comments can create follow-up plans without overwriting a result.

Read [the workflow](docs/user-experience.md), [supported calculations](docs/analysis-cards.md) and [upload limits](docs/storage.md). These calculations describe files and measurements. Neither the central inventories nor the chat provide biological pipeline execution. Publication-inspired displays use [Wilkins et al.](https://pubmed.ncbi.nlm.nih.gov/30816235/) and [Li et al.](https://pubmed.ncbi.nlm.nih.gov/40676500/) as examples. Check every citation before use.

The optional report editor saves revisions and links to evidence. Wait for the saved indicator before exporting. Publication ZIP includes Word documents, selected figures, tables, run metadata, references and reviewer responses. The per-run Word download includes the original run figures and draft, even if you have made no editorial changes.

## Chat and feedback

Choose AI Assistant to ask a private question even when there are no tasks. Press Enter to send, or Shift+Enter for a new line. Select a research area to change conversations. In a task, use Private chat to exclude task content. Return to Project chat to attach a saved result. The selected model and text size are saved on this device. Settings offers 16, 18 and 20 pixel base sizes.

- **Codex** uses the signed-in workstation CLI account through a private Unix socket. Only the administrator named by the opaque `BIOWEB_CODEX_OWNER` ID can choose it, in their own tasks and private chat. The CLI loads its current sign-in for each request. An independent browser login does not change this CLI account. Each request sends text to OpenAI and can count against the active plan. Preview and approve each request. The bridge receives the exact approved messages, including any typed text, optional reviewed guidance and aggregate summary. Raw inputs, conversation history and draft sections stay local.
- **Qwen 4 35B** runs locally through the separate Ollama service on port 11435. Qwen 3.6 27B remains available. Local context stays scoped to the model, project and area. No request silently switches providers.
- **Session links** in Administration associate a Codex session ID and an editable guidance note with each research area. Review and approve notes before use. Approved notes become reusable by users in the area. The chat checkbox controls inclusion in a request. Each session link preserves the historical conversation. The website never resumes it or copies the raw transcript. Changing an ID records a new association and requires another note for review.
- **Feedback** in the sidebar accepts bug reports and suggestions. Use the buttons below an answer to rate it or add details. The feedback inbox shows only the submitted note, area, rating, date and review status. These reports stay separate from reusable guidance.

### Host services

Run `codex login status` as the workstation user to verify the current CLI login. To install or update the helper, run `bash scripts/install-codex-chat.sh` from this directory with that CLI on PATH. The helper uses the default Codex home on this host. The API and worker never mount the Codex credential store. The worker mounts only the private socket directory. Monitor the user services with `systemctl --user status bioresearch-codex qwen4-local`. They run under the user service manager and may require the OS user session to be active. Keep `BIOWEB_CODEX_OWNER` empty to disable Codex. After changing the owner or model configuration, recreate both API and worker with the same environment file.

## Local operations

Use this directory as the working directory. Keep `.env.local` private and use the same environment file on every Compose call. Start from a private copy of the settings with `cp -n .env.example .env.local`. The deployment expects UID 1000, an already mounted HDD, Docker with Compose, a local Ollama service, Node 24 and Corepack. Install dependencies from the lockfile and build the frontend before building images.

```bash
corepack pnpm install --frozen-lockfile
NEXT_TELEMETRY_DISABLED=1 corepack pnpm --filter @bioinformatics-web/frontend build
docker compose --env-file .env.local build api frontend
docker compose --env-file .env.local up -d
docker compose --env-file .env.local ps
curl -fsS http://localhost:3100/api/health
```

The web server binds 127.0.0.1 on 3100 and proxies same-origin API requests to 127.0.0.1 on 8100. Docker restarts services after boot unless manually stopped. PostgreSQL and Redis have isolated socket volumes and no TCP listeners. Keep Docker access restricted to trusted operators. The worker uses the selected model for each message. Ollama runs outside Compose. Adjust model and thread settings in `.env.local`. A generation can take several minutes on CPU. The model must already be installed.

Put explicitly approved FASTA, FASTQ, CSV, TSV or XLSX files in `/mnt/storage/projects/.approved-imports/` for an administrator to copy into an editable task. Ordinary users cannot list this directory. Always restore the HDD mount before starting services. Existing projects are never scanned for automatic import.

### SSH access

From a trusted client with SSH connectivity to the host, run `ssh -N -L 3100:127.0.0.1:3100 user@host` using the appropriate account and host. Keep the tunnel open and visit [localhost](http://localhost:3100) in the client browser. The public GitHub repository contains source only.

### Private HTTPS

Set `BIOWEB_TAIL_ORIGIN` in `.env.local` to this machine’s HTTPS tailnet origin including port 8443 and no trailing slash. Recreate the web and API services if it changes. With [Tailscale Serve enabled](https://tailscale.com/docs/features/tailscale-serve), run the commands below. Confirm the tailnet access rules and test login from a permitted device. Leave Funnel disabled.

```bash
tailscale serve --bg --https=8443 http://127.0.0.1:3100
tailscale serve status
```

### Backup and recovery

On startup and every 24 hours the backup service writes a PostgreSQL dump, an archive of only the registered account folders, and checksums in a private timestamped folder under `/mnt/storage/projects/.bioresearch-backups/`. This is a full local copy on the same disk. Monitor free space, rotate older snapshots and keep encrypted off-device copies for disk failure recovery. There is no automatic deletion. For a manual snapshot run `docker compose --env-file .env.local run --rm backup --once`.

For recovery, stop writers and use a fresh database and an empty replacement projects directory. From the selected snapshot verify `sha256sum -c SHA256SUMS`. Load `workspace.dump` with `pg_restore --exit-on-error` into the fresh database. Extract `files.tar` into the empty replacement directory as the application UID. Check account and file counts, sign-in, a known file checksum and a Word export before switching over. Revoke restored sessions and unused invitations. Keep the old volumes intact until recovery is verified.

## Test commands

- `bash scripts/test-api.sh` builds the API, exercises the real PostgreSQL and Redis paths on disposable volumes, and runs the storage, legacy fixture, calculation, export and access tests.
- `corepack pnpm --filter @bioinformatics-web/frontend typecheck` checks frontend types.
- After building both images, `bash scripts/browser-stack.sh` starts a separate local stack on 3110 and 8110. Run `python scripts/browser-check.py` with Python Playwright and its Chromium browser installed. This uses synthetic data and calls local Ollama. For the optional Codex check, `python scripts/chat-check.py` uses synthetic prompts against the current CLI sign-in and local Qwen, and replaces only disposable browser services. Run `bash scripts/browser-stack.sh stop` to discard the test containers and volumes. The synthetic HDD files under `.bioresearch-smoke` are separate from live tasks.
- The production schema lives in `apps/api/src/db/workspace.sql`. The earlier schema, mock tools and development routers are historical fixtures. The production app mounts only authenticated workspace routes and public login, registration and health endpoints.
