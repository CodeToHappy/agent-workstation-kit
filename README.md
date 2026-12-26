# Agent Workstation Kit

Portable, local-first building blocks for coding agents.

This project extracts a small set of engineering patterns that make an agent workstation easier to reproduce and audit:

- one project policy projected into multiple agent instruction files
- explicit task worktrees with evidence tied to one commit and one base
- explainable capability routing with human-review paths
- local Markdown memory with SQLite search and successor-safe history
- handoff notes that contain decisions, rejected approaches and next steps
- privacy checks for staged files and reachable Git history

The kit is designed for public repositories. It contains no provider credentials, company endpoints, customer data, or default network service.

## 60-second demo

Requirements are Python 3.11+ and Git.

\`\`\`console
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# Unix:    source .venv/bin/activate
python -m pip install -e .
mkdir orchard && cd orchard
git init -b stable
git config user.name Demo
git config user.email demo@example.org
workkit init
workkit guides --apply
workkit route "fix a documentation typo" docs/intro.md
workkit memory store old-plan "Old plan" "Use a local file." --layer M3
workkit memory store current-plan "Current plan" "Use a SQLite index." --layer M3 --supersedes old-plan
workkit memory search old-plan
git add . && git commit -m "start orchard"
workkit audit --history
\`\`\`

The final command returns the current successor and its redirect path while keeping the old note readable.

## What is included

| Module | Purpose | Main entry point |
| --- | --- | --- |
| Project guides | Render a reviewed policy into five client files | \`workkit guides\` |
| Task worktrees | Isolate changes and preserve handoff evidence | \`workkit task\` |
| Routing | Choose a capability budget from scope and policy | \`workkit route\` |
| Memory | Search local Markdown and follow replacements | \`workkit memory\` |
| Public audit | Scan staged files or all reachable history | \`workkit audit\` |

## Reproduction path

1. Read [the architecture](docs/architecture.md).
2. Try the [starter project](examples/starter-project/README.md).
3. Run the [test suite](docs/testing.md).
4. Read the [privacy model](docs/privacy.md) before adapting the scripts.
5. Copy the modules you need. Keep your provider adapters and credentials outside this repository.

\`\`\`console
python -B -m unittest discover -s tests -t .
\`\`\`

## Design boundaries

This repository deliberately does not include a resident model gateway, a hosted memory service, a browser login flow, a company workflow, or an automatic push command. Those are deployment choices and should be implemented behind explicit local interfaces.

A successful check is evidence for the exact commit and base recorded in the task database. It is not a general approval of a later checkout.

## License

MIT. See [LICENSE](LICENSE).
