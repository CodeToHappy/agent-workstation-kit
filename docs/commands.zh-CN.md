# 命令手册

[English](commands.md) · **简体中文**

[首页](../README.zh-CN.md) · [新项目动手练习](../examples/starter-project/README.zh-CN.md)

安装后使用 `workkit`。在工具源码目录也可以运行 `python -m workkit`。`--lang` 和 `--path` 等全局参数放在**子命令之前**。下文假设已安装工具，操作对象是可信的本地 Git 项目。

## 切换语言和目录

```sh
workkit --lang zh-CN --help
workkit --lang en task --help
workkit --path ../orchard --lang zh-CN init
```

要让当前终端默认使用简体中文，按终端类型选择一条命令。

| 终端 | 设置默认语言 | 恢复英文 |
| --- | --- | --- |
| PowerShell | `$env:WORKKIT_LANG="zh-CN"` | `$env:WORKKIT_LANG="en"` |
| Bash 或 Zsh | `export WORKKIT_LANG=zh-CN` | `export WORKKIT_LANG=en` |

显式传入的 `--lang` 优先。首次初始化会按所选语言生成指引模板。之后切换界面语言会保留项目已有规则、用户输入和 JSON 键名。

## 初始化、生成指引和任务分级

```sh
workkit init
workkit guides
workkit guides --apply
workkit route "修改错别字" docs/intro.md
workkit route "排查死锁" src/worker.py
```

在 `workkit.toml` 中调整客户端列表和路径匹配规则。禁止和复核路径优先级最高。涉及架构关键词或至少三个不同顶层路径时建议 `deep`。只改文档建议 `quick`，其余常规工作建议 `standard`。这一步只给出建议，不会调用模型。

## 创建、交接和验收任务

开始前先创建首次提交。执行 `task start` 后，在返回的 `path` 内修改并提交文件，再执行检查。下面假设任务中有可信的 Python 测试。

```sh
workkit task start fruit "拒绝负数" --owner Ada
workkit task list
workkit task note fruit decision "分别校验每个输入"
workkit task note fruit next "测试第二项为负数的情况"
workkit task handoff fruit
workkit task inspect fruit
workkit task check fruit python -B -m unittest
workkit task gate fruit
workkit task stats
```

记录类型有 `fact` 事实、`decision` 决策、`rejected` 已排除方案、`next` 下一步和 `evidence` 证据。交接结果是包含 Markdown 的 JSON 字符串。若要求复核，请先看差异，将已审核的完整 `oid` 代入 `workkit task approve fruit FULL_COMMIT_ID`。该操作只记录本地决定，不能认证审核人身份。合并前请再次运行 `gate`。

`workkit task close fruit` 会归档并保留工作树。若合并后要一并回收目录，在任务还未关闭时改用 `workkit task close fruit --remove`。存在未提交、未合并或被忽略的文件时，工具会拒绝移除。分支会保留。使用 `task list --all` 查看归档任务。

## 记忆管理

```sh
workkit memory store fruit-v1 "最初的规则" "检查苹果数量。" --layer M2
workkit memory store fruit-v2 "修订后的规则" "检查苹果和梨的数量。" --layer M2 --supersedes fruit-v1
workkit memory search fruit-v1
workkit memory get fruit-v1
workkit memory search fruit-v1 --history --limit 3
workkit memory reindex
```

标识使用英文字母、数字、短横线和下划线。更新时使用新的标识。默认返回最多 5 条结果，`--limit` 可设为 1 至 50。分类方法见[记忆分层](modules.zh-CN.md)。

## 接入客户端并恢复任务

```sh
workkit connect
workkit connect --apply
workkit doctor
workkit task resume fruit
workkit task checkpoint fruit
workkit context "数量为负" --file basket.py
workkit --lang zh-CN board
```

在主工作目录先预览 `connect` 的文件清单，再决定是否写入。在任务工作树内使用 `resume` 和 `checkpoint` 时可以省略任务标识。快照根据任务记录生成，不读取对话。恢复时会再次核对 Git 状态。看板是保存在 `.git/workkit/` 的静态 HTML 文件，可能含有私人摘要，重新运行命令即可刷新。

使用 `workkit dispatch "修正文档" docs/guide.md` 查看程序选择。只有显式添加 `--run` 才会启动程序。钩子、只读 MCP、模型程序、本地向量检索和加密交接的配置见[接入指南](extension.zh-CN.md)。

## 维护可复用的经验

```sh
workkit memory store pear "梨的数量为负" "遗漏第二项校验" --layer M4 --touches basket.py
workkit memory store apple "苹果数量为负" "遗漏第一项校验" --layer M4 --touches basket.py
workkit memory review
workkit memory promote count-check "检查每一项输入" --incidents pear,apple --exclude tests/test_basket.py
```

先看提议的适用范围和证据。同意后在最后一条命令末尾添加 `--apply PLAN`，把 `PLAN` 换成刚才返回的 `plan`。至少需要两条不同的生效 M4 记录且有共同的文件匹配规则。如果会误中反例路径，提议会被拒绝。通过后在 M2 笔记中记录依据，不修改业务代码。演示脚本只会在临时项目中自动使用预览结果。

```sh
workkit memory search --file basket.py
workkit memory feedback count-check helpful
workkit memory correct count-check count-check-v2 "求和前分别校验两个输入"
```

纠错默认只做预览。请检查完整的替代正文，尤其是在原笔记较长时。再次执行并添加本次的 `--apply PLAN`，即可新建一个 M1、M2 或 M3 版本。已有标识不能覆盖。通过 `--depends-on` 引用旧版本的结论会进入待复核清单。用 `--stale-after YYYY-MM-DD` 指定复核日期，`--verified-at YYYY-MM-DD` 记录最近一次实际验证日期。日期按 UTC 处理。评价可选 `helpful` 或 `unhelpful`，只影响排序，保存在可重建的检索索引中。

## 隐私检查和退出码

```sh
workkit audit --staged
workkit audit --history
```

未初始化的项目也能运行审查。历史检查要求完整克隆，且至少有一笔提交。

| 退出码 | 含义 |
| --- | --- |
| 0 | 命令完成。分级建议返回后，执行前还要检查 `blocked` 字段。 |
| 1 | 测试失败、合并条件未满足、健康检查异常或审查命中风险。 |
| 2 | 参数错误、仓库不可用或操作未能完成。 |

本地和持续集成的验证方式见[测试方法](testing.zh-CN.md)。
