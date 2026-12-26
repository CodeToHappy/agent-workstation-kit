# Orchard · a two-agent handoff

**English** · [简体中文](README.zh-CN.md)

[Home](../../README.md) · [Commands](../../docs/commands.md) · [Demo source](../../scripts/demo.py)

The [basket](basket.py) adds two fruit counts. Its [tests](test_basket.py) expect a negative count to raise `ValueError`. Can a second agent pick up the fix without the first conversation?

## One command

From the root of the kit checkout, run `python scripts/demo.py --lang en`. The script uses an isolated temporary directory and checks the expected results. No local project is changed.

## Try it yourself

These commands use a fresh sibling directory called `orchard`. Pick another name throughout if it already exists. Start at the kit root with an active Python environment. Each step uses the same terminal.

```sh
python -m pip install .
python -c "from pathlib import Path; import shutil; p=Path('../orchard'); p.mkdir(); shutil.copy('examples/starter-project/basket.py', p); shutil.copy('examples/starter-project/test_basket.py', p)"
cd ../orchard
git init -b stable
git config user.name Orchard
git config user.email demo@example.org
workkit init
git add -- basket.py test_basket.py workkit.toml
git commit -m "start orchard"
workkit task start fruit "Reject negative counts" --owner Ada
workkit task note fruit decision "Check each count before adding"
workkit task note fruit next "Fix negative pears"
workkit task handoff fruit
```

The output of `start` identifies the sibling checkout. From the original `orchard` directory, run the first test in that checkout.

```sh
cd ../orchard.workkit/fruit
python -B -m unittest test_basket
```

Expect a failure because `count(2, -1)` returns 1. Replace **only the function** in `basket.py` in this worktree.

```python
def count(apples, pears):
    if min(apples, pears) < 0:
        raise ValueError("negative fruit count")
    return apples + pears
```

Commit the change in this checkout and run the check against the new revision.

```sh
git add -- basket.py
git commit -m "validate both counts"
workkit task check fruit python -B -m unittest test_basket
workkit task gate fruit
```

Expect `accepted: true` and `ready: true`. A new commit will invalidate the result. To finish, return to the original checkout. Merge only after review.

```sh
cd ../../orchard
git merge --ff-only kit/fruit
workkit task close fruit --remove
workkit task stats
workkit audit --history
```

The worktree is removed, the branch stays and the archived handoff remains readable. [Inspect the storage model →](../../docs/architecture.md)
