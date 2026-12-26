# 验证一个克隆

[English](testing.md) · **简体中文**

[首页](../README.zh-CN.md) · [命令手册](commands.zh-CN.md)

准备完整的 Git 克隆和带 SQLite FTS5 的 Python 3.11 或更高版本。在仓库根目录运行以下命令。

```sh
python -B -X utf8 -m unittest discover -s tests -t .
python -B -X utf8 scripts/demo.py --lang en
python -B -X utf8 scripts/demo.py --lang zh-CN
python -B -X utf8 scripts/relay.py --lang en
python -B -X utf8 scripts/relay.py --lang zh-CN
python -B -X utf8 scripts/audit_public.py --history
git diff --check
```

测试会创建临时仓库，并在其中设置虚构的提交身份。在不允许创建符号链接的系统中，链接测试会模拟相关判断。发布检查会读取真实仓库的历史和作者信息。演示提交请使用公开的匿名邮箱或示例地址。

接手演示在临时项目中模拟客户端事件，调用真实的本地 MCP 子进程，不登录任何编辑器。测试加密交接前请安装 sync 可选依赖，持续集成会安装它。通用语义测试使用固定输出的测试编码器。要运行真实模型，请按[接入说明](extension.zh-CN.md)配置，并先用 `workkit doctor` 检查。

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

## 重新生成动图

[生成脚本](../scripts/render_demo.py)会运行首页的[离线练习](../scripts/demo.py)，从实际返回的 JSON 里选取字段，并排版交接记录。回放会缩短提交号，用 `python` 代替本机解释器路径，调整播放节奏。整个过程无需读取桌面或终端历史。提交来自临时果园仓库，每次运行的提交号可能不同。

只有制作动图时需要 Pillow。请在工具仓库根目录激活虚拟环境，选择一个新的输出目录。

```sh
python -m pip install "Pillow>=10"
python -X utf8 scripts/render_demo.py --out out/replay
```

默认生成中英文两份动图。只生成简体中文版时加 `--lang zh-CN`，只生成英文版时加 `--lang en`。如需指定字体，可将 `WORKKIT_FONT_BODY`、`WORKKIT_FONT_BOLD`、`WORKKIT_FONT_MONO`、`WORKKIT_FONT_HAN` 和 `WORKKIT_FONT_HAN_BOLD` 设为本机字体文件路径。最后两项需要支持简体中文。[架构图 SVG](../assets/architecture.zh-CN.svg)可以直接编辑。

更换动图前，请逐段检查画面。在本仓库根目录运行[发布脚本](../scripts/audit_public.py)时，它会按文件路径和 SHA-256 单独列出已复核的 GIF。字节变化或文件改名都会重新触发检查。历史扫描仍需保留旧版本摘要。安装后的 `workkit audit` 命令依旧会标记所有二进制文件。
