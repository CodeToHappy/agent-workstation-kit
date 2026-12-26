# 模块索引

[English](modules.md) · **简体中文**

[首页](../README.zh-CN.md) · [运行原理](architecture.zh-CN.md) · [命令手册](commands.zh-CN.md)

先选一个反复遇到的问题，再按需采用对应的模块。

| 常见问题 | 设计思路 | 对应实现 | 验证方法 |
| --- | --- | --- | --- |
| 不同助手的规则不一致 | 从一份审核过的配置生成五种指引 | [生成器](../workkit/project.py) · [模板](../workkit/data/workkit.toml) | [指引测试](../tests/test_project.py) |
| 小任务占用高成本模型 | 按文件路径和任务描述建议处理级别 | [分级逻辑](../workkit/project.py) | [分级测试](../tests/test_project.py) |
| 多个任务同时改文件 | 每项任务分配独立 Git 工作树 | [任务管理](../workkit/jobs.py) | [分支测试](../tests/test_jobs.py) |
| 换会话后重复排查 | 按类别保存最新事实、决策、排除项和行动 | [本地表结构](../workkit/data/schema.sql) | [交接测试](../tests/test_jobs.py) |
| 搜到旧方案 | 先沿旧标识查询替代关系，再返回正文 | [记忆检索](../workkit/memory.py) | [版本替代测试](../tests/test_release.py) |
| 新代码沿用了旧测试结果 | 同时记录任务和基线两个提交号 | [合并检查](../workkit/jobs.py) | [测试凭证验证](../tests/test_jobs.py) |
| 删除文件后仍可能泄露 | 检查 Git 对象和提交信息 | [扫描器](../workkit/privacy.py) · [独立脚本](../scripts/audit_public.py) | [历史扫描测试](../tests/test_privacy.py) |
| 中英文团队共用脚本 | 翻译人读的文字，保留 JSON 键名 | [命令行](../workkit/cli.py) · [中文消息](../workkit/language.py) | [语言测试](../tests/test_languages.py) |

## 哪些信息值得保存

接手人下一步要用的信息写进 `task note`。跨任务仍有用的结论写进 `memory store`。下面五层是便于阅读的分类约定，工具不会仅凭层级自动改变执行权限。

| 层级 | 合适的记录示例 |
| --- | --- |
| M1 协作偏好 | 交接时给出简短检查清单 |
| M2 项目规则 | 求和前分别验证每个数量 |
| M3 架构决策 | 库存服务按整数单位存储 |
| M4 故障案例 | 第二项为负数时绕过了首项校验 |
| M5 阶段进度 | 校验补丁已准备好，等待评审 |

运行[完整示例](../examples/starter-project/README.zh-CN.md)可以看到这些模块怎样协作。
