# 果园练习 · 两位助手交接一次修复

[English](README.md) · **简体中文**

[首页](../../README.zh-CN.md) · [命令手册](../../docs/commands.zh-CN.md) · [演示源码](../../scripts/demo.py)

[果篮函数](basket.py)把两种水果的数量加起来。[测试](test_basket.py)要求任何数量为负数时都抛出 `ValueError`。第二个助手怎样在没有原聊天记录的情况下接手修复？

## 一条命令体验

在工具仓库根目录执行 `python scripts/demo.py --lang zh-CN`。脚本会创建独立的临时目录，检查每一步结果，结束时回收目录。已有项目不会被修改。

## 手动操作

下面会在仓库旁边新建 `orchard`。如果同名目录已存在，请统一改成其他名称。先在工具仓库根目录激活 Python 虚拟环境，再在同一个终端中依次执行。

```sh
python -m pip install .
python -c "from pathlib import Path; import shutil; p=Path('../orchard'); p.mkdir(); shutil.copy('examples/starter-project/basket.py', p); shutil.copy('examples/starter-project/test_basket.py', p)"
cd ../orchard
git init -b stable
git config user.name Orchard
git config user.email demo@example.org
workkit --lang zh-CN init
git add -- basket.py test_basket.py workkit.toml
git commit -m "start orchard"
workkit task start fruit "拒绝负数" --owner Ada
workkit task note fruit decision "相加前分别检查两个数量"
workkit task note fruit next "修复梨数量为负的情况"
workkit --lang zh-CN task handoff fruit
```

`start` 输出里的 `path` 指向相邻的工作树。从当前 `orchard` 目录切换过去，先运行测试复现问题。

```sh
cd ../orchard.workkit/fruit
python -B -m unittest test_basket
```

这一步应当失败，因为 `count(2, -1)` 会返回 1。打开**任务工作树**中的 `basket.py`，只替换函数。

```python
def count(apples, pears):
    if min(apples, pears) < 0:
        raise ValueError("negative fruit count")
    return apples + pears
```

在当前工作树提交修复，再针对新提交执行检查。

```sh
git add -- basket.py
git commit -m "validate both counts"
workkit task check fruit python -B -m unittest test_basket
workkit task gate fruit
```

预期分别看到 `accepted: true` 和 `ready: true`。如果又有新提交，旧结果就会失效。完成复核后，回到最初的工作目录执行合并。

```sh
cd ../../orchard
git merge --ff-only kit/fruit
workkit task close fruit --remove
workkit task stats
workkit audit --history
```

工具会移除已合并的工作树，保留分支。归档后仍能读取交接内容。[查看记录的保存方式 →](../../docs/architecture.zh-CN.md)
