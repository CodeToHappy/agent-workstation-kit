import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.support import Project
from workkit import jobs
from workkit.dispatch import dispatch
from workkit.memory import Memory
from workkit.project import KitError, Workspace
from workkit.transfer import export_bundle, import_bundle


class DispatchTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)
        self.runner = self.home / "read prompt.py"
        self.runner.write_text("import sys\nprint(sys.argv[1],sys.stdin.read())\n", encoding="utf-8")
        self.enterContext(patch.dict(os.environ, {
            "WORKKIT_QUICK": json.dumps([sys.executable, str(self.runner), "quick"]),
            "WORKKIT_STANDARD": json.dumps([sys.executable, str(self.runner), "standard"]),
            "WORKKIT_DEEP": json.dumps([sys.executable, str(self.runner), "deep"]),
        }))

    def test_preview_and_opt_in_selection(self):
        with patch("workkit.dispatch.subprocess.run") as runner:
            self.assertFalse(dispatch(self.ws, self.root, "fix typo", ["guide.md"])["ran"])
            runner.assert_not_called()
        for prompt, paths, name in [("fix", ["guide.md"], "quick"), ("test", [], "standard"),
                                    ("investigate a deadlock", [], "deep")]:
            result = dispatch(self.ws, self.root, prompt, paths, run=True)
            self.assertEqual(result["tier"], name)
            self.assertEqual(result["output"].strip(), f"{name} {prompt}")

    def test_deny_review_and_no_shell(self):
        for path in [".env", "private/example.py", ".git/config", "migrations/a.sql"]:
            with self.assertRaises(KitError):
                dispatch(self.ws, self.root, "change", [path], run=True)
        marker = self.root / "unsafe"
        response = dispatch(self.ws, self.root, "hello && echo 1 > unsafe", [], run=True)
        self.assertIn("hello && echo", response["output"])
        self.assertFalse(marker.exists())
        for bad in ("", "oops", "[]", '"cmd"', '["../script"]'):
            with patch.dict(os.environ, WORKKIT_STANDARD=bad), self.assertRaises(KitError):
                dispatch(self.ws, self.root, "example", [], run=True)
        with self.assertRaises(KitError):
            dispatch(self.ws, self.root, "pass" + "word=sample-value", [], run=True)

    def test_runner_failure_no_echo(self):
        with patch.dict(os.environ, WORKKIT_STANDARD=json.dumps([sys.executable, "-c", "exit(22)"])):
            with self.assertRaises(KitError):
                dispatch(self.ws, self.root, "check now", [], run=True)
        with patch.dict(os.environ, WORKKIT_STANDARD=json.dumps([sys.executable, "-c", "print('private'+'@mail.dev')"])):
            with self.assertRaises(KitError):
                dispatch(self.ws, self.root, "check now", [], run=True)


@unittest.skipUnless(importlib.util.find_spec("cryptography"), "Install the sync extra")
class TransferTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)
        self.file = self.home / "change.wk"
        self.phrase = " ".join(["test", "only", "passphrase", "example"])
        self.mem = Memory(self.ws.state / "memory")
        self.mem.store("a", "Apples", "first")
        self.mem.store("b", "Price", "Recount pears", supersedes="a", touches="basket.py", layer="M2")
        self.mem.store("unrelated", "Other", "leave behind")
        jobs.start(self.ws, "pick", "Pick fruit", "Lin")
        jobs.note(self.ws, "pick", "next", "Check the fruit")
        self.other = self.home / "recipient"
        self.git("clone", "-q", str(self.root), str(self.other))
        self.dst = Workspace.init(self.other)
        jobs.start(self.dst, "receive", "Review fruit", "Ada")

    def test_explicit_scope_and_import_preview(self):
        origin = Path(jobs.inspect(self.ws, "pick")["path"])
        (origin / "basket.py").write_text("value = 4\n", encoding="utf8")
        self.git("add", "--", "basket.py", cwd=origin)
        self.git("commit", "-qm", "record a result", cwd=origin)
        received = jobs.check(self.ws, "pick", [sys.executable, "-c", "pass"])
        jobs.approve(self.ws, "pick", received["oid"])
        self.assertTrue(jobs.gate(self.ws, "pick")["ready"])
        plan = export_bundle(self.ws, self.file, ["b"], "pick", self.phrase)
        self.assertEqual(["a", "b"], plan["notes"])
        self.assertFalse(self.file.exists())
        export_bundle(self.ws, self.file, ["b"], "pick", self.phrase, apply=plan["plan"])
        self.assertNotIn(b"Recount pears", self.file.read_bytes())
        incoming = import_bundle(self.dst, self.file, "receive", self.phrase)
        self.assertNotIn("Check the fruit", jobs.handoff(self.dst, "receive"))
        with self.assertRaises(KitError):
            import_bundle(self.dst, self.file, "receive", self.phrase, apply="wrong")
        import_bundle(self.dst, self.file, "receive", self.phrase, apply=incoming["plan"])
        self.assertIn("Check the fruit", jobs.handoff(self.dst, "receive"))
        self.assertEqual(0, jobs.stats(self.dst)["checks"])
        self.assertFalse(jobs.gate(self.dst, "receive")["ready"])
        imported = jobs.inspect(self.dst, "receive")
        self.assertIsNone(imported["review_oid"])
        self.assertFalse((Path(imported["path"]) / "basket.py").exists())
        memory = Memory(self.dst.state / "memory")
        self.assertEqual("b", memory.read("a")["current"])
        self.assertEqual(["basket.py"], memory.read("b")["touches"])
        self.assertFalse((memory.root / "unrelated.md").exists())
        repeat = import_bundle(self.dst, self.file, "receive", self.phrase)
        self.assertEqual(0, repeat["new_records"])
        self.assertEqual([], repeat["notes"])

    def test_no_overwrite_no_credentials_no_bad_import(self):
        plan = export_bundle(self.ws, self.file, ["b"], "", self.phrase)
        export_bundle(self.ws, self.file, ["b"], "", self.phrase, apply=plan["plan"])
        with self.assertRaises(KitError):
            export_bundle(self.ws, self.file, ["b"], "", self.phrase, apply=plan["plan"])
        with self.assertRaises(KitError):
            import_bundle(self.dst, self.file, "", "invalid example phrase")
        Memory(self.dst.state / "memory").store("b", "Conflict", "Different")
        with self.assertRaises(KitError):
            import_bundle(self.dst, self.file, "", self.phrase)
        with self.assertRaises(KitError):
            export_bundle(self.ws, self.root / "sample.wk", ["b"], "", self.phrase)
        with self.assertRaises(KitError):
            export_bundle(self.ws, self.home / "other.wk", ["none"], "", self.phrase)
        self.assertFalse((self.dst.state / "memory/a.md").exists())

    def test_reject_outdated_plan_and_private_case_before_export(self):
        preview = export_bundle(self.ws, self.file, ["b"], "pick")
        jobs.note(self.ws, "pick", "decision", "A new fact")
        with self.assertRaises(KitError):
            export_bundle(self.ws, self.file, ["b"], "pick", self.phrase, apply=preview["plan"])
        terms = self.home / "terms.txt"
        terms.write_text("a new fact", encoding="utf8")
        with patch.dict(os.environ, WORKKIT_PRIVATE_TERMS=str(terms)), self.assertRaises(KitError):
            export_bundle(self.ws, self.file, ["b"], "pick", self.phrase)
        self.assertFalse(self.file.exists())
