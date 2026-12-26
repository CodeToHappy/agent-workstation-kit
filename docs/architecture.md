# How a task moves between agents

**English** · [简体中文](architecture.zh-CN.md)

[Home](../README.md) · [Commands](commands.md) · [Example](../examples/starter-project/README.md)

## Inside the local CLI

[![Policy, worktrees, Markdown notes and Git history enter four local modules. The ledger, memory and search index remain under .git/workkit/.](../assets/architecture.svg)](../assets/architecture.svg)

Read across each row from input to command group to result. The bottom band lists the files that stay on this machine. The [Orchard replay](../assets/orchard.gif) shows the handoff and the checks in action.

## One policy, several clients

Commit `workkit.toml` after reviewing its rules. `guides` reads the policy from the main checkout. It previews a list of files. With `--apply` it appends or refreshes a marked section in each file. The marker holds a digest of the generated text, normalized across LF and CRLF. A manual change inside the section stops the plan before writing. A later write failure can leave earlier targets updated. Inspect the diff before committing.

## One task, two commits to track

```mermaid
sequenceDiagram
    participant A as Ada
    participant W as Workkit
    participant L as Lin
    A->>W: Start at base B, record a decision
    L->>W: Read the handoff and commit H
    W->>W: Check clean H on B
    W-->>L: Save result for (H, B)
    L->>W: Commit H2
    W-->>L: Reject old result, check again
```

The primary checkout supplies the base branch. A sibling directory holds the new branch. The primary checkout and linked worktrees share the Git common directory, so either agent can read the same ledger. Each check stores the task commit, base commit, result and duration. The gate requires a clean checkout, the current base as an ancestor, a current passing check and any required review.

## What survives a new session

| Location | Contents | Lifetime |
| --- | --- | --- |
| `workkit.toml` and generated guides | Reviewed project instructions | Shared if committed |
| `.git/workkit/state.sqlite` | Tasks, notes, checks and review IDs | Local to this clone |
| `.git/workkit/memory/*.md` | Human-readable decisions | Local, back up separately |
| `.git/workkit/memory/index.sqlite` | Search cache | Rebuild with `memory reindex` |

## Following a decision

If `fruit-v2` declares `supersedes: [fruit-v1]`, the search index points from the old ID to the new one. Searching the old ID returns the current summary and body once. Reading the old ID directly preserves the original evidence. Missing, ambiguous and cyclic chains raise an error. Keep notes small. Each search checks the Markdown source for changes. This baseline favors inspectability over very large collections.

The code is mapped in [Modules](modules.md). See [Threat model](threat-model.md) for trust assumptions.
