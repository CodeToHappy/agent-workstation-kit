import os
from html.parser import HTMLParser
from unittest.mock import patch

from tests.support import Project
from workkit import jobs
from workkit.board import doctor, report, write_board
from workkit.connect import install
from workkit.memory import Memory
from workkit.project import Workspace, KitError


class LocalPage(HTMLParser):
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "iframe", "link", "form", "img") or any(k.startswith("on") for k, v in attrs):
            raise AssertionError(tag)


class BoardTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)
        self.enterContext(patch.dict(os.environ, {"WORKKIT_MODEL_DIR": ""}))

    def test_offline_escape_and_fresh_counts(self):
        jobs.start(self.ws, "pears", "<script>demo</script>", "Ada")
        jobs.note(self.ws, "pears", "next", "Check pears <b>now</b>")
        Memory(self.ws.state / "memory").store("old", "Review price", "private context", stale_after="2001-03-01")
        page = report(self.ws, "en")
        LocalPage().feed(page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("&lt;b&gt;now&lt;/b&gt;", page)
        self.assertNotIn("private context", page)
        self.assertNotIn(str(self.root), page)
        self.assertIn("Review price", page)
        path = write_board(self.ws, "zh-CN")
        self.assertTrue(path.is_relative_to(self.ws.state))
        self.assertIn("待复核", path.read_text(encoding="utf-8"))
        self.assertNotIn("board.html", self.git("status", "--porcelain"))
        jobs.close(self.ws, "pears")
        self.assertNotIn("&lt;script&gt;", report(self.ws, "en"))

    def test_missing_worktree_and_client_drift(self):
        self.assertTrue(doctor(self.ws)["ok"])
        self.assertGreater(doctor(self.ws)["pending_files"], 0)
        install(self.ws, apply=True)
        self.assertEqual(0, doctor(self.ws)["pending_files"])
        dest = jobs.start(self.ws, "task", "Test", "Ada")["path"]
        self.git("worktree", "remove", dest)
        self.assertFalse(doctor(self.ws)["ok"])
        self.assertIn("Unavailable", report(self.ws, "en"))

    def test_no_overwrite_of_unmanaged_files(self):
        dest = self.ws.state / "board.html"
        dest.write_text("User file", encoding="utf-8")
        with self.assertRaises(KitError):
            write_board(self.ws, "en")
        self.assertEqual("User file", dest.read_text(encoding="utf-8"))
