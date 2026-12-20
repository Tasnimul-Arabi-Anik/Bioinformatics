# Security review

Require invitation, session, project membership and role checks for each action. Owner and editor permissions allow proposing and approving runs. Commenters can read and review. Suspended accounts and archived projects cannot start work. Check the approver again when the worker begins and before publication. Handle repeated approval and cancellation under row locks.

Never accept a client path, command, executable or database location. Permit only server-owned calculations. Keep project inputs read-only in the calculation container. Keep authentication material out of chat, build context and Git. Preserve the explicit Codex preview and verify that changed messages fail approval. Treat uploaded cells and chat as untrusted data.

Public examples must contain synthetic placeholders. The development stack assumes a trusted local OS and Docker administrator. Keep the production application on loopback or a private authenticated network. See [the host security model](../../docs/website_security_model.md).
