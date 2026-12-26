#!/usr/bin/env python3
"""Rehearse a client switch in a clean offline repository, without using real agent accounts."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def relay(lang="en", board=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "WORKKIT_"))}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", PYTHONPATH=str(ROOT), PYTHONUTF8="1", WORKKIT_LANG=lang)
    zh = lang == "zh-CN"

    def say(en, cn):
        print(cn if zh else en, flush=True)

    def require(value):
        if not value:
            raise RuntimeError("Unexpected result. Check the preceding step.")

    def run(folder, args, data=None, code=0):
        result = subprocess.run(args, input=data or "", cwd=folder, env=env, capture_output=True,
                                encoding="utf-8", timeout=45)
        if result.returncode != code:
            raise RuntimeError(f"{Path(args[0]).name} exited with status {result.returncode}.")
        return result.stdout

    def kit(*args, folder=None, payload=None, code=0):
        data = json.dumps(payload) + "\n" if payload else None
        return json.loads(run(folder or project, [sys.executable, "-B", "-m", "workkit", *args], data, code))

    with tempfile.TemporaryDirectory(prefix="workkit-relay-") as folder:
        project = Path(folder) / "orchard"
        project.mkdir()
        for name in ("basket.py", "test_basket.py"):
            shutil.copyfile(ROOT / "examples" / "starter-project" / name, project / name)
        for args in (["init", "-q", "-b", "stable"], ["config", "user.name", "Orchard"],
                     ["config", "user.email", "demo@example.org"]):
            run(project, ["git", *args])
        kit("init")
        planned = kit("connect")
        require(kit("connect", "--apply") == planned and not kit("connect"))
        run(project, ["git", "add", "--", "workkit.toml", "basket.py", "test_basket.py", *planned])
        run(project, ["git", "commit", "-qm", "share project rules"])
        say("01  Five client profiles generated. A second preview is empty.",
            "01  五种客户端配置已生成。再次预览没有差异。")

        tree = Path(kit("task", "start", "fruit", "拒绝负数" if zh else "Reject negative counts",
                        "--owner", "Ada")["path"])
        decision = "先检查两个输入再求和" if zh else "Validate both inputs before adding"
        todo = "测试第二项为负的情况" if zh else "Test a negative second count"
        kit("task", "note", "fruit", "decision", decision)
        kit("task", "note", "fruit", "next", todo)
        kit("task", "note", "fruit", "rejected", "只判断总数" if zh else "Checking the total alone")
        kit("hook", folder=tree, payload={"hook_event_name": "PreCompact", "cwd": str(tree)})
        require((project / ".git/workkit/checkpoints/fruit.md").is_file())
        event = kit("hook", folder=tree, payload={"hook_event_name": "SessionStart", "cwd": str(tree)})
        require(todo in event["hookSpecificOutput"]["additionalContext"])
        say("02  Ada → Lin · SessionStart restored the next step", "02  Ada → Lin · 新会话已恢复下一步")
        print("    " + todo)

        for name, case in [("pear", "Pear count"), ("apple", "Apple count")]:
            kit("memory", "store", name, case, "Negative count", "--layer", "M4", "--touches", "basket.py")
        promote = ["memory", "promote", "fruit-rule", decision, "--incidents", "pear,apple",
                   "--exclude", "test_basket.py"]
        preview = kit(*promote)
        require(not preview["applied"] and kit(*promote, "--apply", preview["plan"])["applied"])
        event = kit("hook", folder=tree, payload={"hook_event_name": "PreToolUse", "cwd": str(tree),
                                                "tool_name": "Edit", "tool_input": {"file_path": "basket.py"}})
        require(decision in event["hookSpecificOutput"]["additionalContext"])
        say("03  Two cases → one reviewed rule · basket.py", "03  两条案例提炼为一条规则，编辑 basket.py 时命中")
        print("    " + decision)

        event = kit("hook", folder=tree, payload={"hook_event_name": "PreToolUse", "cwd": str(tree),
                                                "tool_name": "Write", "tool_input": {"file_path": ".env"}})
        require(event["hookSpecificOutput"]["permissionDecision"] == "deny")
        say("04  A simulated write to .env was denied.", "04  模拟写入 .env，钩子已拒绝。")
        (tree / "basket.py").write_text("def count(a, b):\n    if min(a, b) < 0:\n        raise ValueError\n"
                                        "    return a + b\n", encoding="utf-8")
        run(tree, ["git", "add", "--", "basket.py"])
        run(tree, ["git", "commit", "-qm", "check both inputs"])
        require(kit("task", "check", "fruit", sys.executable, "-B", "-m", "unittest", "test_basket")["accepted"])
        require(kit("task", "resume", folder=tree)["ready"])
        kit("task", "note", "fruit", "evidence", "果篮测试已通过" if zh else "Basket tests passed")
        kit("task", "note", "fruit", "next", "复核后合并" if zh else "Review and merge")
        say("05  A fresh test receipt matches the current task and base.", "05  新测试结果与当前任务、基线均匹配。")

        messages = [
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25"}},
            {"method": "notifications/initialized"}, {"id": 2, "method": "tools/list"},
            {"id": 3, "method": "tools/call", "params": {"name": "task_resume", "arguments": {}}},
        ]
        stream = "".join(json.dumps({"jsonrpc": "2.0", **msg}) + "\n" for msg in messages)
        replies = [json.loads(s) for s in run(tree, [sys.executable, "-B", "-m", "workkit", "mcp"],
                                              stream).splitlines()]
        require(len(replies[1]["result"]["tools"]) == 6 and
                json.loads(replies[2]["result"]["content"][0]["text"])["ready"])
        say("06  MCP · 6 tools, same task, same result.", "06  MCP · 六个只读工具，读取到相同任务和验收结果。")
        if board:
            if Path(board).suffix.lower() != ".html":
                raise ValueError("Choose a new .html file for the sample board.")
            page = Path(kit("board")["file"])
            with Path(board).open("xb") as output:
                output.write(page.read_bytes())
            say("07  Wrote the sample board.", "07  已保存示例看板。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("en", "zh-CN"), default="en")
    parser.add_argument("--board", type=Path, help="New HTML file for the synthetic project")
    args = parser.parse_args()
    relay(args.lang, args.board)
