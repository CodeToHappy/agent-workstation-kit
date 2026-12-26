# Contributing

**English** · [简体中文](CONTRIBUTING.zh-CN.md)

[Home](README.md) · [Tests](docs/testing.md) · [Security](SECURITY.md)

1. Start with a small reproducible case in a temporary Git repository.
2. Add a regression test, then change the smallest relevant module. Keep network and provider dependencies optional.
3. Update both language versions of the affected page. The switch should take readers to the same topic.
4. Run the [verification commands](docs/testing.md) and review `git diff --check`.
5. Explain the behavior change, test evidence and trust boundaries in your pull request.

Use fictional names and example addresses in fixtures. Never attach a real task ledger or account configuration. For an issue involving private data, follow [the private reporting instructions](SECURITY.md).
