# Connect your own tools

**English** · [简体中文](extension.zh-CN.md)

[Home](../README.md) · [Module map](modules.md) · [Trust boundaries](threat-model.md)

The portable core stops at local decisions and evidence. The following integration contracts are suggestions. No adapter connects to your infrastructure by default.

## Choose a model or request a review

```python
import json
import subprocess

def choose(prompt, files):
    run = subprocess.run(["workkit", "route", prompt, *files],
                         text=True, encoding="utf-8", check=True, capture_output=True)
    decision = json.loads(run.stdout)
    if decision["blocked"]:
        raise PermissionError("Denied file")
    if decision["review"] or decision["tier"] == "review":
        return "manual"
    return decision["label"]
```

Map the returned label to an approved model in your own process. Keep tokens in a credential manager. Use the stable fields rather than matching the translated reason. A denial stops dispatch even though the routing command itself completed successfully.

## Separate the roles

| Integration | Minimal input | Result to retain |
| --- | --- | --- |
| Build worker | Approved job type, source commit, base commit | Exit status, artifact digest, log reference |
| Review queue | Change ID, both commits, review scope | Reviewer identity from a trusted service |
| Session hook | Current task ID and explicit note categories | Short handoff after review |
| Read-only tools | Allowlisted query and result limit | Bounded excerpts with evidence IDs |
| Deployment verification | Approved artifact identity and environment label | Observed version, smoke result, rollback reference |
| Activity report | Aggregate counts from `task stats` | Local totals, without titles or prompts |

A remote check must match the source and base revisions when the result returns. Avoid forwarding raw command strings, credentials or entire chat transcripts. The local check ledger does not accept remote approval as proof by itself.

## Add a client

Extend `TARGETS` in [project.py](../workkit/project.py) and add a disposable test. Verify first apply, repeated apply, hand edits, non-English instructions, linked paths and both newline styles. Keep the package template and [language strings](../workkit/language.py) in sync.
