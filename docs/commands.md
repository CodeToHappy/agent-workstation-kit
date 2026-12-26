# Commands

Initialize a project from its main checkout:

\`\`\`console
workkit init
workkit guides
workkit guides --apply
\`\`\`

Choose a capability budget without starting a provider:

\`\`\`console
workkit route "debug a deadlock" src/worker.py
workkit route "update docs" docs/intro.md
\`\`\`

Manage an isolated task:

\`\`\`console
workkit task start orchard "Count apples" --owner Ada
workkit task note orchard decision "Use integers"
workkit task check orchard python -B -m unittest
workkit task gate orchard
workkit task handoff orchard
workkit task close orchard
\`\`\`

Run local memory:

\`\`\`console
workkit memory store old-plan "Old plan" "Use a local file." --layer M3
workkit memory store current-plan "Current plan" "Use a SQLite index." --layer M3 --supersedes old-plan
workkit memory search old-plan
workkit memory get old-plan
workkit memory search old-plan --history
\`\`\`

Audit before publication:

\`\`\`console
workkit audit --staged
workkit audit --history
\`\`\`
