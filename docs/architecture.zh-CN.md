# 一项任务怎样跨助手交接

[English](architecture.md) · **简体中文**

[首页](../README.zh-CN.md) · [命令手册](commands.zh-CN.md) · [动手练习](../examples/starter-project/README.zh-CN.md)

## 本地命令行架构

[![项目规则、工作树、Markdown 笔记和 Git 历史分别由四个本地模块处理。任务记录、记忆与搜索索引保存在 .git/workkit/ 下。](../assets/architecture.zh-CN.svg)](../assets/architecture.zh-CN.svg)

从左到右看每一行，可以找到输入、命令组和对应结果。底部列出了保存在本机的文件。[果园项目回放](../assets/orchard.zh-CN.gif)展示了交接、测试和合并检查的过程。

## 新会话怎样找到相关记录

```mermaid
flowchart LR
    A["编程助手"] --> B["钩子事件"]
    A --> C["只读 MCP"]
    B --> D["工作树 → 任务标识"]
    C --> D
    B --> E["当前问题或文件路径"]
    C --> E
    D --> F["最新笔记与实时 Git 验收状态"]
    E --> G["FTS5、文件关联、可选 ONNX"]
    G --> H["解析替代链，标出失效依赖"]
    H --> I["长度受限的上下文"]
    F --> I
    I --> A
```

事件钩子和标准输入输出服务都从可信的工作目录读取数据。任务工作树能够定位到共用的 Git 目录。在主工作目录中请明确指定任务。看板和快照都是派生结果，接手时会重新查询任务状态，所以旧快照无法给新提交放行。详见[接入指南](extension.zh-CN.md)。

## 一份规则供多个客户端使用

审核 `workkit.toml` 后再提交。`guides` 从主工作目录读取规则，默认列出会变化的文件。加上 `--apply` 后，它会在各文件中追加或刷新一段带标记的内容。标记保存了正文摘要，计算前会统一 LF 和 CRLF。若有人直接改过生成区，工具会在写入前停止。每个文件独立更新，如果中途遇到磁盘错误，前面的文件可能已经更新。提交前请检查差异。

## 一个任务要核对两个提交

```mermaid
sequenceDiagram
    participant A as Ada
    participant W as Workkit
    participant L as Lin
    A->>W: 从基线 B 开始，记录决策
    L->>W: 读取交接记录，提交 H
    W->>W: 检查干净工作树上的 H 与 B
    W-->>L: 保存 H 和 B 对应的结果
    L->>W: 再次提交 H2
    W-->>L: 旧结果失效，要求重新测试
```

主工作目录的当前分支决定基线。新分支放在相邻的独立目录。主目录与关联工作树共用 Git 公共目录，因此两个助手都可以读取同一份任务记录。每次测试会保存任务提交号、基线提交号、结果和耗时。要通过合并检查，工作树必须干净，任务分支必须包含当前基线，最新测试必须通过，要求复核的路径还需有对应的复核记录。

## 新会话还能看到什么

| 位置 | 保存内容 | 保留范围 |
| --- | --- | --- |
| `workkit.toml` 和生成的指引 | 审核过的项目规则 | 提交后可共享 |
| `.git/workkit/state.sqlite` | 任务、笔记、测试和复核记录 | 仅本次克隆 |
| `.git/workkit/memory/*.md` | 可直接阅读的决策原文 | 保存在本地，需要单独备份 |
| `.git/workkit/memory/index.sqlite` | 检索缓存 | 可用 `memory reindex` 重建 |
| `.git/workkit/checkpoints/ID.md` | 压缩前摘要 | 手工修改后会受到保护 |
| `.git/workkit/board.html` | 私人状态快照 | 使用 `workkit board` 刷新 |

## 怎样找到现行决策

当 `fruit-v2` 声明 `supersedes: [fruit-v1]`，索引就能从旧标识找到新版。搜索旧标识会给出当前版本的摘要和正文，相同目标只显示一次。直接读取旧标识可以查看当时的证据。替代目标缺失、存在多个候选或出现循环时，工具会报错。每次检索都会核对 Markdown 是否变化，适合以可读性为主的小型笔记库。

各环节的源码见[模块索引](modules.zh-CN.md)，使用前提见[威胁模型](threat-model.zh-CN.md)。
