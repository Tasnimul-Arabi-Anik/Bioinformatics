# Development guide

Work from the web directory with Node 24, Corepack, Python and Docker Compose on Linux. The scripts below use disposable PostgreSQL and Redis volumes. CPU fixtures require no live inference service.

```bash
corepack pnpm install --frozen-lockfile
corepack pnpm --filter @bioinformatics-web/frontend lint
corepack pnpm --filter @bioinformatics-web/frontend typecheck
NEXT_TELEMETRY_DISABLED=1 corepack pnpm --filter @bioinformatics-web/frontend build
bash scripts/test-api.sh
```

Use Ruff on apps/api for static checks. For opt-in browser tests follow [the host instructions](../README.md). Never run a test against a production database. The optional chat test uses a synthetic prompt, a synthetic table and a connected CLI account. It can consume account usage.

Acceptance requires an independent numeric fixture, correct access denial, an upload and approval round trip, replay protection, linked outputs and a regression test for changed behavior. Check phone and desktop layouts for changes to navigation. Review the staged diff, run the repository safety check from the repository root and summarize any gaps.
