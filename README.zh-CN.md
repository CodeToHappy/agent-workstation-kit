# Agent Workstation Kit

[English](README.md) · **简体中文**

**换个 AI 编程助手，接着上次的进度做。**

上午用一个助手排查缺陷，下午换另一个助手写修复。你最想让它知道的，是改哪个分支、试过哪些方案、下一步做什么，以及上次通过的测试还算不算数。Workkit 把这些记录和项目放在一起，让不同助手能在同一个 Git 工作区接手。

[![自动测试](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT 许可](LICENSE)

[体验交接](#体验交接) · [接入自己的项目](#接入自己的项目) · [客户端支持](#客户端支持) · [架构图](#架构图) · [隐私检查](docs/privacy.zh-CN.md)

## 它能省下哪些重复工作？

| 你可能遇到的痛点 | Workkit 的做法 |
| --- | --- |
| 改了一个工具的规则，另一个助手还按旧规范写代码。 | **规则只维护一份。** 用同一份项目配置生成五种客户端指引、交接技能和本地 MCP 配置，写入前先预览。 |
| 换工具或压缩上下文后，要重新解释一遍，助手还会重试已经排除的方案。 | **在任务工作树里接手。** 一次读回决策、排除项、下一步和当前验收状态。支持钩子的客户端可在会话开始时自动读取。 |
| 同一处代码反复踩坑，查到的又是几个月前的旧方案。 | **改到相关文件时看到现行规则。** 旧标识会指向新版，已过期或依赖发生变化的结论不会自动注入。 |
| 昨天测试通过，今天代码或基线改了，助手仍说可以合并。 | **核对真正测过的版本。** 任务提交或基线提交发生变化，原凭证就会失效。重新测试失败也会阻止放行。 |

## 体验交接

准备 Git 和带 SQLite FTS5 的 Python 3.11 或更高版本。无需模型账号、编辑器插件或模型权重。如果系统使用 `python3`，请替换下面的 `python`。

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/relay.py --lang zh-CN
```

Ada 记下排除过的方案和下一步，Lin 在同一个任务工作树开始新会话。[演示脚本](scripts/relay.py)用模拟的客户端事件触发真实钩子，实际运行测试，再由另一个 MCP 进程读取验收结果。

```text
02  Ada → Lin · 新会话已恢复下一步
    测试第二项为负的情况
03  两条案例提炼为一条规则，编辑 basket.py 时命中
    先检查两个输入再求和
04  模拟写入 .env，钩子已拒绝。
```

加上 `--board orchard.html` 可以保留一份示例看板。临时仓库会自动回收。要看新提交怎样让旧测试失效，可运行 `python scripts/demo.py --lang zh-CN`，也可以直接看下面的回放。

[![果园命令行回放。Ada 把任务交给 Lin，负数输入导致测试失败。修复后新增提交使原检查失效，重测后满足合并条件。](assets/orchard.zh-CN.gif)](examples/starter-project/README.zh-CN.md)

*26.7 秒 · 取自[果园脚本](scripts/demo.py)的真实运行结果，回放选取了关键字段。[打开动图](assets/orchard.zh-CN.gif) · [自己生成](docs/testing.zh-CN.md#重新生成动图)*

<details>
<summary>展开文字版，查看八个步骤</summary>

1. `guides --apply` 写入预览清单中的五份客户端指引。
2. Lin 用 `task handoff fruit` 接手，看到 Ada 要求在求和前分别检查两种水果的数量。
3. 第一次修复只检查苹果，没有发现梨的数量为负。测试返回 `code: 1` 和 `accepted: false`。
4. 两个输入都经过校验后，测试通过。
5. 新增一次文档提交，任务版本发生变化。`task gate fruit` 返回 `ready: false`，并提示 `missing or stale check`。
6. 在该提交上重新测试后，检查结果变为 `ready: true`。
7. 用 `memory search fruit-v1` 查询旧规则，沿 `fruit-v1 → fruit-v2` 找到现行正文。
8. `task stats` 显示共检查 3 次，其中 2 次通过，已归档 1 个任务。

</details>

## 接入自己的项目

在工具仓库里激活虚拟环境后安装，确保助手的 PATH 可以找到 `workkit`。再进入一个**你信任且已有首次提交**的 Git 项目，把 `../my-project` 换成实际项目路径。

```sh
python -m pip install .
cd ../my-project
workkit --lang zh-CN init
workkit --lang zh-CN connect
```

先审核 `workkit.toml` 和待写入的文件清单。只想生成指引时，使用 `workkit guides`。完整接入也只会写项目文件，不会替你授予客户端信任。

```sh
workkit connect --apply
git status --short
workkit doctor
```

核对生成物，在**创建新任务之前**只提交你打算共享的文件，让新的任务工作树能够继承它们。客户端提示时，请自行审核项目钩子和 MCP 服务。不要提交已有的私人配置、地址或凭据。

### 第一次换助手

```sh
workkit task start fruit "拒绝负数" --owner Ada
workkit task note fruit rejected "只检查总数会掩盖某一项为负的问题"
workkit task note fruit next "测试第二项为负的情况"
workkit memory store counts "分别检查两个输入" "在求和之前校验每个数量" --layer M2 --touches basket.py
```

用第二个助手打开 `start` 返回的 `path`。启用钩子后，新会话会自动读到当前分支和交接内容。没有钩子也可以在该目录运行 `workkit task resume`。以下命令与客户端无关。

```sh
workkit context --file basket.py
workkit task checkpoint
workkit --lang zh-CN board
```

打开 `board` 返回的本地 HTML 路径，可以展开查看任务、验收状态和待复核记忆。要完整走一遍测试、合并和工作树回收，参考[动手练习](examples/starter-project/README.zh-CN.md)。

## 客户端支持

| 客户端 | 共用规则 | MCP 配置 | 自动接手与编辑前钩子 |
| --- | --- | --- | --- |
| Codex | `AGENTS.md` | `.codex/config.toml` | `.codex/hooks.json` |
| Claude Code | `CLAUDE.md` | `.mcp.json` | `.claude/settings.json` |
| Gemini CLI | `GEMINI.md` | `.gemini/settings.json` | 使用 MCP 或命令行 |
| Cursor | `.cursor/rules/workkit.mdc` | `.cursor/mcp.json` | 使用 MCP 或命令行 |
| VS Code 与 Copilot | `.github/copilot-instructions.md` | `.vscode/mcp.json` | 使用 MCP 或命令行 |

`connect` 还会为选中的客户端生成交接技能。表格列出的是工具生成的配置。实际加载取决于客户端版本、项目授权和技能发现机制。[查看配置和验证方法](docs/extension.zh-CN.md)

## 哪些内容会离开本机？

默认运行只需 Python、SQLite 和 Git。笔记、检查记录、检索缓存保存在 `.git/workkit/` 下，**本地存储没有加密**。钩子根据已记录的事实和实时 Git 状态生成摘要，不读取聊天原文。接入客户端后，客户端可能把返回的上下文发给它使用的模型。请先核对数据范围。

| 可选能力 | 启用方法 | 使用边界 |
| --- | --- | --- |
| 本地语义检索 | 安装 `.[semantic]`，选择本机 ONNX 模型 | 不自动下载权重。缺少模型或格式不兼容时回退到关键词和文件路径检索。 |
| 模型自动分派 | 在本机配置不同级别的程序，使用 `dispatch --run` | 默认只预览。禁止和待复核路径不会执行。外部程序可能联网。 |
| 跨设备交接 | 安装 `.[sync]`，预览加密导出范围 | 手动传递选中的笔记，不打包源码目录、客户端密钥或测试凭证。 |
| 从重复故障中学习 | 用 `memory review` 找候选，再用 `memory promote` 预览 | 相同文件上的案例会被提名，人工核对后才能生成规则。 |

[可选功能配置](docs/extension.zh-CN.md) · [命令手册](docs/commands.zh-CN.md) · [威胁模型](docs/threat-model.zh-CN.md)

## 架构图

核心命令共享本地状态。钩子和只读 MCP 服务复用同一套实现。Workkit 在本机报告合并条件，实际合并和分支保护仍由团队控制。

[![Workkit 核心命令、输入输出和本地存储](assets/architecture.zh-CN.svg)](assets/architecture.zh-CN.svg)

[模块索引](docs/modules.zh-CN.md) · [测试方法](docs/testing.zh-CN.md) · [贡献指南](CONTRIBUTING.zh-CN.md) · [安全说明](SECURITY.zh-CN.md) · [更新记录](CHANGELOG.zh-CN.md) · [English](README.md)

文档组织参考 [Knowledge Compiler](https://github.com/GoogleCloudPlatform/knowledge-compiler)。Workkit 是独立实现的开源项目。
