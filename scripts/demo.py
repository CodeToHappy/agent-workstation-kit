#!/usr/bin/env python3
"""Rehearse a two-agent handoff inside one disposable repository, entirely offline."""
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
SAMPLE = ROOT / "examples" / "starter-project"


def run(lang, *, observe=None):
    """Optionally pass each successful invocation and its decoded result to a local renderer."""
    def say(en, zh):
        print(zh if lang == "zh-CN" else en, flush=True)

    def choose(en, zh):
        return zh if lang == "zh-CN" else en

    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ALLOW_PROTOCOL="file",
               GIT_TERMINAL_PROMPT="0", PYTHONPATH=str(ROOT), PYTHONUTF8="1", WORKKIT_LANG=lang)

    def command(folder, argv, expected=0):
        r = subprocess.run(argv, env=env, cwd=folder, capture_output=True, encoding="utf-8", timeout=60)
        if r.returncode != expected:
            raise RuntimeError(f"Unexpected status {r.returncode} for {Path(argv[0]).name}. "
                               f"Expected {expected}. {r.stderr[:220]}")
        return r.stdout

    def git(folder, *args):
        return command(folder, ["git", *args])

    def kit(*args, expected=0):
        result = json.loads(command(project, [sys.executable, "-B", "-m", "workkit", *args], expected))
        if observe is not None:
            observe(args, result)
        return result

    def require(condition, hint):
        if not condition:
            raise RuntimeError(hint)

    with tempfile.TemporaryDirectory(prefix="workkit-demo-") as root:
        project = Path(root) / "orchard"
        project.mkdir()
        for name in ("basket.py", "test_basket.py"):
            shutil.copyfile(SAMPLE / name, project / name)
        git(project, "init", "-q", "-b", "stable")
        git(project, "config", "user.name", "Orchard")
        git(project, "config", "user.email", "demo@example.org")
        kit("init")
        plan = kit("guides")
        require(len(plan) == 5 and plan == kit("guides", "--apply"), "Guide mismatch")
        git(project, "add", "--", "basket.py", "test_basket.py", "workkit.toml", *plan)
        git(project, "commit", "-qm", "start orchard")
        say("01  One project policy · five client guides", "01  一份项目规则生成五份客户端指引")

        task = kit("task", "start", "fruit", choose("Reject negative counts", "拒绝负数"), "--owner", "Ada")
        tree = Path(task["path"])
        runner = ("task", "check", "fruit", sys.executable, "-B", "-m", "unittest", "test_basket")
        kit("task", "note", "fruit", "decision", choose("Validate both inputs before adding.",
                                                       "先分别检查两种水果的数量，再求和。"))
        kit("task", "note", "fruit", "next", choose("Run the basket tests.", "运行果篮测试。"))
        say("02  Ada → Lin · check the handoff", "02  Ada 把任务交给 Lin，读取交接记录")
        print(kit("task", "handoff", "fruit"))
        source = tree / "basket.py"
        original = source.read_text(encoding="utf-8")
        for expression, expected in [("apples < 0", 1), ("min(apples, pears) < 0", 0)]:
            code = f'    if {expression}:\n        raise ValueError("negative fruit count")\n    return'
            source.write_text(original.replace("    return", code), encoding="utf-8")
            git(tree, "add", "--", "basket.py")
            git(tree, "commit", "-qm", "validate " + expression)
            receipt = kit(*runner, expected=expected)
            require(receipt["code"] == expected and receipt["accepted"] == (expected == 0), "Check mismatch")
            if expected:
                say("03  FAIL · a negative pear count slips through", "03  测试按预期失败，梨的数量为负时没有报错")
        require(kit("task", "gate", "fruit")["ready"], "Pass expected")
        say("04  PASS · both inputs checked", "04  测试通过，两个输入都已检查")
        (tree / "README.md").write_text("# Orchard\n", encoding="utf-8")
        git(tree, "add", "--", "README.md")
        git(tree, "commit", "-qm", "document the exercise")
        stale = kit("task", "gate", "fruit", expected=1)
        require("missing or stale check" in stale["reasons"], "Old evidence was reused")
        say("05  STALE · another commit requires a fresh check", "05  新提交使上次结果失效，需要重测")
        kit(*runner)
        require(kit("task", "gate", "fruit")["ready"], "Expected fresh evidence")
        git(project, "merge", "--ff-only", "kit/fruit")
        kit("task", "close", "fruit", "--remove")

        kit("memory", "store", "fruit-v1", "First rule", "Check apples only.", "--layer", "M2")
        body = choose("Check apples and pears.", "检查苹果和梨的数量。")
        kit("memory", "store", "fruit-v2", "Revised rule", body, "--layer", "M2", "--supersedes", "fruit-v1")
        hit = kit("memory", "search", "fruit-v1")[0]
        require(hit["body"] == body and hit["redirect_chain"] == ["fruit-v1", "fruit-v2"], "Retired rule")
        say("06  fruit-v1 → fruit-v2 · " + body, "06  fruit-v1 → fruit-v2 · " + body)
        require(kit("audit", "--history")["ok"], "Unexpected audit finding")
        summary = kit("task", "stats")
        require(summary["checks"] == 3 and summary["accepted"] == 2, "Unexpected run counts")
        say("07  DONE · 3 checks, 2 passes, 1 archive. History clean.",
            "07  完成 · 3 次检查，2 次通过，归档 1 个任务。历史扫描无命中。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lang", choices=("en", "zh-CN"), default=os.environ.get("WORKKIT_LANG", "en"))
    run(parser.parse_args().lang)
