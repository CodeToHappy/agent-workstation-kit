#!/usr/bin/env python3
"""Fail-closed helper for a public release. It prints categories, not values."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from workkit.privacy import audit


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--terms", type=Path)
    args = parser.parse_args()
    terms = args.terms.read_text(encoding="utf-8").splitlines() if args.terms else ()
    report = audit(Path.cwd(), history=args.history, staged=args.staged, terms=terms)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
