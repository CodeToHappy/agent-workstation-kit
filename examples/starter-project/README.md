# Starter project

This miniature project demonstrates the full local loop without a network or model account.

\`\`\`console
cd examples/starter-project
git init -b stable
python -m pip install -e ../..
workkit init
workkit guides --apply
workkit task start apples "Count apples" --owner Ada
workkit task note apples decision "Use integers"
workkit task note apples next "Check negative values"
workkit task check apples python -B -c "print('example')"
workkit task handoff apples
git add . && git commit -m "start orchard"
workkit audit --history
\`\`\`

The check may remain blocked until the worktree contains a committed change. That is intentional. A receipt is tied to a real change and exact commits.
