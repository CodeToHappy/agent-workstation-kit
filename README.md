# Agent Workstation Kit

**English** · [简体中文](README.zh-CN.md)

**Hand off a coding task with its decisions, working branch and test evidence intact.**

[![Tests](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT](LICENSE)

[Run the demo](#try-the-demo) · [Architecture](#architecture) · [Walkthrough](examples/starter-project/README.md) · [Commands](docs/commands.md) · [Privacy](docs/privacy.md)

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

## Try the demo

Run this with Git and Python 3.11+ with SQLite FTS5. Substitute `python3` if needed.

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/demo.py --lang en
```

The script creates a temporary Git repository, commits changes, runs the tests and removes the project. Ada and Lin are fictional. The first test fails on purpose. No model account, package installation or background service is required. [Follow the exercise by hand →](examples/starter-project/README.md)

## Architecture

Workkit runs locally. Project policy can travel with the code. Task notes, check results and Markdown memory stay in the clone that created them.

[![Four Workkit modules turn policy, Git worktrees, notes and repository history into client guides, task handoffs, current rules and privacy reports. Local state stays under .git/workkit/.](assets/architecture.svg)](assets/architecture.svg)

[Open the architecture map](assets/architecture.svg) · [Trace a handoff](docs/architecture.md) · [Read the source by module](docs/modules.md)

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
