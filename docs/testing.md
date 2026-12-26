# Verify a checkout

**English** · [简体中文](testing.zh-CN.md)

[Home](../README.md) · [Commands](commands.md)

Run these commands from a complete clone with Git and Python 3.11+ built with SQLite FTS5.

```sh
python -B -X utf8 -m unittest discover -s tests -t .
python -B -X utf8 scripts/demo.py --lang en
python -B -X utf8 scripts/demo.py --lang zh-CN
python -B -X utf8 scripts/relay.py --lang en
python -B -X utf8 scripts/relay.py --lang zh-CN
python -B -X utf8 scripts/audit_public.py --history
git diff --check
```

The suite creates temporary repositories and sets an example identity inside them. The link test uses a mock on systems that cannot create symbolic links. The publication audit reads the real checkout, including author metadata. Use a public no-reply address or an example address for synthetic commits.

The relay exercise simulates the client events in a temporary checkout and queries a real local MCP subprocess. It does not sign into any editor. Install the sync extra for encrypted transfer tests. CI includes this dependency. The portable semantic test uses a deterministic encoder. To exercise a real model, configure it as described in [Extensions](extension.md) and check `workkit doctor` before searching.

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

## Rebuild the replay

The [renderer](../scripts/render_demo.py) runs the same [offline exercise](../scripts/demo.py) as the CLI. It selects fields from the actual JSON responses and formats the handoff Markdown. It abbreviates commit IDs, shows the interpreter as `python`, and adjusts the playback speed. It never reads the desktop or terminal history. The commit IDs belong to the temporary orchard, so they vary between runs.

Only the renderer needs Pillow. From the kit root, use an isolated Python environment and a fresh output directory.

```sh
python -m pip install "Pillow>=10"
python -X utf8 scripts/render_demo.py --out out/replay
```

The default writes both languages. For one language, add `--lang en` or `--lang zh-CN`. If needed, set `WORKKIT_FONT_BODY`, `WORKKIT_FONT_BOLD`, `WORKKIT_FONT_MONO`, `WORKKIT_FONT_HAN` and `WORKKIT_FONT_HAN_BOLD` to local font files. The last two must cover Simplified Chinese. The SVG maps are editable directly in [assets](../assets/architecture.svg).

Inspect all scenes before publishing a replacement. The repository [release helper](../scripts/audit_public.py) lists reviewed GIFs separately by exact path and SHA-256 when run from this checkout. A changed byte or a renamed copy triggers review. Retain old digests for history. The installed `workkit audit` command still flags all binaries.
