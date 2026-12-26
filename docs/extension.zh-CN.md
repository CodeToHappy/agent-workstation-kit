# 接入助手与跨设备交接

[English](extension.md) · **简体中文**

[首页](../README.zh-CN.md) · [命令手册](commands.zh-CN.md) · [威胁模型](threat-model.zh-CN.md)

## 先接入一个可信项目

在工具源码目录激活 Python 3.11 或更高版本的虚拟环境并安装。要让编辑器进程能在 PATH 中找到 `workkit`。进入实际项目，初始化后检查 `workkit.toml` 的 `targets`，只保留需要的客户端。先预览，再写入。

```sh
workkit --lang zh-CN init
workkit connect
workkit connect --apply
git status --short
workkit doctor
```

预览列出待变更路径。应用时会合并 JSON 条目、追加 Codex 的 TOML 配置段。无关配置会保留，但 JSON 排版可能改变。遇到同名服务冲突、技能被手改或配置格式不合法时，会在规划阶段停止。请先备份配置，应用后复核差异。各文件独立替换。重复应用同一配置应返回 `[]`。从列表移除客户端不会自动删除已生成的文件。

请在创建任务前审核并提交打算共享的文件，确保新工作树能继承它们。在其他克隆中也要运行 `workkit init` 初始化本地状态。工具不会改写全局信任和用户配置，请通过各客户端的信任与工具管理界面完成审核。

