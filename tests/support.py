import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="kit test ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.root = self.home / "orchard"
        self.root.mkdir()
        self.enterContext(patch.dict(os.environ, {
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": "file",
        }))
        self.git("init", "-q", "-b", "stable")
        self.git("config", "user.name", "Reader")
        self.git("config", "user.email", "reader@example.org")
        self.git("config", "core.autocrlf", "false")
        self.git("commit", "-qm", "start", "--allow-empty")

    def git(self, *args, cwd=None):
        return subprocess.check_output(["git", "-C", str(cwd or self.root), *args],
                                       text=True, encoding="utf-8").strip()
