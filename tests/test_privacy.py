import json
import unittest

from tests.support import Project
from workkit.privacy import audit, categories, clean_text
from workkit.project import KitError


class PrivacyTests(Project):
    def test_unpublished_words_and_credentials(self):
        fake = "pass" + "word=" + "sample-value"
        for data in (fake, "gh" + "p_" + "a" * 36, "Bearer " + "b" * 21,
                     "https://name" + ":value@example.org", "-----BEGIN " + "PRIVATE KEY-----"):
            self.assertIn("credential", categories(data))
            with self.assertRaises(KitError):
                clean_text(data)
        self.assertIn("private-address", categories(".".join(["192", "168", "9", "6"])))
        self.assertIn("machine-path", categories("/" + "home" + "/somebody/demo"))
        self.assertIn("private-email", categories("human" + "@sample.dev"))
        self.assertEqual(categories("Use reader@example.org"), set())
        self.assertIn("local-term", categories("private topic", ["PrivaTe"]))

    def test_deleted_material_is_checked_in_history(self):
        file = self.root / "notes.md"
        file.write_text("confidential acorn", encoding="utf-8")
        self.git("add", "notes.md")
        self.git("commit", "-qm", "draft")
        self.git("rm", "notes.md")
        self.git("commit", "-qm", "retract")
        self.assertTrue(audit(self.root, terms=["acorn"])["ok"])
        history = audit(self.root, history=True, terms=["acorn"])
        self.assertFalse(history["ok"])
        self.assertNotIn("acorn", json.dumps(history))
        self.assertEqual(history["commits"], 3)

    def test_staged_and_unsupported_files(self):
        (self.root / "file.bin").write_bytes(b"\x00bin")
        (self.root / ".env").write_text("example", encoding="utf-8")
        self.git("add", "--", "file.bin", ".env")
        report = audit(self.root, staged=True)
        self.assertEqual({"sensitive-file", "binary"}, {f["kind"] for f in report["findings"]})
        with self.assertRaises(KitError):
            audit(self.root, history=True, staged=True)

    def test_commit_metadata(self):
        self.git("commit", "--allow-empty", "-qm", "paper cone")
        self.assertFalse(audit(self.root, history=True, terms=["paper cone"])["ok"])


if __name__ == "__main__":
    unittest.main()
