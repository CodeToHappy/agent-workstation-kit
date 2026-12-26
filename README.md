# Agent Workstation Kit

**English** · [简体中文](README.zh-CN.md)

**Switch coding agents without starting the task over.**

Workkit gives the next agent a working branch, the decisions behind it and a live answer to “does the last check still count?” It keeps this information in your Git checkout. Use it when you alternate between tools, split work across sessions or want to stop debugging the same mistake.

[![Tests](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT](LICENSE)

[Try the handoff](#try-the-handoff) · [Connect a project](#connect-a-project) · [Client support](#client-support) · [Architecture](#architecture) · [Privacy](docs/privacy.md)

## Why use it?

| What interrupts your work | What changes with Workkit |
| --- | --- |
| You updated a rule in one client. Another agent still follows the old one. | **Write it once.** Preview five client guides, a handoff skill and local MCP settings from one project policy. |
| You switch tools halfway through a fix. The new session retries an idea you already rejected. | **Resume in the task worktree.** Read decisions, rejected paths, next steps and the current gate together. Supported hooks do this at session start. |
| The same defect returns months later. A search finds the original, obsolete fix. | **Bring back the current rule.** Match the file being edited, follow replacement IDs and keep expired conclusions out of automatic hints. |
| Yesterday's checks passed. Someone has since changed the branch or its base. | **Verify the exact revision.** Either change invalidates the receipt. A failed rerun also blocks the gate. |

## Try the handoff

No account, editor plug-in or model download required. In a terminal with Git and Python 3.11+ including SQLite FTS5, run the following. Substitute `python3` where needed.

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/relay.py --lang en
```

Ada records a rejected approach and a next step. Lin starts in the same task checkout. The [exercise](scripts/relay.py) sends simulated client events to the actual hook, runs a real test and asks a separate MCP process to read the result.

```text
02  Ada → Lin · SessionStart restored the next step
    Test a negative second count
03  Two cases → one reviewed rule · basket.py
    Validate both inputs before adding
04  A simulated write to .env was denied.
```

Add `--board orchard.html` to keep a sample dashboard. The temporary project is removed automatically. To watch a passing test become stale, run `python scripts/demo.py --lang en` or open the replay below.

[![Orchard CLI replay. Ada hands a task to Lin. A negative input fails a check, a new commit invalidates a pass, and a fresh check clears the gate.](assets/orchard.gif)](examples/starter-project/README.md)

*26.7 seconds · Actual [Orchard demo](scripts/demo.py) results, condensed to key fields. [Open the GIF](assets/orchard.gif) · [Recreate it](docs/testing.md#rebuild-the-replay)*

<details>
<summary>Read the eight steps without animation</summary>

1. `guides --apply` writes the five files in the preview.
2. `task handoff fruit` gives Lin the decision to check both fruit counts before adding.
3. Checking only apples misses a negative pear count. The test returns `code: 1` and `accepted: false`.
4. Checking both inputs makes the test pass.
5. A documentation commit changes the task revision. `task gate fruit` reports `ready: false` and `missing or stale check`.
6. A new check on that same revision restores `ready: true`.
7. `memory search fruit-v1` follows `fruit-v1 → fruit-v2` and returns the revised rule.
8. `task stats` reports three checks, two accepted and one task archived.

</details>

## Connect a project

Install from this checkout in a virtual environment. Make sure the installed `workkit` command is on your agent's PATH. Go to a **trusted Git project** with an initial commit.

```sh
python -m pip install .
cd ../my-project
workkit init
workkit connect
```

Review `workkit.toml` and the list of target files before applying. Use `workkit guides` for instructions alone. The full setup writes project files only. It never grants client trust.

```sh
workkit connect --apply
git status --short
workkit doctor
```

Review the generated files. Commit only the ones you intend to share **before** creating a new task so the worktree inherits them. Approve the project hooks and server in your client if prompted. Do not commit existing credentials or machine-specific settings.

### The first time you switch agents

```sh
workkit task start fruit "Reject negative counts" --owner Ada
workkit task note fruit rejected "Checking the total can hide a negative item"
workkit task note fruit next "Test a negative second count"
workkit memory store counts "Validate each input" "Check both counts before adding" --layer M2 --touches basket.py
```

Open the returned `path` in the second agent. The session hook reads the current branch and handoff. Without hooks, run `workkit task resume` there. The following commands work independently of the client.

```sh
workkit context --file basket.py
workkit task checkpoint
workkit board
```

The board is a private HTML snapshot. Open the returned path locally to inspect pending reviews, active work and the latest checks. The [step-by-step exercise](examples/starter-project/README.md) covers verification and cleanup.

## Client support

| Client | Shared instructions | MCP settings | Automatic handoff and edit hooks |
| --- | --- | --- | --- |
| Codex | `AGENTS.md` | `.codex/config.toml` | `.codex/hooks.json` |
| Claude Code | `CLAUDE.md` | `.mcp.json` | `.claude/settings.json` |
| Gemini CLI | `GEMINI.md` | `.gemini/settings.json` | Use MCP or CLI |
| Cursor | `.cursor/rules/workkit.mdc` | `.cursor/mcp.json` | Use MCP or CLI |
| VS Code with Copilot | `.github/copilot-instructions.md` | `.vscode/mcp.json` | Use MCP or CLI |

`connect` also writes a handoff skill for the selected clients. These are generated configurations. Client versions, workspace trust and skill discovery determine what runs. [Configuration and verification](docs/extension.md)

## What stays local

The default runtime uses Python, SQLite and Git. Notes, checks and search caches live under `.git/workkit/`. They are **unencrypted locally**. The hook never reads a chat transcript. It summarizes recorded notes and the live Git state. A connected client may send returned context to its model. Review sensitive data before connecting.

| Optional capability | How to enable it | Boundary |
| --- | --- | --- |
| Semantic search | Install `.[semantic]` and select a local ONNX model | No automatic downloads. Missing or incompatible models fall back to lexical and path search. |
| Model dispatch | Set operator-owned runner arguments and use `dispatch --run` | Preview by default. Denied and review paths stop execution. The runner may use the network. |
| Cross-device handoff | Install `.[sync]` and preview an encrypted export | Transfer selected notes manually. No source tree, client secrets or check receipts are bundled. |
| Incident learning | Run `memory review`, then preview `memory promote` | File overlap creates a candidate. The operator reviews and applies a specific plan. |

[Configure optional features](docs/extension.md) · [Command reference](docs/commands.md) · [Threat model](docs/threat-model.md)

## Architecture

Core commands share local state. Hooks and the read-only MCP server call the same functions. A Workkit gate reports readiness locally. Your team still controls branch protection and merging.

[![Workkit core commands, their inputs and private state](assets/architecture.svg)](assets/architecture.svg)

[Module map](docs/modules.md) · [Testing](docs/testing.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md) · [简体中文](README.zh-CN.md)

Documentation layout inspired by [Knowledge Compiler](https://github.com/GoogleCloudPlatform/knowledge-compiler). Workkit is an independent project.
