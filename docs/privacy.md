# Before you publish

**English** · [简体中文](privacy.zh-CN.md)

[Home](../README.md) · [Threat model](threat-model.md) · [Private reporting](../SECURITY.md)

A file deleted yesterday can still be in the history you push today. Review the branch you will publish, including every parent commit. A separate repository with fictional examples is usually easier to review than a copy of a private working directory.

## Run the checks

From the repository being inspected, use the installed CLI. The first command scans the full index, including unchanged tracked files. The second walks every commit reachable from `HEAD`.

```sh
workkit audit --staged
workkit audit --history
git diff --check
git diff --cached --check
```

For names only you know, create a UTF-8 file **outside** the repository with one literal phrase per line. Run this from the kit checkout when reviewing the kit itself. The [helper](../scripts/audit_public.py) also works from another project when invoked by its full path.

```sh
python scripts/audit_public.py --history --terms ../private-terms.txt
```

The scanner checks Git paths, commit authors and messages, and UTF-8 blob content. It reports categories, revision prefixes and file labels. It flags links, submodules, binary files and files larger than 1 MiB for manual review. It rejects shallow history. A failed scan must block publication.

## What needs human review

Set `WORKKIT_PRIVATE_TERMS` to an **absolute path outside Git** to use a private UTF-8 terms file during normal operation. Each nonblank line is a literal phrase. The check is case-insensitive. A configured but unreadable file blocks setup. The memory index is revalidated when the term list changes. Never commit the list, model files, exported boards or encrypted handoff bundles.

Local does not automatically mean private. A connected assistant can send hook summaries and requested MCP responses to its provider. The hook uses task notes, the latest question or an edit path. It does not ingest chat transcripts. The notes and dashboard are readable by anyone with access to the same local account. Review each project before enabling integrations. `sync export` includes the selected notes and their related evidence, even where that evidence contains older facts. Read the originals before applying.

- Inspect public identity, copyright, licenses and the right to publish each asset.
- Check diagrams, screenshots, private hostnames, client names, business examples, shell histories, local paths and generated output.
- Check other branches, tags, release attachments and external storage separately. Only the selected history is scanned.
- Review local records before exporting them. `.git/workkit/` is local and **unencrypted**. Do not copy that directory into an example.
- Use an independent secret scanner. Pattern matching can miss secrets and can also report harmless examples. If something leaked, rotate it first and follow [Security](../SECURITY.md).

A clean report means no configured pattern fired on the objects inspected. It cannot establish ownership or confidentiality.
