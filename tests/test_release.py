"""Guard against false positives when following the quick start on a fresh clone."""
from pathlib import Path
from unittest.mock import patch

from tests.support import Project
from workkit.memory import Memory
from workkit.privacy import audit
from workkit.project import KitError, Workspace


class ReleaseTests(Project):
    def setUp(self):
        super().setUp()
        self.notes = Memory(Workspace.init(self.root).state / "memory")

    def test_active_body_matches_the_current_summary_in_both_languages(self):
        self.notes.store("old-plan", "原有计划", "旧版采用文本", layer="M3")
        self.notes.store("mid-plan", "过渡计划", "过渡数据", layer="M3", supersedes="old-plan")
        self.notes.store("current-plan", "当前计划", "用本地索引定位苹果", layer="M3", supersedes="mid-plan")
        found = self.notes.search("old-plan")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["body"], "用本地索引定位苹果")
        self.assertEqual(found[0]["redirect_chain"], ["old-plan", "mid-plan", "current-plan"])
        self.assertEqual(self.notes.search("苹果")[0]["slug"], "current-plan")
        self.assertEqual(self.notes.search("old-plan", history=True)[0]["body"], "旧版采用文本")
        self.assertEqual(len(self.notes.search("plan")), 1)
        self.assertEqual(self.notes.search("old-plan", limit=1)[0]["status"], "active")

    def test_unknown_or_conflicting_successors_cannot_poison_active_notes(self):
        self.notes.store("seed", "Seed", "original")
        self.notes.store("fresh", "More", "new", supersedes="seed")
        for key in ("seed", "missing", "third"):
            with self.assertRaises(KitError):
                self.notes.store("third", "Third", "third", supersedes=key)
        self.assertFalse((self.notes.root / "third.md").exists())
        with self.assertRaises(KitError):
            self.notes.store("fresh", "Rewrite", "destroy evidence")
        self.assertEqual(self.notes.read("seed")["body"], "original")

    def test_manual_conflicts_and_cycles(self):
        a = self.notes.store("red", "Red", "original")
        self.notes.store("green", "Green", "new", supersedes=a["slug"])
        bad = self.notes.root / "blue.md"
        bad.write_text("---\nsupersedes: [red]\n---\nambiguous\n", encoding="utf8")
        with self.assertRaises(KitError):
            self.notes.search("red")
        bad.write_text("---\nsupersedes: [green]\n---\nafter\n", encoding="utf8")
        red = self.notes.root / "red.md"
        red.write_text("---\nsupersedes: [blue]\n---\noriginal\n", encoding="utf8")
        with self.assertRaises(KitError):
            self.notes.search("red")

    def test_no_empty_or_credential_shaped_notes(self):
        for body in ("", " ", "pass" + "word=sample-value"):
            with self.assertRaises(KitError):
                self.notes.store("bad", "invalid", body)
        with self.assertRaises(KitError):
            self.notes.store("bad", "broken\nstatus: retired", "text")
        (self.notes.root / "empty.md").write_text("", encoding="utf-8")
        with self.assertRaises(KitError):
            self.notes.reindex()

    def test_fail_closed_on_incomplete_or_unknown_history(self):
        with self.assertRaises(KitError):
            audit(self.root, ref="a" * 40)
        target = self.home / "shallow"
        self.git("clone", "-q", "--depth", "1", self.root.as_uri(), str(target))
        with self.assertRaises(KitError):
            audit(target, history=True)

    def test_note_root_cannot_be_a_link(self):
        with patch("workkit.memory.linked", return_value=True), self.assertRaises(KitError):
            Memory(Path(self.notes.root))
