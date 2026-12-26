# Testing

The test suite builds disposable Git repositories under the operating system temporary directory. It does not access a user's home directory, network, provider credentials or a real project.

\`\`\`console
python -B -m unittest discover -s tests -t .
\`\`\`

The tests cover guide projection, manual edit protection, Windows newline normalization, path and junction rejection, task worktree lifecycle, exact commit receipts, failed check invalidation, handoff notes, Markdown memory successor chains, staged privacy checks and historical privacy checks.

To add a module, add a disposable test before changing its public behavior.
