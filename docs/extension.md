# Connect agents and move context

**English** · [简体中文](extension.zh-CN.md)

[Home](../README.md) · [Commands](commands.md) · [Threat model](threat-model.md)

## Start with one trusted repo

Install Workkit from the source checkout into an active Python 3.11+ virtual environment. The editor processes must be able to run `workkit` from PATH. In your project, review `workkit.toml` and set `targets` to the clients you actually use. Then preview the files.

```sh
workkit init
workkit connect
workkit connect --apply
git status --short
workkit doctor
```

The preview lists changed paths. Apply merges JSON entries and appends the Codex TOML table. Existing unrelated entries survive. JSON formatting may change. A conflicting server name, edited skill or invalid client settings stop planning. Back up your settings and review the diff. Each file is replaced individually. Running the same install again should return `[]`. Removing a target from the list does not uninstall its files.

Review and commit the intended project files before opening a task so its worktree includes them. In each additional clone, run `workkit init` to initialize local state. No installation changes global trust or user settings. Use the client's trust and server controls to review the new entries.

| Target | Instruction file | Skill location | Project integration |
| --- | --- | --- | --- |
| `codex` | `AGENTS.md` | `.agents/skills/workkit` | [MCP](https://developers.openai.com/codex/mcp) and [hooks](https://developers.openai.com/codex/hooks) |
| `claude` | `CLAUDE.md` | `.claude/skills/workkit` | [MCP](https://code.claude.com/docs/en/mcp) and [hooks](https://code.claude.com/docs/en/hooks) |
| `gemini` | `GEMINI.md` | `.gemini/skills/workkit` | [MCP](https://geminicli.com/docs/tools/mcp-server/) |
| `cursor` | `.cursor/rules/workkit.mdc` | `.cursor/skills/workkit` | [MCP](https://cursor.com/docs/context/mcp) |
| `copilot` | `.github/copilot-instructions.md` | `.github/skills/workkit` | [VS Code MCP](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |

## What the hooks do

| Event | What happens |
| --- | --- |
| `SessionStart` | Match the current task worktree, read the last two notes per category, recompute the gate and attach a bounded summary. At the main checkout, use `resume fruit` or `workkit task resume fruit`. |
| `UserPromptSubmit` | Search the latest question and include at most three relevant summaries. A hashed session ID tracks already shown topics for up to a day. Raw prompts are not stored by this hook. |
| `PreToolUse` | Inspect supported edit paths. Deny protected or unverified paths. Show path-specific reminders, or flag paths needing review before merge. |
| `PreCompact` | Generate `.git/workkit/checkpoints/ID.md` for a recognized worktree. Preserve manually edited snapshots. No transcript is read. |

Add notes with `workkit task note` as you work. An agent cannot recover reasoning nobody recorded. In the main checkout, an explicit `resume fruit` prompt binds the selection to that client session for up to 24 hours when a session ID is available. The worktree takes priority. Summaries put next steps before long background notes.

Hooks support structured Edit, Write, MultiEdit, NotebookEdit and apply_patch events. They do not inspect arbitrary shell commands. Test policies with synthetic inputs. If an agent does not load a hook, use `workkit task resume` and `workkit context --file basket.py`.

## MCP without a listener

Start `workkit mcp` over stdio from the trusted project or task directory. Clients that launch elsewhere can use `workkit --path PATH mcp`. Keep machine-specific paths in private client settings. The server supports [MCP initialization](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle), ping, tools/list and tools/call, with newline-delimited JSON. It offers only these six read operations.

| Tool | Arguments |
| --- | --- |
| `task_list` | None |
| `task_resume` | Optional `task`, inferred in a task checkout |
| `project_context` | `prompt` or `file` |
| `memory_search` | `query` and optional `file` |
| `memory_read` | `slug`, original body up to 8,000 characters |
| `memory_review` | None |

Read operations can rebuild the private search cache. The service exposes no command execution, write, sync or approval tool. Any connected client may request project content. Only connect tools you trust.

## Optional local semantic recall

In the kit checkout, run `python -m pip install ".[semantic]"`. Set `WORKKIT_MODEL_DIR` outside the repository to the absolute path of your trusted local model directory. It must contain `tokenizer.json` and `model_quantized.onnx`. The CPU adapter expects a BERT-style tokenizer, integer inputs, padding ID 0, and a pooled vector or last hidden state with CLS pooling. Supply weights yourself under their applicable license.

Run `workkit doctor` to check loading. Keyword search, exact IDs and file patterns still work without a model. The ranker combines BM25, file association and optional cosine rankings. Exact IDs win. Automatic hints require additional lexical or file evidence and skip stale or M5 notes. Embeddings stay in the local search index.

## Optional model dispatch

`route` only describes a tier. `dispatch` selects a local program from `WORKKIT_QUICK`, `WORKKIT_STANDARD` or `WORKKIT_DEEP`, each a JSON array beginning with an absolute executable path. The reviewed project paths select a tier. The operator owns the program, arguments and model. Here is an offline smoke test that uses Python to echo a synthetic request.

```python
import json, os, subprocess, sys
os.environ["WORKKIT_QUICK"] = json.dumps([sys.executable, "-I", "-c", "print(input())"])
subprocess.run(["workkit", "dispatch", "Fix typo", "guide.md", "--run"], check=True)
```

Replace the test array with a reviewed model CLI that reads one prompt on standard input. Without `--run` no process starts. Denied and review paths cannot dispatch. Workkit passes a normalized prompt, never automatically attaches notes, filters environment variables and discards standard error. The selected program still has user-level access to the working directory, home, network and any settings it loads. Only pass public-safe prompts. Never specify secrets in argv.

## Optional encrypted handoff

Share approved policy and guide files through normal Git review. Use a separate encrypted file to move selected notes. Install `python -m pip install ".[sync]"` from the kit checkout on both devices. In a terminal, run these commands in each project. Replace the IDs and `PLAN` with actual values. Use a long, unique passphrase and transfer it separately.

```sh
workkit sync export ../orchard.wk --note counts --task fruit
workkit sync export ../orchard.wk --note counts --task fruit --apply PLAN
```

The preview lists selected note IDs, prerequisite versions, dependencies and record counts. Inspect the underlying text before authorizing it. Omit `--task` for notes alone. Use a new destination outside the project and task checkouts. Transfer the file yourself. On the receiving device, select an existing task for the imported records.

```sh
workkit sync import ../orchard.wk --into receiving
workkit sync import ../orchard.wk --into receiving --apply PLAN
```

Use the **import preview's own plan** in the last command. Imports add notes and skip identical records. Conflicting versions stop the import. Source code, check receipts, approval state, credentials, model weights and caches are outside the bundle format. Any private information you put in a note can travel with it. The bundle uses [Argon2id](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/) and [Fernet](https://cryptography.io/en/latest/fernet/). Local records remain plaintext. Re-run checks on the receiving device.
