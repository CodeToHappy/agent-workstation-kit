# Agent Workstation Kit

**English** · [简体中文](README.zh-CN.md)

**Pick up a coding task in another agent, with its decisions and test evidence intact.**

[Try the demo](#try-the-demo) · [Walkthrough](examples/starter-project/README.md) · [Architecture](docs/architecture.md) · [CLI](docs/commands.md) · [Privacy](docs/privacy.md)

[![Tests](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT](LICENSE)

A second agent opens your project. Which branch is safe to edit? Why was the first fix rejected? Which commit passed the tests? Workkit keeps the answers beside the repository. A small local CLI connects five client guides, linked Git worktrees, Markdown memory and checks tied to the exact commits under review.

## Try the demo

With Git and Python 3.11+ (SQLite FTS5), run these commands in a terminal. On systems where Python is named `python3`, substitute that name.

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/demo.py --lang en
```

The [demo script](scripts/demo.py) creates a temporary orchard project. It exercises real Git commits and tests, then removes the temporary project. It uses a fictional handoff between Ada and Lin. No model account, package install or background service is required.

```text
03  FAIL · checking only apples misses negative pears
04  PASS · both inputs checked
05  STALE · another commit requires a fresh check
06  fruit-v1 → fruit-v2 · Check apples and pears.
07  DONE · 3 checks, 2 passes, 1 archive. History clean.
```

The first failure is intentional. The final check confirms that the repaired code passed again after a new commit. [Repeat the exercise by hand →](examples/starter-project/README.md)

## How it works

```mermaid
flowchart LR
    P["One project policy"] --> G["Five client guides"]
    P --> T["Task worktree"]
    M["Markdown decisions"] --> H["Handoff"]
    T --> H
    H --> C["Check task + base"]
    C -->|changed| T
    C -->|current| R["Review and merge"]
```

| Everyday question | Command | What you get |
| --- | --- | --- |
| Which instructions change? | `workkit guides` | A file preview for Codex, Claude Code, Gemini, Cursor and Copilot |
| Does the change need review? | `workkit route "edit" permissions/model.py` | A tier, a reason and the matching paths |
| Can I work in parallel? | `workkit task start fruit "Count fruit"` | A separate branch and sibling checkout |
| Where did we stop? | `workkit task handoff fruit` | Facts, decisions, rejected paths, next steps and evidence |
| What replaced this decision? | `workkit memory search fruit-v1` | The current text and the path from the old ID |
| Does the check still count? | `workkit task gate fruit` | A decision bound to the task and base commits |
| What would a public push expose? | `workkit audit --history` | A report on reachable commits, including deleted files |

## Use it in your own project

Install into an active virtual environment from the kit checkout. Replace `../my-project` with a trusted Git checkout that has an initial commit.

```sh
python -m pip install .
workkit --path ../my-project init
workkit --path ../my-project guides
```

Review `workkit.toml` before running `workkit --path ../my-project guides --apply`. Existing text outside generated sections stays in place. The toolkit keeps task data and memory under the primary checkout's `.git/workkit/`. They stay local when source code is pushed. Keep a separate backup if those records matter.

### Switch languages

Use `workkit --lang zh-CN --help` for one command, or set `WORKKIT_LANG=zh-CN` in your shell. `--lang en` switches back. JSON field names and user-authored text remain stable. [简体中文指南](README.zh-CN.md)

## Read next

- [Module map](docs/modules.md) links each mechanism to code and tests.
- [Command reference](docs/commands.md) covers exit codes, review and cleanup.
- [Integration boundaries](docs/extension.md) describes provider and remote-runner adapters.
- [Privacy checklist](docs/privacy.md) and [threat model](docs/threat-model.md) explain what the checks can miss.
- [Testing](docs/testing.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)

The documentation layout takes inspiration from [Knowledge Compiler](https://github.com/GoogleCloudPlatform/knowledge-compiler). This independent implementation uses the Python standard library and Git at runtime.
