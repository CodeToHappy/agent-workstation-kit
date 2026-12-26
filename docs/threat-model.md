# Threat model

This is a local developer tool. Its main risk is accidental authority expansion.

| Component | Trust boundary | Main risk | Mitigation |
| --- | --- | --- | --- |
| \`workkit.toml\` | project input | a project asks for unsafe output or target files | validate schema, deny paths and generated-block hashes |
| guide projector | local filesystem | overwriting human edits or following a junction | content hashes, atomic replacement, link rejection |
| task runner | operator command | shell injection or stale test evidence | argv only, no shell, exact head/base receipt, clean-tree requirement |
| handoff notes | local SQLite | secrets copied into summaries | short values, privacy validation and no transcript capture |
| memory Markdown | local filesystem | a stale decision becomes current | explicit successor chain, history mode and cycle failure |
| FTS index | derived state | index corruption or stale results | rebuild from Markdown source |
| public audit | Git objects | old deleted material is published | staged and reachable-history scans before push |
| CI | public runner | executing untrusted project commands | read-only permissions, no credentials, pinned intent in review |

## STRIDE summary

- Spoofing: task ownership is a local label, not authentication. Add an authenticated service before multi-user use.
- Tampering: receipts bind a check to two commits. A host still needs protected branches and review.
- Repudiation: notes and check rows provide local evidence. They are not an immutable audit log.
- Information disclosure: privacy scanning is conservative but incomplete. Run approved secret scanners.
- Denial of service: checks have a timeout. Memory files and input sizes are bounded.
- Elevation of privilege: the kit never starts a provider or grants permissions. Host integrations must preserve that boundary.

## Out of scope

Remote orchestration, multi-tenant authorization, secret storage, model safety guarantees and publication approval are intentionally left to the integrating application.
