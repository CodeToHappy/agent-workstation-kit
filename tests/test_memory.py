import unittest

from tests.support import Project
from workkit.memory import Memory
from workkit.project import KitError, Workspace


class MemoryTests(Project):
    def setUp(self):
        super().setUp()
        self.mem = Memory(Workspace.init(self.root).state / "memory")

    def test_store_search_and_successor_redirect(self):
        self.mem.store("old-plan", "Old plan", "Use a local file.", layer="M3")
        self.mem.store("new-plan", "Current plan", "Use a SQLite index.", layer="M3", supersedes="old-plan")
        self.assertEqual(self.mem.search("old-plan")[0]["slug"], "new-plan")
        old = self.mem.read("old-plan")
        self.assertEqual(old["current"], "new-plan")
        self.assertEqual(old["redirect_chain"], ["old-plan", "new-plan"])
        self.assertEqual(old["body"], "Use a local file.")

    def test_history_keeps_old_note_and_reindex_is_idempotent(self):
        self.mem.store("note", "Note", "Evidence", layer="M4")
        self.assertEqual(self.mem.reindex(), 1)
        self.assertEqual(self.mem.reindex(), 1)
        self.assertEqual(self.mem.search("Evidence", history=True)[0]["slug"], "note")
        self.assertEqual(self.mem.read("note")["status"], "active")

    def test_refuse_cycles_missing_successors_and_links(self):
        self.mem.store("a", "A", "one")
        self.mem.store("b", "B", "two", supersedes="a")
        (self.mem.root / "b.md").write_text((self.mem.root / "b.md").read_text().replace("supersedes: [a]", "superseded_by: a"), encoding="utf8")
        self.mem.reindex()
        with self.assertRaises(KitError):
            self.mem.search("a")
        linked = self.mem.root / "linked.md"
        try:
            linked.symlink_to(self.root, target_is_directory=False)
        except OSError:
            self.skipTest("No symlink permission")
        with self.assertRaises(KitError):
            self.mem.store("linked", "Linked", "no")

    def test_limits_and_invalid_frontmatter(self):
        with self.assertRaises(KitError):
            self.mem.search("")
        with self.assertRaises(KitError):
            self.mem.store("../escape", "x", "body")
        (self.mem.root / "broken.md").write_text("---\nname: broken\nbody", encoding="utf8")
        with self.assertRaises(KitError):
            self.mem.reindex()


if __name__ == "__main__":
    unittest.main()
