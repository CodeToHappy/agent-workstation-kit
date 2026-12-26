# 验证一个克隆

[English](testing.md) · **简体中文**

[首页](../README.zh-CN.md) · [命令手册](commands.zh-CN.md)

准备完整的 Git 克隆和带 SQLite FTS5 的 Python 3.11 或更高版本。在仓库根目录运行以下命令。

```sh
python -B -X utf8 -m unittest discover -s tests -t .
python -B -X utf8 scripts/demo.py --lang en
python -B -X utf8 scripts/demo.py --lang zh-CN
python -B -X utf8 scripts/audit_public.py --history
git diff --check
```

测试会创建临时仓库，并在其中设置虚构的提交身份。在不允许创建符号链接的系统中，链接测试会模拟相关判断。发布检查会读取真实仓库的历史和作者信息。演示提交请使用公开的匿名邮箱或示例地址。

## 判断结果

| 检查项 | 正常表现 |
| --- | --- |
| 重复生成指引 | 成功写入后，再次运行得到空列表 |
| 查询旧记忆标识 | 返回现行正文和替代路径 |
| 工作树被编辑或基线变化 | 合并检查拒绝旧测试结果 |
| 路径要求复核 | 人工复核记录绑定到两个提交 |
| 后续提交删除了敏感数据 | 历史检查仍然能找到旧文件内容 |
| 切换语言 | 到达同一主题的另一种语言版本 |
| 演示脚本 | 一次预期失败、两次通过、归档一个任务 |

[持续集成配置](../.github/workflows/test.yml)在干净的检出目录运行。测试通过后仍要单独确认资料可以公开，详见[隐私检查](privacy.zh-CN.md)。
