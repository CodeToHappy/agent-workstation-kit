# Agent Workstation Kit

[English](README.md) · **简体中文**

**换一个编程助手，接着原来的分支工作，查得到上次的决策和测试结果。**

[![自动测试](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT 许可](LICENSE)

[运行演示](#运行演示) · [架构图](#架构图) · [动手练习](examples/starter-project/README.zh-CN.md) · [命令手册](docs/commands.zh-CN.md) · [隐私检查](docs/privacy.zh-CN.md)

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

## 运行演示

需要 Git 和带 SQLite FTS5 的 Python 3.11 或更高版本。如果系统使用 `python3`，请替换下面的 `python`。

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/demo.py --lang zh-CN
```

脚本会在临时仓库提交改动、运行测试，结束后回收示例项目。Ada 和 Lin 是虚构角色，第一次测试失败是预设场景。无需连接模型、安装依赖或启动后台服务。[跟着示例手动操作一遍 →](examples/starter-project/README.zh-CN.md)

## 架构图

Workkit 在本机运行。项目规则可以和代码一起提交，任务记录、测试结果和 Markdown 记忆则保存在本次克隆中。

[![Workkit 的四组命令从项目规则、工作树、记忆原文和 Git 对象生成客户端指引、交接摘要、现行规则与隐私报告。本地记录保存在 .git/workkit/ 下。](assets/architecture.zh-CN.svg)](assets/architecture.zh-CN.svg)

[放大查看架构图](assets/architecture.zh-CN.svg) · [跟踪一次交接](docs/architecture.zh-CN.md) · [按模块查看源码](docs/modules.zh-CN.md)

| 日常问题 | 直接运行 | 得到的结果 |
| --- | --- | --- |
| 哪些指引要更新？ | `workkit guides` | 预览 Codex、Claude Code、Gemini、Cursor、Copilot 的目标文件 |
| 哪些改动需要复核？ | `workkit route "修改" permissions/model.py` | 建议级别、判断理由和命中的路径 |
| 多个任务怎么并行？ | `workkit task start fruit "统计水果"` | 一个独立分支和相邻的工作目录 |
| 上次做到哪里？ | `workkit task handoff fruit` | 事实、决策、排除项、下一步和验证证据 |
| 老方案现在还能用吗？ | `workkit memory search fruit-v1` | 当前正文和从旧标识到新版的路径 |
| 上次测试还算数吗？ | `workkit task gate fruit` | 对照任务和基线两个提交的检查结果 |
| 公开推送会带出什么？ | `workkit audit --history` | 当前提交及其全部祖先的检查报告，包含已删除文件 |

## 接入自己的项目

在工具仓库目录激活虚拟环境后安装。将 `../my-project` 换成你信任且已有首次提交的 Git 仓库。

```sh
python -m pip install .
workkit --lang zh-CN --path ../my-project init
workkit --lang zh-CN --path ../my-project guides
```

先检查 `workkit.toml`，再执行 `workkit --path ../my-project guides --apply`。生成区外的手写内容会保留。任务记录和记忆保存在主工作目录的 `.git/workkit/` 下，推送代码时不会一并传走。需要长期保留的记录请单独备份。

### 切换语言

单次使用 `workkit --lang zh-CN --help`。要让当前终端持续显示中文，PowerShell 使用 `$env:WORKKIT_LANG="zh-CN"`，Bash 使用 `export WORKKIT_LANG=zh-CN`。单次切回英文用 `--lang en`。JSON 字段名和用户原文保持不变。[English guide](README.md)

## 继续阅读

- [模块索引](docs/modules.zh-CN.md)列出每个机制对应的源码和测试。
- [命令手册](docs/commands.zh-CN.md)介绍退出码、人工复核和工作树回收。
- [扩展方式](docs/extension.zh-CN.md)介绍如何接入模型和远程执行器。
- [隐私检查](docs/privacy.zh-CN.md)和[威胁模型](docs/threat-model.zh-CN.md)说明哪些风险需要人工复核。
- [测试方法](docs/testing.zh-CN.md) · [贡献指南](CONTRIBUTING.zh-CN.md) · [安全说明](SECURITY.zh-CN.md) · [更新记录](CHANGELOG.zh-CN.md)

文档组织参考了 [Knowledge Compiler](https://github.com/GoogleCloudPlatform/knowledge-compiler)。本项目独立实现，运行时仅依赖 Python 标准库和 Git。
