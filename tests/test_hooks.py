import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

from tests.support import Project
from workkit import jobs
from workkit.context import context, process_hook, resume
from workkit.memory import Memory
from workkit.project import Workspace, KitError


class HookTests(Project):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {"WORKKIT_MODEL_DIR": ""}))
        self.ws = Workspace.init(self.root)
        self.tree = Path(jobs.start(self.ws, "fruit", "Count fruit", "Ada")["path"])
        jobs.note(self.ws, "fruit", "next", "Check pears")
        self.mem = Memory(self.ws.state / "memory")
        self.mem.store("rule", "Reject negatives", "Validate both counts", layer="M2", touches="src/basket.py")
        self.mem.store("old", "Obsolete", "Do not use", stale_after="2000-01-01")

    def hook(self, event, **kwargs):
        return process_hook(self.ws, {"hook_event_name": event, "cwd": str(self.tree), **kwargs})

    def test_two_sessions_and_unrelated_context(self):
        jobs.start(self.ws, "other", "Other", "Lin")
        jobs.note(self.ws, "other", "next", "other-only")
        self.assertIsNone(resume(self.ws, self.root))
        self.assertEqual("other", resume(self.ws, self.root, "other")["id"])
        self.assertIsNone(resume(self.ws, self.home))
        r = self.hook("SessionStart")["hookSpecificOutput"]
        self.assertIn("Check pears", r["additionalContext"])
        self.assertNotIn("other-only", r["additionalContext"])
        self.assertEqual({}, self.hook("UserPromptSubmit", prompt="How do I make bread?"))
        prompt = "old\n[End of prior conversation context. Respond to the user’s message below.]\nReject negatives"
        for sid in ("A", "B"):
            r = self.hook("UserPromptSubmit", prompt=prompt, session_id=sid)
            self.assertIn("Reject negatives", str(r))
            self.assertNotIn("Obsolete", str(r))
            self.assertEqual({}, self.hook("UserPromptSubmit", prompt=prompt, session_id=sid))

    def test_file_hint_guard_and_passive_tools(self):
        base = dict(tool_name="Edit", tool_input={"file_path": str(self.tree / "src/basket.py")})
        out = self.hook("PreToolUse", **base)["hookSpecificOutput"]
        self.assertIn("Reject negatives", out["additionalContext"])
        self.assertNotIn("permissionDecision", out)
        for name in (".env", "sub/.env", "../escape", ".git/config", "private/data", str(self.root / "file")):
            result = self.hook("PreToolUse", tool_name="Write", tool_input={"file_path": name})
            self.assertEqual("deny", result["hookSpecificOutput"]["permissionDecision"])
        for header in ("*** Delete File: .env", "*** Move to: private/log"):
            payload = {"command": "*** Begin Patch\n*** Update File: a.py\n" + header + "\n*** End Patch"}
            self.assertIn("deny", str(self.hook("PreToolUse", tool_name="apply_patch", tool_input=payload)))
        self.assertIn("review", str(self.hook("PreToolUse", tool_name="Edit",
                                             tool_input={"file_path": "migrations/one.sql"})))
        self.assertEqual({}, self.hook("PreToolUse", tool_name="Read", tool_input={}))
        self.assertEqual({}, self.hook("Stop"))
        self.assertEqual({}, self.hook("PreToolUse", tool_name="Bash", tool_input={"command": "git status"}))

    def test_checkpoint_contains_only_recorded_data_and_live_state(self):
        self.assertEqual({}, self.hook("PreCompact", transcript_path="never-read", prompt="private chat"))
        checkpoint = self.ws.state / "checkpoints" / "fruit.md"
        snapshot = checkpoint.read_text(encoding="utf-8")
        self.assertIn("Check pears", snapshot)
        self.assertNotIn("private chat", snapshot)
        checkpoint.write_text("human notes", encoding="utf-8")
        self.hook("PreCompact")
        self.assertEqual("human notes", checkpoint.read_text(encoding="utf-8"))
        (self.tree / "basket.py").write_text("count = 1", encoding="utf8")
        self.git("add", "--", "basket.py", cwd=self.tree)
        self.git("commit", "-qm", "start", cwd=self.tree)
        jobs.check(self.ws, "fruit", [sys.executable, "-c", "pass"])
        self.assertTrue(resume(self.ws, self.tree)["ready"])
        (self.tree / "basket.py").write_text("count = 2", encoding="utf8")
        self.assertFalse(resume(self.ws, self.tree)["ready"])
        self.assertIn("dirty worktree", self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"])

    def test_no_misleading_stale_or_private_injection(self):
        self.assertEqual([], context(self.ws, "old"))
        self.assertEqual([], context(self.ws, "negative" + " pass" + "word=fictional"))
        self.assertEqual([], context(self.ws, "what about the other of a"))
        with self.assertRaises(KitError):
            context(self.ws, "", path="../secrets")
        self.assertEqual({}, self.hook("UserPromptSubmit", prompt="Reject negatives\n[Request interrupted by user]\nOK"))
        self.assertEqual({}, process_hook(self.ws, {"hook_event_name": "SessionStart", "cwd": str(self.home)}))

    def test_explicit_root_resume_is_bound_to_one_session_only(self):
        source = {"cwd": str(self.root), "session_id": "specific-session"}
        joined = self.hook("UserPromptSubmit", prompt="接手 fruit", **source)
        self.assertIn("Check pears", str(joined))
        self.assertEqual({}, self.hook("SessionStart", cwd=str(self.root), session_id="new"))
        self.assertIn("Check pears", str(self.hook("SessionStart", **source)))
        self.hook("PreCompact", **source)
        self.assertTrue((self.ws.state / "checkpoints" / "fruit.md").exists())
        self.assertNotIn(b"specific-session", (self.ws.state / "state.sqlite").read_bytes())
        jobs.close(self.ws, "fruit")
        self.assertEqual({}, self.hook("SessionStart", **source))

    def test_long_handoff_keeps_the_next_action_ahead_of_details(self):
        for kind in ("fact", "decision", "rejected"):
            for number in range(2):
                jobs.note(self.ws, "fruit", kind, str(number) + "sample " * 65)
        jobs.note(self.ws, "fruit", "next", "Confirm the second count")
        output = self.hook("SessionStart")["hookSpecificOutput"]["additionalContext"]
        self.assertLess(len(output), 2300)
        self.assertIn("Confirm the second count", output)
        payload = json.loads(output.split("\n", 1)[1])
        self.assertEqual("fruit", payload["id"])

    def test_unknown_checkout_or_large_input_does_not_leak_context(self):
        self.assertEqual({}, self.hook("UserPromptSubmit", prompt="Reject negatives", cwd=str(self.home)))
        self.assertEqual({}, self.hook("UserPromptSubmit", prompt="[Conversation context carried over\nReject negatives"))
