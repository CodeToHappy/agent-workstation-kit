"""Exercise the installed entry point's public contract without touching real clients."""
import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tests.support import Project
from workkit import cli


class CommandWorkflowTests(Project):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, WORKKIT_LANG="en", WORKKIT_MODEL_DIR=""))
        self.call("init")

    def call(self, *argv, code=0, source="", cwd=None, lang="en"):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "stdin", io.StringIO(source)), redirect_stdout(stdout), redirect_stderr(stderr):
            status = cli.main(["--lang", lang, "--path", str(cwd or self.root), *argv])
        self.assertEqual(status, code, stderr.getvalue())
        return json.loads(stdout.getvalue() or stderr.getvalue())

    def test_project_and_session(self):
        self.assertTrue(self.call("guides"))
        self.assertIn(".codex/hooks.json", self.call("connect"))
        self.call("connect", "--apply")
        self.assertTrue(self.call("doctor")["ok"])
        self.assertTrue(Path(self.call("board")["file"]).exists())
        self.assertEqual("quick", self.call("route", "docs", "a.md", lang="zh-CN")["tier"])
        self.assertFalse(self.call("dispatch", "check count")["ran"])
        self.assertIn("error", self.call("sync", "import", "other.wk", code=2))
        self.assertTrue(self.call("audit", "--history")["ok"])
        self.assertEqual({}, self.call("hook", source="malformed"))
        self.assertIn("error", self.call("task", "resume", code=2))
        self.assertIn("任务", self.call("task", "resume", "missing", code=2, lang="zh-CN")["error"])

    def test_task_and_check_evidence(self):
        checkout = Path(self.call("task", "start", "small", "Count fruit")["path"])
        self.assertEqual("small", self.call("task", "list")[0]["id"])
        self.call("task", "note", "small", "decision", "Verify both")
        self.assertIn("Verify both", self.call("task", "handoff", "small"))
        self.assertTrue(self.call("task", "checkpoint", cwd=checkout)["saved"])
        event = json.dumps({"hook_event_name": "SessionStart", "cwd": str(checkout)})
        self.assertIn("Verify both", str(self.call("hook", source=event, cwd=checkout)))
        (checkout / "basket.py").write_text("count = 3\n", encoding="utf-8")
        self.git("add", "basket.py", cwd=checkout)
        self.git("commit", "-qm", "change count", cwd=checkout)
        self.assertFalse(self.call("task", "gate", "small", code=1)["ready"])
        self.call("task", "check", "small", sys.executable, "-c", "exit(1)", code=1)
        self.assertTrue(self.call("task", "check", "small", sys.executable, "-c", "pass")["accepted"])
        head = self.call("task", "inspect", "small")["oid"]
        self.assertEqual(head, self.call("task", "approve", "small", head)["approved"])
        self.assertTrue(self.call("task", "resume", cwd=checkout)["ready"])
        self.assertEqual(2, self.call("task", "stats")["checks"])
        self.assertFalse(self.call("task", "close", "small")["removed"])

    def test_memory_and_operator_review(self):
        for name in ("one", "two"):
            self.call("memory", "store", name, "Missing fruit", "Wrong sum", "--layer", "M4",
                      "--touches", "basket.py")
        self.assertEqual(2, self.call("memory", "reindex")["indexed"])
        self.assertEqual(2, len(self.call("memory", "search", "--file", "basket.py")))
        self.assertEqual(1, len(self.call("memory", "review")["candidates"]))
        args = ("memory", "promote", "sum", "Check pears", "--incidents", "one,two")
        self.call(*args, "--apply", self.call(*args)["plan"])
        self.assertEqual("sum", self.call("context", "--file", "basket.py")[0]["id"])
        self.assertEqual(1, self.call("memory", "feedback", "sum", "helpful")["feedback"])
        args = ("memory", "correct", "sum", "rule", "Check both counts")
        self.call(*args, "--apply", self.call(*args)["plan"])
        self.assertEqual("rule", self.call("memory", "get", "sum")["current"])
        selected = self.call("sync", "export", str(self.home / "notes.wk"), "--note", "rule")
        self.assertEqual(["one", "rule", "sum", "two"], selected["notes"])

    def test_mcp_is_read_only(self):
        msg = json.dumps({"id": 1, "jsonrpc": "2.0", "method": "initialize", "params": {}})
        self.assertIn("tools", self.call("mcp", source=msg)["result"]["capabilities"])

    def test_new_private_terms_cover_existing_task_titles_on_mcp(self):
        from workkit.mcp import serve

        self.call("task", "start", "fruit", "Example Orchard")
        terms = self.home / "terms.txt"
        terms.write_text("Example Orchard", encoding="utf8")
        request = [{"id": 1, "method": "initialize"},
                   {"id": 2, "method": "tools/call", "params": {"name": "task_list"}}]
        source = io.StringIO("".join(json.dumps({"jsonrpc": "2.0", **r}) + "\n" for r in request))
        out = io.StringIO()
        with patch.dict(os.environ, WORKKIT_PRIVATE_TERMS=str(terms)):
            serve(cli.Workspace(self.root), self.root, source, out)
        self.assertNotIn("Example Orchard", out.getvalue())
        self.assertTrue(json.loads(out.getvalue().splitlines()[-1])["result"]["isError"])

    def test_memory_identity_cannot_expose_a_private_label(self):
        terms = self.home / "terms.txt"
        terms.write_text("offlimits", encoding="utf8")
        with patch.dict(os.environ, WORKKIT_PRIVATE_TERMS=str(terms)):
            self.assertIn("error", self.call("task", "start", "offlimits", "Review", code=2))
            self.assertIn("error", self.call("memory", "store", "example", "Note", "text",
                                             "--touches", "offlimits.py", code=2))
            self.assertEqual([], self.call("task", "list"))

    def test_no_project_secret_in_instructions_or_preview(self):
        cfg = self.root / "workkit.toml"
        text = cfg.read_text(encoding="utf8")
        cfg.write_text(text.replace("Work on", "pass" + "word=example-hidden Work on"), encoding="utf8")
        self.assertIn("error", self.call("connect", "--apply", code=2))
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertFalse((self.root / ".mcp.json").exists())

    def test_no_malformed_edit_can_receive_an_allow_decision(self):
        for tool in ([], {}, 9, None):
            result = self.call("hook", source=json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool}))
            self.assertNotIn("allow", str(result))
        denied = self.call("hook", source=json.dumps({"hook_event_name": "PreToolUse",
                          "tool_name":"Write","tool_input":{"file_path":"auth.key"}, "cwd":str(self.root)}))
        self.assertIn("deny", str(denied))

    def test_missing_optional_config_does_not_leak_original_settings(self):
        cfg = self.root / ".mcp.json"
        cfg.write_text('{"other":"private","mcpServers":false}', encoding="utf-8")
        result = self.call("connect", "--apply", code=2)
        self.assertNotIn("private", str(result))

    def test_local_terms_also_guard_existing_notes_and_client_output(self):
        self.call("memory", "store", "orchard", "Review Orchard", "Fictional pear basket")
        self.call("memory", "reindex")
        labels = self.home / "do-not-share.txt"
        with patch.dict(os.environ, WORKKIT_PRIVATE_TERMS=str(labels)):
            self.assertIn("error", self.call("guides", code=2))
            labels.write_text("fictional pear\n", encoding="utf-8")
            self.assertIn("error", self.call("memory", "get", "orchard", code=2))
            self.assertIn("error", self.call("dispatch", "fictional pear", "--run", code=2))
            self.assertNotIn("pear", str(self.call("hook", source=json.dumps(
                {"hook_event_name": "UserPromptSubmit", "prompt": "orchard"}))))
            self.assertFalse((self.root / "AGENTS.md").exists())

    def test_cannot_share_legacy_settings_that_contain_credentials(self):
        cfg = self.root / ".mcp.json"
        original = json.dumps({"mcpServers": {"other": {"env": {"API_" + "KEY": "example" + "-only"}}}})
        cfg.write_text(original, encoding="utf8")
        self.assertIn("error", self.call("connect", "--apply", code=2))
        self.assertEqual(original, cfg.read_text(encoding="utf8"))
        self.assertFalse((self.root / ".codex").exists())

    def test_multiline_hook_and_private_path_guard(self):
        data = {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": ".env"},
                "cwd": str(self.root)}
        self.assertIn("deny", str(self.call("hook", source=json.dumps(data, indent=2))))
        data["tool_input"] = {"file_path": ".git/config"}
        self.assertIn("deny", str(self.call("hook", source=json.dumps(data))))
