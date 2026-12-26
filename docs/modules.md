# Module map

**English** · [简体中文](modules.zh-CN.md)

[Home](../README.md) · [How it works](architecture.md) · [Commands](commands.md)

Pick one recurring problem and adopt the smallest useful piece.

| Problem | Design choice | Implementation | Check |
| --- | --- | --- | --- |
| Guidance drifts across tools | Render one reviewed file into five formats | [Projector](../workkit/project.py) · [Template](../workkit/data/workkit.toml) | [Guide tests](../tests/test_project.py) |
| A small task consumes a large model | Choose a tier using path policy and task wording | [Router](../workkit/project.py) | [Tier tests](../tests/test_project.py) |
| Parallel edits collide | Give each task a separate Git worktree | [Tasks](../workkit/jobs.py) | [Branch tests](../tests/test_jobs.py) |
| A new session repeats old work | Save the latest facts, decisions, rejected paths and actions | [Ledger](../workkit/data/schema.sql) | [Handoff tests](../tests/test_jobs.py) |
| Search surfaces obsolete facts | Resolve old IDs before returning content | [Memory](../workkit/memory.py) | [Replacement tests](../tests/test_release.py) |
| A passing check is reused on new code | Track task and base IDs together | [Gate](../workkit/jobs.py) | [Receipt tests](../tests/test_jobs.py) |
| Private material remains in history | Inspect Git objects and commit metadata | [Scanner](../workkit/privacy.py) · [CLI helper](../scripts/audit_public.py) | [History tests](../tests/test_privacy.py) |
| A mixed-language team shares scripts | Translate human text and keep JSON keys stable | [CLI](../workkit/cli.py) · [Messages](../workkit/language.py) | [Language tests](../tests/test_languages.py) |
| Client setups diverge | Plan project-local skills, hooks and stdio registrations together | [Installer](../workkit/connect.py) | [Conflict and retry tests](../tests/test_connect.py) |
| Another agent cannot see task evidence | Offer six read-only tools and four client events | [MCP](../workkit/mcp.py) · [Events](../workkit/context.py) | [Hook tests](../tests/test_hooks.py) |
| Different wording misses an old incident | Combine lexical hits, path matches and optional embeddings | [Recall](../workkit/recall.py) | [Ranking and review tests](../tests/test_recall.py) |
| A task needs a different model | Route to an operator-configured program with explicit execution | [Dispatcher](../workkit/dispatch.py) | [Dispatch tests](../tests/test_operations.py) |
| A new clone needs selected knowledge | Encrypt a reviewed subset and check for conflicts on import | [Transfer](../workkit/transfer.py) | [Transfer tests](../tests/test_operations.py) |
| Open tasks and stale notes are hard to track | Generate a local HTML snapshot with no scripts | [Board](../workkit/board.py) | [Board tests](../tests/test_board.py) |

## When to save something

Use `task note` for the next operator. Use `memory store` for a reusable conclusion. The five layer labels are conventions for readers. The toolkit does not infer policy from them.

| Layer | Good example |
| --- | --- |
| M1 · Preference | Use short checklists in handoffs |
| M2 · Project rule | Validate each count before summing |
| M3 · Architecture | The inventory service stores integer units |
| M4 · Incident | A negative second item bypassed the first check |
| M5 · Progress | The validation patch is ready for review |

Run [the full example](../examples/starter-project/README.md) to see these pieces interact.
