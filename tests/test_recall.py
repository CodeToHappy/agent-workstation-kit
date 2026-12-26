"""Memory lifecycle and relevance checks on synthetic data only."""
import os
from unittest.mock import patch

from tests.support import Project
from workkit.memory import Memory
from workkit.project import KitError, Workspace


class RecallTests(Project):
    def setUp(self):
        super().setUp()
        self.ws = Workspace.init(self.root)
        self.mem = Memory(self.ws.state / "memory")
        self.enterContext(patch.dict(os.environ, {"WORKKIT_MODEL_DIR": ""}))

    def test_file_path_and_stale_dependency(self):
        self.mem.store("base", "Orchard stock", "Count fruit")
        self.mem.store("rule", "Validate counts", "Check every count", layer="M2",
                       touches="src/basket.py", depends_on="base", verified_at="2025-02-01")
        self.assertEqual(self.mem.search("", path="src/basket.py")[0]["slug"], "rule")
        self.assertEqual([], self.mem.search("", path="tests/basket.py"))
        self.mem.store("change", "Stock v2", "New limits", supersedes="base")
        self.assertIn("base", " ".join(self.mem.read("rule")["review"]))
        self.assertIn("rule", self.mem.review()["needs_review"])

    def test_path_scope_and_metadata(self):
        for kwargs in ({"touches": "../a"}, {"touches": "x\nkey: a"}, {"stale_after": "bad"},
                       {"depends_on": "gone"}, {"verified_at": "2099-01-01"}):
            with self.subTest(kwargs=kwargs), self.assertRaises(KitError):
                self.mem.store("wrong", "Task", "demo", **kwargs)
        self.mem.store("stale", "Old limit", "Keep under 10", stale_after="2000-01-01")
        self.assertIn("expired", self.mem.search("stale")[0]["review"])

    def test_group_promote_and_feedback(self):
        for key in ["one", "two", "three"]:
            self.mem.store(key, "Negative count " + key, "Check pears", layer="M4", touches="basket.py")
        self.assertEqual(1, len(self.mem.review()["candidates"]))
        details = dict(incidents="one,two,three", rule="Check negative quantities", slug="validate")
        plan = self.mem.promote(**details)
        self.assertFalse(plan["applied"])
        with self.assertRaises(KitError):
            self.mem.promote(**details, apply="mismatch")
        self.mem.feedback("one", False)
        self.assertEqual(-1, self.mem.read("one")["feedback"])
        self.mem.promote(**details, apply=plan["plan"])
        self.assertEqual("M2", self.mem.read("validate")["layer"])
        self.assertEqual({}, self.mem.review()["candidates"])
        self.assertEqual("validate", self.mem.search("", path="basket.py")[0]["slug"])
        self.assertEqual("M4", self.mem.read("one")["layer"])

    def test_conflict_after_preview_is_not_applied(self):
        for key in ("a", "b"):
            self.mem.store(key, "Storage", "example", layer="M4", touches="db.py")
        plan = self.mem.promote("rule", "Reject empty data", "a,b")
        source = self.mem.root / "b.md"
        source.write_text(source.read_text(encoding="utf8") + "changed", encoding="utf8")
        with self.assertRaises(KitError):
            self.mem.promote("rule", "Reject empty data", "a,b", apply=plan["plan"])
        with self.assertRaises(KitError):
            self.mem.promote("bad", "Another", "a,a")

    def test_correction_keeps_evidence_and_flags_derived_work(self):
        self.mem.store("policy", "Fruit policy", "Maximum 2", layer="M2", touches="basket.py")
        self.mem.store("faq", "Fruit FAQ", "Uses the current rule", layer="M3", depends_on="policy")
        self.mem.store("case", "Wrong limit", "Observed 2", layer="M4")
        original = (self.mem.root / "policy.md").read_bytes()
        before = self.mem.correct("policy", "limit", "Maximum 3")
        self.assertEqual(["faq"], before["recheck"])
        self.assertFalse((self.mem.root / "limit.md").exists())
        with self.assertRaises(KitError):
            self.mem.correct("policy", "other", "Maximum 4", apply=before["plan"])
        with self.assertRaises(KitError):
            self.mem.correct("case", "other", "Never replace evidence")
        self.mem.correct("policy", "limit", "Maximum 3", apply=before["plan"])
        self.assertEqual("Maximum 3", self.mem.search("policy")[0]["body"])
        self.assertEqual("Maximum 3", self.mem.search("", path="basket.py")[0]["body"])
        self.assertIn("faq", self.mem.review()["needs_review"])
        self.assertEqual(original, (self.mem.root / "policy.md").read_bytes())

    def test_changed_evidence_and_negative_replay_block_promotion(self):
        for slug in ["first", "second"]:
            self.mem.store(slug, "Invalid basket", "Test", layer="M4", touches="src/*.py")
        with self.assertRaises(KitError):
            self.mem.promote("rule", "Test negatives", "first,second", exclude="src/unrelated.py")
        args = ("rule", "Test negatives", "first,second")
        preview = self.mem.promote(*args, exclude="tests/test.py")
        self.assertEqual(["tests/test.py"], preview["excluded_paths"])
        self.mem.promote(*args, exclude="tests/test.py", apply=preview["plan"])
        self.mem.store("third", "Fixed input", "Test", layer="M4", supersedes="first")
        self.assertIn("rule", self.mem.review()["needs_review"])

    def test_prior_catalog_upgrades_without_rewriting_markdown(self):
        import sqlite3
        self.mem.store("legacy", "Old note", "history", layer="M2")
        previous = (self.mem.root / "legacy.md").read_bytes()
        db = sqlite3.connect(self.mem.index)
        try:
            db.executescript("DROP TABLE details; DROP TABLE feedback; DROP TABLE embeddings;"
                             "UPDATE version SET digest='older-format';")
        finally:
            db.close()
        self.assertEqual("legacy", self.mem.search("history")[0]["slug"])
        self.assertEqual(previous, (self.mem.root / "legacy.md").read_bytes())

    def test_semantic_candidates_are_ranked_and_cached(self):
        class Model:
            key = "fixture"
            calls = 0

            def encode(self, texts):
                self.calls += 1
                return [[1., 0.] if "total" in t or "sum" in t else [0., 1.] for t in texts]

        model = Model()
        self.mem.store("add", "sum", "use integers")
        self.mem.store("cost", "price", "use decimals")
        with patch("workkit.recall.encoder", return_value=model):
            self.assertEqual("add", self.mem.search("total")[0]["slug"])
            self.assertEqual("add", self.mem.search("total")[0]["slug"])
        self.assertEqual(3, model.calls)

    def test_no_model_and_old_ids_still_work(self):
        self.mem.store("limit-v1", "旧限制", "负数", layer="M3")
        self.mem.store("limit-v2", "新限制", "检查输入", supersedes="limit-v1")
        with patch.dict(os.environ, {"WORKKIT_MODEL_DIR": str(self.home / "absent")}):
            self.assertEqual("limit-v2", self.mem.search("现在用limit-v1吗")[0]["slug"])
            self.assertEqual([], self.mem.search("pineapple"))
