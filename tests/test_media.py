"""Keep the illustrated walkthrough anchored to the real CLI and local assets."""
import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from xml.etree import ElementTree as ET

from scripts import audit_public, render_demo
from tests.support import Project
from workkit.privacy import audit

ROOT = Path(__file__).resolve().parents[1]


class MediaAuditTests(Project):
    def test_only_exact_reviewed_bytes_at_their_original_paths_qualify(self):
        rel = "assets/orchard.gif"
        dest = self.root / rel
        dest.parent.mkdir()
        dest.write_bytes((ROOT / rel).read_bytes())
        self.git("add", "--", rel)
        strict = audit(self.root, staged=True)
        self.assertFalse(strict["ok"])
        reviewed = audit_public.classify_media(self.root, strict)
        self.assertTrue(reviewed["ok"])
        self.assertEqual([rel], reviewed["reviewed_media"])
        self.git("commit", "-qm", "record approved bytes")
        dest.write_bytes(dest.read_bytes() + b"modified")
        self.git("add", "--", rel)
        self.git("commit", "-qm", "change the animation")
        result = audit_public.classify_media(self.root, audit(self.root, history=True))
        self.assertFalse(result["ok"])
        self.assertEqual(["binary"], [f["kind"] for f in result["findings"]])
        self.assertEqual([rel], result["reviewed_media"])

    def test_unknown_media_and_other_findings_still_block_publication(self):
        file = self.root / "other.gif"
        file.write_bytes((ROOT / "assets/orchard.gif").read_bytes())
        self.git("add", "--", file.name)
        check = audit_public.classify_media(self.root, audit(self.root, staged=True, terms=["other.gif"]))
        self.assertEqual({"local-term", "binary"}, {item["kind"] for item in check["findings"]})
        self.assertEqual([], check["reviewed_media"])
        self.assertFalse(check["ok"])


class DemoTests(unittest.TestCase):
    def test_capture_replays_a_real_check_failure_and_recovery_without_pillow(self):
        with redirect_stdout(io.StringIO()):
            scenes = render_demo.capture("zh-CN")
        self.assertEqual(8, len(scenes))
        self.assertIn("## 决策", scenes[1].lines)
        self.assertTrue(all(scene.command.startswith("workkit ") for scene in scenes))
        self.assertNotIn(str(ROOT), str(scenes))
        self.assertNotIn(str(Path.home()), str(scenes))
        self.assertNotEqual(scenes[2].revision, scenes[3].revision)
        self.assertNotEqual(scenes[3].revision, scenes[4].revision)
        self.assertEqual(scenes[4].revision, scenes[5].revision)
        results = [json.loads("\n".join(s.lines)) for s in scenes[2:]]
        self.assertEqual([False, True], [r["accepted"] for r in results[:2]])
        self.assertEqual([False, True], [r["ready"] for r in results[2:4]])
        self.assertEqual(["fruit-v1", "fruit-v2"], results[4]["redirect_chain"])
        self.assertEqual({"open": 0, "closed": 1, "checks": 3, "accepted": 2}, results[5])

    def test_localized_media_and_transcript(self):
        for suffix in ("", ".zh-CN"):
            with self.subTest(language=suffix or "en"):
                home = (ROOT / f"README{suffix}.md").read_text(encoding="utf-8")
                gif = f"assets/orchard{suffix}.gif"
                diagram = f"assets/architecture{suffix}.svg"
                self.assertIn(f"]({gif})", home)
                self.assertIn(f"]({diagram})", home)
                self.assertIn("<details>", home)
                self.assertIn("fruit-v1", home)
                self.assertIn("fruit-v2", home)
                detail = (ROOT / f"docs/architecture{suffix}.md").read_text(encoding="utf-8")
                self.assertIn(f"](../{diagram})", detail)
                data = (ROOT / gif).read_bytes()
                self.assertEqual(data[:6], b"GIF89a")
                self.assertLess(len(data), 1024 * 1024)
                self.assertGreaterEqual(int.from_bytes(data[6:8], "little"), 1000)
                self.assertIn(b"NETSCAPE2.0", data)
                self.assertGreaterEqual(data.count(b"\x21\xf9\x04"), 16)
                drawing = ET.parse(ROOT / diagram).getroot()
                self.assertTrue(drawing.findtext("{*}title"))
                self.assertTrue(drawing.findtext("{*}desc"))
                for element in drawing.iter():
                    self.assertNotIn(element.tag.split("}")[-1], ("script", "image", "foreignObject"))
                    self.assertFalse(any("href" in k or k.startswith("on") for k in element.attrib))
                body = " ".join(drawing.itertext())
                for item in ("workkit.toml", "state.sqlite", "index.sqlite", "git", "guides", "gate"):
                    self.assertIn(item, body)
