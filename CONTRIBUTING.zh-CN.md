# 贡献指南

[English](CONTRIBUTING.md) · **简体中文**

[首页](README.zh-CN.md) · [测试方法](docs/testing.zh-CN.md) · [安全说明](SECURITY.zh-CN.md)

1. 在临时 Git 仓库里构造一个能稳定复现问题的小例子。
2. 先写回归测试，再修改直接相关的模块。网络和模型服务依赖应保持可选。
3. 同步修改受影响页面的中英文版本。切换语言后应留在同一主题。
4. 运行[验证命令](docs/testing.zh-CN.md)，并检查 `git diff --check` 的结果。
5. 在拉取请求中说明行为变化、验证证据及信任边界。

示例请使用虚构名称和示例地址。不要附上真实任务记录或账号配置。涉及私人资料的问题请按[私下报告流程](SECURITY.zh-CN.md)处理。
