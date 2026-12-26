import io
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

from tests.support import Project
from workkit import jobs
from workkit.connect import install
from workkit.mcp import serve
from workkit.memory import Memory
from workkit.project import KitError, Workspace


class ConnectTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)

    def test_preview_apply_and_preserve(self):
        project = self.root / ".mcp.json"
        project.write_text('{"mcpServers":{"other":{"args":["hello"]}}}', encoding="utf-8")
        preview = install(self.ws)
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertEqual(preview, install(self.ws, apply=True))
        self.assertEqual([], install(self.ws, apply=True))
        servers = json.loads(project.read_text(encoding="utf-8"))["mcpServers"]
        self.assertIn("other", servers)
        self.assertEqual(servers["workkit"]["args"], ["mcp"])
        settings = tomllib.loads((self.root / ".codex/config.toml").read_text(encoding="utf8"))
        self.assertEqual("workkit", settings["mcp_servers"]["workkit"]["command"])
        for name in (".codex/hooks.json", ".claude/settings.json"):
            hooks = json.loads((self.root / name).read_text(encoding="utf-8"))["hooks"]
            self.assertTrue({"UserPromptSubmit", "PreCompact", "SessionStart", "PreToolUse"} <= set(hooks))
        self.assertTrue((self.root / ".agents/skills/workkit/SKILL.md").is_file())
        self.assertIn("workkit", json.loads((self.root / ".vscode/mcp.json").read_text())["servers"])
        self.assertNotIn(str(self.root), str(preview))

    def test_collision_rejects_before_any_write(self):
        project = self.root / ".mcp.json"
        for content in ('{"mcpServers":{"workkit":{"command":"unrelated"}}}', "invalid", "[]"):
            project.write_text(content, encoding="utf-8")
            with self.assertRaises(KitError):
                install(self.ws, apply=True)
            self.assertEqual(content, project.read_text(encoding="utf-8"))
            self.assertFalse((self.root / ".codex").exists())
            self.assertFalse((self.root / "AGENTS.md").exists())

    def test_no_global_change_or_trust(self):
        self.ws.config["targets"] = ["codex"]
        install(self.ws, apply=True)
        self.assertNotIn("trusted", (self.root / ".codex/config.toml").read_text())
        self.assertFalse((self.root / ".mcp.json").exists())
        self.assertFalse((self.home / ".codex").exists())
        hook = self.root / ".codex/hooks.json"
        data = json.loads(hook.read_text())
        data["hooks"]["PreCompact"][0]["hooks"][0]["command"] = "other"
        hook.write_text(json.dumps(data), encoding="utf-8")
        install(self.ws, apply=True)
        self.assertEqual(len(json.loads(hook.read_text())["hooks"]["PreCompact"]), 2)

    def test_mcp_negotiation_reads_and_bad_requests(self):
        Memory(self.ws.state / "memory").store("berry", "Berry count", "Three berries", layer="M2")
        requests = [
            ("initialize", {"protocolVersion": "2025-06-18"}),
            ("notifications/initialized", {}),
            ("tools/list", {}),
            ("tools/call", {"name": "memory_search", "arguments": {"query": "berry"}}),
            ("tools/call", {"name": "memory_read", "arguments": {"slug": "../private"}}),
            ("tools/call", {"name": "task_approve", "arguments": {}}),
            ("tools/call", {"name": "task_list", "arguments": {"extra": 1}}),
            ("ping", {}),
        ]
        lines = [json.dumps({"jsonrpc": "2.0", "method": kind, "params": params,
                             **({} if kind.startswith("notifications/") else {"id": i})})
                 for i, (kind, params) in enumerate(requests)]
        send = io.StringIO()
        serve(self.ws, self.root, io.StringIO("bad\n" + "\n".join(lines)), send)
        results = [json.loads(line) for line in send.getvalue().splitlines()]
        self.assertEqual(len(results), 8)
        self.assertEqual(results[0]["error"]["code"], -32700)
        self.assertEqual("2025-06-18", results[1]["result"]["protocolVersion"])
        self.assertNotIn("approve", str(results[2]))
        self.assertIn("Three berries", str(results[3]))
        self.assertTrue(results[4]["result"]["isError"])
        self.assertIn("error", results[5])
        self.assertIn("error", results[6])
        self.assertEqual({}, results[7]["result"])

    def test_mcp_and_hook_subprocesses(self):
        path = jobs.start(self.ws, "pear", "Price", "Lin")["path"]
        jobs.note(self.ws, "pear", "decision", "Round down")
        env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]), PYTHONUTF8="1")
        for cmd, body in (("hook", [{"hook_event_name": "SessionStart", "cwd": path}]),
                          ("mcp", [{"jsonrpc":"2.0","method":"initialize","id":0,"params":{}},
                                   {"jsonrpc":"2.0","method":"notifications/initialized"},
                                   {"jsonrpc":"2.0","method":"tools/call","id":1,
                                    "params":{"name":"task_resume","arguments":{}}}])):
            proc = subprocess.run([sys.executable, "-B", "-m", "workkit", cmd], cwd=path, env=env,
                                  capture_output=True, encoding="utf-8",
                                  input="".join(json.dumps(obj) + "\n" for obj in body))
            self.assertEqual(0, proc.returncode, proc.stderr)
            self.assertIn("Round down", proc.stdout)
            for line in proc.stdout.splitlines():
                json.loads(line)
