import sys
from pathlib import Path
from unittest.mock import patch

from tests.support import Project
from workkit import jobs
from workkit.project import KitError, Workspace

OK = [sys.executable, "-B", "-c", "print('example')"]
BAD = [sys.executable, "-B", "-c", "raise SystemExit(3)"]


class JobTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)
        self.git("add", "workkit.toml")
        self.git("commit", "-qm", "share policy")
        self.path = Path(jobs.start(self.ws, "apples", "Count apples", "Ada")["path"])

    def change(self, name="count.py", text="a = 2\n"):
        file = self.path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        self.git("add", "--", name, cwd=self.path)
        self.git("commit", "-qm", "change", cwd=self.path)

    def test_new_task_uses_current_branch_and_resumes_from_linked_tree(self):
        self.assertEqual(self.git("branch", "--show-current"), "stable")
        self.assertEqual(Workspace(self.path).state, self.ws.state)
        self.assertEqual(jobs.inspect(self.ws, "apples")["base"], "stable")
        self.assertEqual(len(jobs.list_tasks(self.ws)), 1)
        for invalid in ("Apples", "../../x", "CON"):
            with self.assertRaises(KitError):
                jobs.start(self.ws, invalid, "More work", "A")
        self.assertFalse((self.root / "count.py").exists())

    def test_handoff_stays_local(self):
        jobs.note(self.ws, "apples", "decision", "Use integers")
        jobs.note(self.ws, "apples", "rejected", "Floating point")
        jobs.note(self.ws, "apples", "next", "Check negative values")
        summary = jobs.handoff(self.ws, "apples")
        self.assertIn("Use integers", summary)
        self.assertIn("Check negative values", summary)
        self.assertIn("Floating point", summary)
        self.assertNotIn(str(self.root), summary)
        with self.assertRaises(KitError):
            jobs.note(self.ws, "apples", "other", "wrong")
        with self.assertRaises(KitError):
            jobs.note(self.ws, "apples", "fact", "secret" + "=not-for-public")
        with self.assertRaises(KitError):
            jobs.handoff(self.ws, "absent")

    def test_new_commit_or_failed_rerun_invalidates_receipt(self):
        self.assertFalse(jobs.gate(self.ws, "apples")["ready"])
        self.change()
        self.assertTrue(jobs.check(self.ws, "apples", OK)["accepted"])
        self.assertTrue(jobs.gate(self.ws, "apples")["ready"])
        self.assertFalse(jobs.check(self.ws, "apples", BAD)["accepted"])
        self.assertFalse(jobs.gate(self.ws, "apples")["ready"])
        jobs.check(self.ws, "apples", OK)
        self.change(text="a = 3\n")
        self.assertFalse(jobs.gate(self.ws, "apples")["ready"])
        self.assertEqual(3, jobs.stats(self.ws)["checks"])

    def test_review_must_match_head_and_base(self):
        self.change("migrations/tables.sql")
        result = jobs.check(self.ws, "apples", OK)
        self.assertTrue(result["accepted"])
        with self.assertRaises(KitError):
            jobs.approve(self.ws, "apples", "wrong")
        self.assertIn("review", jobs.gate(self.ws, "apples")["reasons"])
        jobs.approve(self.ws, "apples", result["oid"])
        self.assertTrue(jobs.gate(self.ws, "apples")["ready"])
        self.git("commit", "--allow-empty", "-qm", "advance")
        gate = jobs.gate(self.ws, "apples")
        self.assertIn("base moved", gate["reasons"])
        self.assertIn("review", gate["reasons"])

    def test_denied_path_never_executes(self):
        self.change("private/list.txt")
        with self.assertRaises(KitError):
            jobs.check(self.ws, "apples", OK)
        self.assertIn("denied path", jobs.gate(self.ws, "apples")["reasons"])

    def test_dirty_changed_and_missing_commands(self):
        self.change()
        cmd = [sys.executable, "-c", "open('side.txt','w').close()"]
        self.assertFalse(jobs.check(self.ws, "apples", cmd)["accepted"])
        with self.assertRaises(KitError):
            jobs.check(self.ws, "apples", OK)
        (self.path / "side.txt").unlink()
        self.assertFalse(jobs.check(self.ws, "apples", ["missing-xyz-tool"])["accepted"])
        with self.assertRaises(KitError):
            jobs.check(self.ws, "apples", [])
        with patch("workkit.jobs.subprocess.run", wraps=__import__("subprocess").run) as process:
            jobs.check(self.ws, "apples", OK)
        self.assertFalse(any(c.kwargs.get("shell") for c in process.call_args_list))

    def test_close_is_explicit_and_requires_merge(self):
        self.change()
        with self.assertRaises(KitError):
            jobs.close(self.ws, "apples", remove=True)
        jobs.check(self.ws, "apples", OK)
        self.git("merge", "--ff-only", "kit/apples")
        jobs.close(self.ws, "apples", remove=True)
        self.assertFalse(self.path.exists())
        self.assertIn("kit/apples", self.git("branch", "--list"))
        self.assertEqual(jobs.stats(self.ws)["closed"], 1)
        self.assertIn("Count apples", jobs.handoff(self.ws, "apples"))
        with self.assertRaises(KitError):
            jobs.note(self.ws, "apples", "fact", "late")

    def test_close_without_remove_preserves_checkout(self):
        self.change()
        jobs.close(self.ws, "apples")
        self.assertTrue(self.path.is_dir())
        self.assertEqual(jobs.list_tasks(self.ws), [])
        self.assertEqual(len(jobs.list_tasks(self.ws, all_tasks=True)), 1)

    def test_missing_and_switched_checkout(self):
        self.git("switch", "-q", "-c", "different", cwd=self.path)
        with self.assertRaises(KitError):
            jobs.gate(self.ws, "apples")
        with self.assertRaises(KitError):
            jobs.close(self.ws, "apples", remove=True)
        self.assertTrue(self.path.exists())

    def test_existing_folder_and_failed_setup_are_safe(self):
        (self.path.parent / "taken").mkdir()
        with self.assertRaises(KitError):
            jobs.start(self.ws, "taken", "Work", "Bo")
        self.assertEqual(len(jobs.list_tasks(self.ws)), 1)
        self.assertTrue((self.path.parent / "taken").is_dir())
