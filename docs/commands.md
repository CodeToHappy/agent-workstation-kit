# Command reference

**English** · [简体中文](commands.zh-CN.md)

[Home](../README.md) · [Practice in a fresh project](../examples/starter-project/README.md)

Use `workkit` after installing the package, or `python -m workkit` from a source checkout. Put global options **before** the command. All examples below assume the CLI is installed and use a trusted local Git project.

## Language and location

```sh
workkit --lang en --help
workkit --lang zh-CN task --help
workkit --path ../orchard --lang en init
```

Set `WORKKIT_LANG` to `en` or `zh-CN` to change the default. A command-line choice wins. On first setup the chosen language seeds the instructions. Changing the display language later keeps existing rules, user text and JSON keys intact.

## Project setup and routing

```sh
workkit init
workkit guides
workkit guides --apply
workkit route "edit a typo" docs/intro.md
workkit route "investigate a deadlock" src/worker.py
```

Edit `workkit.toml` to choose targets and path patterns. Denied or review paths take priority. Architecture terms or three distinct top-level paths yield `deep`. Documentation-only work yields `quick`. Other work yields `standard`. Routing recommends a label. It never starts a model.

## Task lifecycle

Make an initial commit before starting a task. Work in the returned `path` and commit the intended changes there before running checks. These examples assume that the task contains a trusted Python test suite.

```sh
workkit task start fruit "Reject negative counts" --owner Ada
workkit task list
workkit task note fruit decision "Validate each input"
workkit task note fruit next "Try a negative second item"
workkit task handoff fruit
workkit task inspect fruit
workkit task check fruit python -B -m unittest
workkit task gate fruit
workkit task stats
```

Notes accept `fact`, `decision`, `rejected`, `next` and `evidence`. The handoff is a JSON string containing Markdown. For a required review, inspect the diff first. Pass the complete reviewed `oid` to `workkit task approve fruit FULL_COMMIT_ID`. A local acknowledgement is not an identity check. Run `gate` again immediately before merging.

`workkit task close fruit` archives and keeps the checkout. Alternatively use `workkit task close fruit --remove` after merging, while the task is still open. It refuses modified, unmerged or ignored files, and keeps the branch. `task list --all` includes archived tasks.

## Memory

```sh
workkit memory store fruit-v1 "First rule" "Check apples." --layer M2
workkit memory store fruit-v2 "Revised rule" "Check apples and pears." --layer M2 --supersedes fruit-v1
workkit memory search fruit-v1
workkit memory get fruit-v1
workkit memory search fruit-v1 --history --limit 3
workkit memory reindex
```

IDs use letters, numbers, hyphens and underscores. Choose a fresh ID for revisions. Search returns at most 5 results by default and accepts 1–50. Use [the layer guide](modules.md) to categorize notes.

## Audit and exit status

```sh
workkit audit --staged
workkit audit --history
```

The audit also works before initialization. A history scan needs a full clone with at least one commit.

| Exit | Meaning |
| --- | --- |
| 0 | Command completed. Inspect `route.blocked` before taking action. |
| 1 | Check failed, gate blocked or audit found a risk. |
| 2 | Invalid arguments, unavailable project or operation could not complete. |

For terminal-only usage and CI, see [Testing](testing.md).