| 目标 | 指引文件 | 技能目录 | 项目级集成 |
| --- | --- | --- | --- |
| `codex` | `AGENTS.md` | `.agents/skills/workkit` | [MCP](https://developers.openai.com/codex/mcp) 和[钩子](https://developers.openai.com/codex/hooks) |
| `claude` | `CLAUDE.md` | `.claude/skills/workkit` | [MCP](https://code.claude.com/docs/en/mcp) 和[钩子](https://code.claude.com/docs/en/hooks) |
| `gemini` | `GEMINI.md` | `.gemini/skills/workkit` | [MCP](https://geminicli.com/docs/tools/mcp-server/) |
| `cursor` | `.cursor/rules/workkit.mdc` | `.cursor/skills/workkit` | [MCP](https://cursor.com/docs/context/mcp) |
| `copilot` | `.github/copilot-instructions.md` | `.github/skills/workkit` | [VS Code MCP](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) |

## 四个钩子分别做什么

| 事件 | 处理方式 |
| --- | --- |
| `SessionStart` | 按当前工作树识别任务，每类读取最近两条记录，重新核对合并条件，注入长度受限的摘要。主工作目录可输入 `接手 fruit` 或运行 `workkit task resume fruit`。 |
| `UserPromptSubmit` | 取最新问题，最多提示三条相关记忆。用会话标识的摘要去重，已提示记录最多保留一天。钩子不保存原始提问。 |
| `PreToolUse` | 对支持的编辑工具核对路径，拒绝禁止或无法核验的路径，提示文件相关经验或合并前需要人工复核的要求。 |
| `PreCompact` | 对已识别的任务生成 `.git/workkit/checkpoints/ID.md`。保留手工改过的快照，不读取聊天原文。 |

工作过程中使用 `workkit task note` 记录已确认的信息。没有人记录过的推理无法自动恢复。主工作目录中明确输入 `接手 fruit` 时，如果客户端提供了会话标识，所选任务只会绑定到该会话，最多保留 24 小时。进入任务工作树后，以当前工作树为准。交接内容较长时，下一步会排在背景资料前面。

编辑钩子识别结构化的 Edit、Write、MultiEdit、NotebookEdit 和 apply_patch 事件，不检查所有终端命令。建议先用虚构输入试用。未加载钩子的助手可以直接执行 `workkit task resume` 和 `workkit context --file basket.py`。

## 六个只读 MCP 工具

从可信项目或任务目录启动 `workkit mcp`，通过标准输入输出通信。客户端若从其他目录启动，可使用 `workkit --path PATH mcp`。机器专属路径请放在私有客户端配置中。服务支持 [MCP 初始化](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)、ping、tools/list 和 tools/call，每行一个 JSON 消息。

| 工具 | 参数 |
| --- | --- |
| `task_list` | 无 |
| `task_resume` | 可选 `task`，在任务工作树里可自动识别 |
| `project_context` | `prompt` 或 `file` |
| `memory_search` | `query` 和可选的 `file` |
| `memory_read` | `slug`，原文最多返回 8,000 字符 |
| `memory_review` | 无 |

读取时可能重建私有搜索缓存。服务没有执行任意命令、写笔记、同步或审批的工具。已接入的客户端可以请求项目资料，请只接入可信客户端。

## 可选的本地语义检索

在工具仓库执行 `python -m pip install ".[semantic]"`。把 `WORKKIT_MODEL_DIR` 设为仓库外可信本地模型目录的绝对路径。目录中需要 `tokenizer.json` 和 `model_quantized.onnx`。CPU 适配器使用 BERT 类分词器、整数输入、填充 ID 0，以及已聚合向量或最后一层的 CLS 向量。请自行取得符合许可的模型权重。

用 `workkit doctor` 检查加载情况。没有模型时仍可用关键词、完整标识和文件路径。排序结合 BM25、文件关联和可选的余弦相似度排名，完整标识优先。自动提示还要求有文字或路径证据，并跳过过期结论和 M5 阶段记录。向量保存在本地索引。

## 可选的模型分派

`route` 只给建议。`dispatch` 按级别选择 `WORKKIT_QUICK`、`WORKKIT_STANDARD` 或 `WORKKIT_DEEP`。每个变量都是首项为可执行文件绝对路径的 JSON 数组。项目规则决定级别，实际程序、参数和模型由操作者配置。下面用本地 Python 回显虚构请求，验证传参路径。

```python
import json, os, subprocess, sys
os.environ["WORKKIT_QUICK"] = json.dumps([sys.executable, "-I", "-c", "print(input())"])
subprocess.run(["workkit", "dispatch", "Fix typo", "guide.md", "--run"], check=True)
```

真正使用时，把测试数组替换为经审核且从标准输入接收单条请求的模型程序。没有 `--run` 时只预览，禁止路径和待复核路径不会被派发。Workkit 传入整理过空白的提示词，不自动附加笔记，筛选环境变量并丢弃标准错误。程序仍可按用户权限读取当前目录、用户目录、自身配置和网络。仅传入允许共享的内容，不要在命令行参数里放秘密。

## 可选的加密交接

通过 Git 复核并共享项目规则和指引。选定的任务记录与知识笔记可通过独立的加密文件交接。两端分别从工具源码安装 `python -m pip install ".[sync]"`。在各自的项目目录中使用交互终端运行命令。将示例标识和 `PLAN` 替换为实际值，使用独立的长口令，通过其他渠道传递口令。

```sh
workkit sync export ../orchard.wk --note counts --task fruit
workkit sync export ../orchard.wk --note counts --task fruit --apply PLAN
```

预览会列出选中的记忆标识、所需历史版本、依赖项和任务记录数量。请在授权前审阅原文。只传记忆时省略 `--task`。目标必须是本项目及其任务工作树以外的新文件。自行传输加密文件，在接收端选择一个已存在的任务来接收记录。

```sh
workkit sync import ../orchard.wk --into receiving
workkit sync import ../orchard.wk --into receiving --apply PLAN
```

最后一条命令要使用**导入预览返回的计划标识**。导入采用追加方式，跳过相同记录，遇到同名版本冲突时停止。文件格式不包含源码目录、测试凭证、审批状态、配置凭据、模型权重或缓存。写入笔记的私人信息仍可能随笔记传递。交接文件采用 [Argon2id](https://cryptography.io/en/latest/hazmat/primitives/key-derivation-functions/) 和 [Fernet](https://cryptography.io/en/latest/fernet/)，本地记录仍为明文。接收方需要在自己的代码版本上重新验证。
