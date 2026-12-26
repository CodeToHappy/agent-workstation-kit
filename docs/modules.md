# Modules

## \`workkit.project\`

Initializes a project, validates \`workkit.toml\`, projects five guide targets, and explains a routing decision.

## \`workkit.jobs\`

Creates a linked worktree named from a validated task identifier. Notes are short, categorized and stored in private SQLite. A check accepts only a clean checkout at the same head and base that were planned.

## \`workkit.memory\`

Stores Markdown notes and rebuilds a local FTS index. The index can be deleted and recreated. \`supersedes\` changes the default read path without deleting evidence.

## \`workkit.privacy\`

Scans staged content or all reachable Git history. It catches common secret shapes, private addresses, machine paths, suspicious filenames and local terms supplied by the operator.
