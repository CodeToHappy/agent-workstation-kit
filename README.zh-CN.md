# Agent Workstation Kit

[English](README.md) · **简体中文**

**换一个编程助手接手任务，仍能查到上次的决策、没走通的方案和测试通过时的提交。**

[运行演示](#运行演示) · [动手练习](examples/starter-project/README.zh-CN.md) · [运行原理](docs/architecture.zh-CN.md) · [命令手册](docs/commands.zh-CN.md) · [隐私检查](docs/privacy.zh-CN.md)

[![自动测试](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml/badge.svg)](https://github.com/CodeToHappy/agent-workstation-kit/actions/workflows/test.yml) · Python 3.11+ · Git · [MIT 许可](LICENSE)

接手一个做到一半的任务，先要弄清楚三件事。在哪个分支工作？上一个方案为什么被否决？测试通过后又改过哪些代码？Workkit 把这些信息保存在项目本地。你可以在五种客户端之间复用规则，为每个任务单独建工作树，再用同一套命令交接和验收。

## 运行演示

准备好 Git 和带 SQLite FTS5 的 Python 3.11 或更高版本。如果系统使用 `python3`，请替换下面的 `python`。

```sh
git clone https://github.com/CodeToHappy/agent-workstation-kit.git
cd agent-workstation-kit
python scripts/demo.py --lang zh-CN
```

[演示脚本](scripts/demo.py)会创建一个临时的果园项目，模拟 Ada 把任务交给 Lin。脚本会真的创建 Git 提交、运行测试，结束后回收临时项目。无需连接模型、安装依赖或启动后台服务。

```text
03  测试按预期失败，单查苹果会漏掉负数梨
04  测试通过，两个输入都已检查
05  新提交使上次结果失效，需要重测
06  fruit-v1 → fruit-v2 · 检查苹果和梨的数量。
07  完成 · 3 次检查，2 次通过，归档 1 个任务。历史扫描无命中。
```

第 3 步故意留下一个缺陷。第 5 步即使只改了说明文件，提交号也会变化，合并检查要求重新测试。[跟着示例手动操作一遍 →](examples/starter-project/README.zh-CN.md)

## 运行原理

```mermaid
flowchart LR
    P["一份项目规则"] --> G["五份客户端指引"]
    P --> T["任务工作树"]
    M["Markdown 决策记录"] --> H["交接"]
    T --> H
    H --> C["核对任务提交与基线"]
    C -->|发生变化| T
    C -->|检查有效| R["复核后合并"]
```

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
