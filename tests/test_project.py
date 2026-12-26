import unittest
from unittest.mock import patch

from tests.support import Project
from workkit.project import Workspace, KitError, project_guides, route


class WorkspaceTests(Project):
    def test_init_and_idempotent_previews(self):
        with self.assertRaises(KitError):
            Workspace(self.root)
        ws = Workspace.init(self.root)
        self.assertTrue(ws.state.is_relative_to(self.root / ".git"))
        self.assertFalse((self.root / "AGENTS.md").exists())
        self.assertEqual(len(project_guides(ws)), 5)
        items = project_guides(ws, apply=True)
        self.assertEqual(len(items), 5)
        self.assertEqual(project_guides(ws, apply=True), [])
        self.assertNotIn("state.sqlite", self.git("status", "--porcelain"))
        self.assertEqual(Workspace.init(self.root).config, ws.config)

    def test_preserve_human_sections_and_reject_modified_block(self):
        ws = Workspace.init(self.root)
        guide = self.root / "AGENTS.md"
        guide.write_bytes(b"# My own guide\r\n")
        project_guides(ws, apply=True)
        original = guide.read_bytes()
        self.assertTrue(original.startswith(b"# My own guide\r\n"))
        self.assertIn(b"Work on", original)
        guide.write_bytes(original.replace(b"Work on", b"Review"))
        ws.config["instructions"] = ["Changed"]
        with self.assertRaises(KitError):
            project_guides(ws, apply=True)
        self.assertNotIn("Changed", (self.root / "CLAUDE.md").read_text(encoding="utf-8"))

    def test_newline_translation_does_not_invalidate_signatures(self):
        ws = Workspace.init(self.root)
        project_guides(ws, True)
        guide = self.root / "AGENTS.md"
        guide.write_bytes(guide.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(project_guides(ws), [])

    def test_policy_fails_early(self):
        Workspace.init(self.root)
        cfg = self.root / "workkit.toml"
        for bad in ("targets = ['../../file']", "version=0", "not TOML", "version=1"):
            cfg.write_text(bad, encoding="utf-8")
            with self.subTest(bad=bad), self.assertRaises(KitError):
                Workspace(self.root)
        with self.assertRaises(KitError):
            Workspace.init(self.home)

    def test_route_is_explainable(self):
        ws = Workspace.init(self.root)
        self.assertEqual(route(ws, "typo in docs", ["docs/intro.md"])["tier"], "quick")
        self.assertEqual(route(ws, "list results", [])["tier"], "standard")
        self.assertEqual(route(ws, "debug a deadlock", [])["tier"], "deep")
        self.assertEqual(route(ws, "更新说明", ["permissions/model.py"])["tier"], "review")
        self.assertEqual(route(ws, "修复并发冲突", [])["tier"], "deep")
        self.assertTrue(route(ws, "rotate", [".env"])["blocked"])
        with self.assertRaises(KitError):
            route(ws, "test", ["../nope"])

    def test_reject_symlinked_directory(self):
        ws = Workspace.init(self.root)
        try:
            (self.root / ".cursor").symlink_to(self.home, target_is_directory=True)
        except OSError:
            # Windows may require Developer Mode to create a real symlink.
            self.enterContext(patch("workkit.project.linked", side_effect=lambda p: p.name == ".cursor"))
        with self.assertRaises(KitError):
            project_guides(ws, apply=True)
        self.assertFalse((self.root / "AGENTS.md").exists())


if __name__ == "__main__":
    unittest.main()
