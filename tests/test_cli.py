import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.support import Project


class CliTests(Project):
    def run_cli(self, *args):
        env = dict(__import__("os").environ, PYTHONPATH=str(Path(__file__).parents[1]))
        result = subprocess.run([sys.executable, "-m", "workkit.cli", *args], cwd=self.root,
                                env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_json_commands_work_without_installing_a_console_script(self):
        self.run_cli("init")
        self.assertEqual(self.run_cli("route", "fix docs", "docs/readme.md")["tier"], "quick")
        self.run_cli("guides", "--apply")
        self.assertEqual(self.run_cli("guides"), [])
        self.run_cli("memory", "store", "old", "Old", "old facts", "--layer", "M3")
        self.run_cli("memory", "store", "new", "New", "new facts", "--layer", "M3", "--supersedes", "old")
        self.assertEqual(self.run_cli("memory", "search", "old") [0]["slug"], "new")
        self.assertEqual(self.run_cli("audit", "--history")["ok"], True)


if __name__ == "__main__":
    unittest.main()
