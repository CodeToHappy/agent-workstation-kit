# Contributing

Small, local and reviewable changes are preferred.

1. Run `python -B -m unittest discover -s tests -t .`.
2. Run `python -B scripts/audit_public.py --history`.
3. Check `git diff --check`.
4. Keep provider integrations optional and keep credentials out of the tree.
5. Add a disposable test for every new safety boundary.

The repository intentionally avoids automatic publication. A maintainer should review the full reachable history before pushing a release.
