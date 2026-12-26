#!/usr/bin/env python3
"""Fail-closed helper for a public release. It prints categories, not values."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workkit.privacy import audit
from workkit.project import git_call


# Only this repository's release helper knows these reviewed exports. Keep old
# digests when refreshing a GIF, since the history scan visits earlier revisions.
REVIEWED = {
    "assets/orchard.gif": {"93f42864cdc0bdddb79799b36fddb3e522b281a19182ddfdc0e20510359c4792"},
    "assets/orchard.zh-CN.gif": {"2cd0c8cbcfedd8341024faf078b74b3d64789222255affd25fba2dd2efa8156c"},
}


def classify_media(root, report):
    """Check the staged or historical object itself, never a working-tree substitute."""
    remaining, reviewed = [], []
    for finding in report["findings"]:
        name = finding["file"]
        if finding["kind"] == "binary" and name in REVIEWED:
            revision = finding["revision"]
            prefix = "" if revision == "index" else revision
            blob = git_call(root, "cat-file", "blob", f"{prefix}:{name}").stdout
            if hashlib.sha256(blob).hexdigest() in REVIEWED[name]:
                reviewed.append(name)
                continue
        remaining.append(finding)
    return {**report, "ok": not remaining, "findings": remaining, "reviewed_media": reviewed}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--terms", type=Path)
    args = parser.parse_args()
    terms = args.terms.read_text(encoding="utf-8").splitlines() if args.terms else ()
    report = audit(Path.cwd(), history=args.history, staged=args.staged, terms=terms)
    if Path.cwd().resolve() == ROOT:
        report = classify_media(ROOT, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
