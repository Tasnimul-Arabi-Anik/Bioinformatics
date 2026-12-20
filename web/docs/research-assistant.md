# Research assistant

The local calculation worker owns the fixed operation. A run can also request a plan review in task chat. This review cannot control calculations or access the input volume. Generating manuscript text is a separate user action after completion. If the assistant is unavailable, the tables, figures, measurements and run description remain available.

## Conversations and history

Each website account has private chat under the profile menu. Personal Codex messages use temporary conversations. Local task chat is visible to members and separated by task, area and model. Qwen 4 35B is the task model for collaborators, shared tasks, general work and statistics. Approved guidance notes can be used with either model. Publishing a note makes it reusable across that area. A note may seed a reviewed card variation but cannot define new operations.

Only the configured operator may continue a pinned original Codex session in an unshared task they own. Each of the three research areas has one original session. Comparative tasks use the selected related area. The browser shows only messages recorded for the current task and area. **Earlier thread context, including other tasks in that area, can be sent to OpenAI and may influence answers.** Use Qwen for isolated work. Sharing hides Codex replies and private drafts, including in the Word download. Material deliberately copied into instructions or saved in an editor becomes task content.

Browsing, choosing inputs and preparing proposals never sends data to a model. Codex previews show the new message, any reviewed guidance, the selected study summary, instructions, selected references and permitted numeric evidence. The website omits uploaded content, filenames, user-defined column names, paths and previous editor text from this automatic summary. User-entered text may contain private details. A preview expires in 15 minutes and can approve only one message. The preview does not enumerate historical thread content. Continuing a thread requires a separate history acknowledgement for each request.

## Operator setup

Use the host CLI account. Register the desired original session IDs in Administration. Verify the mappings locally before pinning them. From the web directory, set `SOURCE_PROFILE` to the local Codex profile holding the original rollouts. Run these commands as the signed-in workstation user.

```bash
docker compose --env-file .env.local exec -T pg psql -U bioresearch -Atc 'select area,thread from session_links' | python3 scripts/pin-sessions.py "$SOURCE_PROFILE"
python3 scripts/codex-chat.py --check
bash scripts/install-codex-chat.sh
```

The importer validates metadata, preserves the source and imports missing rollouts with the same thread IDs into the active profile. It never copies credentials or overwrites an existing thread. Imported copies continue independently of backups. The private pin file lives outside the mounted socket directory. Protect both profile directories and back them up separately from task snapshots. The check resumes each configured thread without starting a turn. Changing a link through the website alone cannot authorize a new thread. Refresh the page after the next worker probe.

The bridge opens one pinned thread per request using a temporary configuration, local sign-in, read-only sandbox and disabled tools. It checks the returned thread ID, provider and policy before submitting a turn. It accepts only the answer from that turn. A missing link, revoked permission, unexpected tool request or failed resume stops dispatch or reports failure. A worker restart marks interrupted cloud requests failed to avoid resending them automatically. See [the security model](security.md).
