# Verify a checkout

**English** · [简体中文](testing.zh-CN.md)

[Home](../README.md) · [Commands](commands.md)

Run these commands from a complete clone with Git and Python 3.11+ built with SQLite FTS5.

```sh
python -B -X utf8 -m unittest discover -s tests -t .
python -B -X utf8 scripts/demo.py --lang en
python -B -X utf8 scripts/demo.py --lang zh-CN
python -B -X utf8 scripts/audit_public.py --history
git diff --check
```

The suite creates temporary repositories and sets an example identity inside them. The link test uses a mock on systems that cannot create symbolic links. The publication audit reads the real checkout, including author metadata. Use a public no-reply address or an example address for synthetic commits.

## Read the signals

| Signal | Expected behavior |
| --- | --- |
| Repeated guide generation | Empty list after a successful apply |
| Old memory ID | Current body plus the redirect chain |
| Worktree edited or base changed | Gate refuses stale evidence |
| Review-required path | Explicit review bound to both commits |
| Sensitive data removed in a later commit | History scan still catches the old blob |
| Translated page | Link to the same page in the other language |
| Demo | One intentional failure, two successful checks and one archived task |

The [CI workflow](../.github/workflows/test.yml) runs on clean checkouts. A successful test suite does not certify that an arbitrary project can be published. See [Privacy](privacy.md).
