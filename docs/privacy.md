# Privacy model

The safest public workstation kit starts by deciding what it will never contain.

## Data classes

| Class | Default treatment |
| --- | --- |
| project source | may be committed after review |
| task title and short notes | local SQLite only |
| credentials and private keys | never accepted by the public audit |
| local paths and private addresses | findings, never printed as matches |
| deleted Git blobs | scanned when history mode is selected |
| generated indexes | rebuildable, usually ignored |

## Why history scanning matters

Deleting a file from the current tree does not remove it from Git history. The audit walks reachable commits and checks each tree object. It reports a category, revision prefix and redacted file label. It does not echo the matched value.

Run before a public push:

\`\`\`console
workkit audit --staged
workkit audit --history
git diff --check
\`\`\`

The audit is intentionally conservative. Review every finding. Do not rely on a regular expression as proof that a repository is safe.

## Adapting local terms

Put private terms in a local file outside Git and pass them to the Python API, or create a small wrapper. Do not commit a list of internal names. The sample tests use temporary strings and never use production labels.

## Safe defaults

- no network calls
- no shell interpolation for checks
- no automatic provider selection
- no automatic publication
- no overwrite of linked paths
- no task transcript capture
- no content values in audit output
