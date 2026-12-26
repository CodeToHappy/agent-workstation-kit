# 接入自己的工具

[English](extension.md) · **简体中文**

[首页](../README.zh-CN.md) · [模块索引](modules.zh-CN.md) · [信任边界](threat-model.zh-CN.md)

公开工具在本地完成判断和记录。下面给出接入其他系统时可采用的输入、输出约定。默认没有接入外部基础设施。

## 选择模型或请求复核

```python
import json
import subprocess

def choose(prompt, files):
    run = subprocess.run(["workkit", "route", prompt, *files],
                         text=True, encoding="utf-8", check=True, capture_output=True)
    decision = json.loads(run.stdout)
    if decision["blocked"]:
        raise PermissionError("禁止处理该文件")
    if decision["review"] or decision["tier"] == "review":
        return "manual"
    return decision["label"]
```

在自己的进程中把返回的标签映射到已批准的模型。令牌放在凭据管理器里。程序判断请读取固定字段，中文解释只供人阅读。分级命令本身可以正常完成，但只要命中禁止路径，就应停止派发。

## 按职责接入

| 接入点 | 最小输入 | 值得保留的结果 |
| --- | --- | --- |
| 构建执行器 | 允许的任务类型、源码提交、基线提交 | 退出码、产物摘要、日志引用 |
| 复核队列 | 变更标识、两个提交号、复核范围 | 由可信服务提供的审核人身份 |
| 会话钩子 | 当前任务标识、明确的笔记类别 | 复核后的简短交接内容 |
| 只读工具 | 允许的查询和返回数量 | 有长度限制的摘要及证据标识 |
| 部署验证 | 允许的产物标识和环境标签 | 实际版本、冒烟结果、回退依据 |
| 工作概览 | `task stats` 的汇总计数 | 只保留本地汇总，去掉标题和提示词 |

远程结果返回时要再次比对源码与基线版本。不要直接转发原始命令串、凭据或完整对话。单凭远程批准消息无法证明本地记录有效。

## 增加客户端

在 [project.py](../workkit/project.py) 的 `TARGETS` 中增加目标，并写一个临时目录测试。覆盖首次写入、重复写入、手工修改、中文指引、链接路径和两种换行符。同步维护项目模板及[语言文字](../workkit/language.py)。
