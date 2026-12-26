"""Exercise the language controls exactly as a reader uses them."""
import json
import os
import re
import subprocess
import sys
import unittest
from pathlib import Path

from tests.support import Project

ROOT = Path(__file__).resolve().parents[1]


class GuideLinks(unittest.TestCase):
    def test_every_reader_page_has_a_return_link(self):
        files = [ROOT / p for p in ("README.md", "CHANGELOG.md", "CONTRIBUTING.md", "SECURITY.md",
                                     "examples/starter-project/README.md")]
        files.extend(p for p in (ROOT / "docs").glob("*.md") if ".zh-CN." not in p.name)
        for en in files:
            zh = en.with_suffix(".zh-CN.md")
            with self.subTest(page=en.name):
                a, b = (file.read_text(encoding="utf-8") for file in (en, zh))
                self.assertIn(f"[简体中文]({zh.name})", a[:300])
                self.assertIn(f"[English]({en.name})", b[:300])
                for file, body in ((en, a), (zh, b)):
                    self.assertNotIn("\\\x60", body)
                    self.assertEqual(body.count("\x60" * 3) % 2, 0)
                    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", body):
                        if "://" in target:
                            continue
                        resolved = (file.parent / target).resolve()
                        self.assertTrue(resolved.is_relative_to(ROOT) and resolved.is_file(), target)
                        if file == zh and target.endswith(".md") and target != en.name:
                            self.assertTrue(target.endswith(".zh-CN.md"), target)


class LanguageTests(Project):
    def run_kit(self, *args, lang=None, code=0):
        env = dict(os.environ, PYTHONPATH=str(ROOT), WORKKIT_LANG=lang or "en", PYTHONUTF8="1")
        run = subprocess.run([sys.executable, "-B", "-m", "workkit", *args], cwd=self.root,
                             capture_output=True, encoding="utf-8", env=env)
        self.assertEqual(run.returncode, code, run.stderr)
        return run.stdout if code == 0 or run.stdout else run.stderr

    def test_help_override_and_preserve_json_fields(self):
        self.assertIn("任务", self.run_kit("--lang", "zh-CN", "--help"))
        self.assertIn("工作树", self.run_kit("task", "--help", lang="zh-CN"))
        self.assertIn("workspace", self.run_kit("--lang", "en", "--help", lang="zh-CN").lower())
        self.run_kit("init")
        zh = json.loads(self.run_kit("route", "更新说明", "a.md", lang="zh-CN"))
        en = json.loads(self.run_kit("route", "fix", "a.md"))
        self.assertEqual(zh.keys(), en.keys())
        self.assertEqual(zh["tier"], "quick")
        self.assertIn("文档", zh["reason"])

    def test_chinese_project_instructions_are_opt_in(self):
        self.run_kit("--lang", "zh-CN", "init")
        before = (self.root / "workkit.toml").read_bytes()
        self.run_kit("init")
        self.assertEqual(before, (self.root / "workkit.toml").read_bytes())
        self.run_kit("guides", "--apply")
        self.assertIn("交接", (self.root / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertIn("用法", self.run_kit("--lang", "zh-CN", "--help"))

    def test_handoff_localizes_headings_only(self):
        self.run_kit("init")
        self.run_kit("task", "start", "fruit", "统计苹果", "--owner", "Ada")
        self.run_kit("task", "note", "fruit", "decision", "拒绝负数")
        zh = json.loads(self.run_kit("--lang", "zh-CN", "task", "handoff", "fruit"))
        en = json.loads(self.run_kit("task", "handoff", "fruit"))
        self.assertIn("## 决策", zh)
        self.assertIn("## Decision", en)
        self.assertIn("拒绝负数", en)
        self.assertIn("统计苹果", zh)
        self.assertEqual(json.loads(self.run_kit("task", "inspect", "fruit"))["id"], "fruit")

    def test_check_and_audit_exit_codes(self):
        self.run_kit("init")
        self.run_kit("task", "start", "fruit", "Count fruit")
        self.assertFalse(json.loads(self.run_kit("task", "gate", "fruit", code=1))["ready"])
        bad = self.run_kit("task", "inspect", "unknown", lang="zh-CN", code=2)
        self.assertIn("任务", json.loads(bad)["error"])
        (self.root / ".env").write_text("test", encoding="utf-8")
        self.git("add", "--", ".env")
        self.assertFalse(json.loads(self.run_kit("audit", "--staged", code=1))["ok"])
