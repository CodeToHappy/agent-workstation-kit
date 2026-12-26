# Threat model

**English** · [简体中文](threat-model.zh-CN.md)

[Home](../README.md) · [Publication checklist](privacy.md)

Workkit assumes a trusted operator, a trusted checkout and a single local user. A separate Git worktree isolates edits. Commands still inherit the user's operating-system permissions.

| Boundary | Failure | Control and remaining work |
| --- | --- | --- |
| Policy → agent | A malicious project asks for wider access | Inspect instructions and the generated diff. Keep client permission prompts enabled. |
| Filesystem → writer | An edited block or a link redirects an update | Reject modified blocks and linked targets. Avoid concurrent edits during projection. |
| Operator → check process | A test reads secrets or contacts the network | Pass a reviewed argument vector. Run untrusted code only in a separate restricted environment. |
| Task → review | An agent records its own approval | Require independent branch protection for shared projects. The local record only captures intent. |
| Notes → next agent | Obsolete or hostile text influences a decision | Resolve replacement IDs and verify sources. Treat all retrieved text as data. |
| Local state → public Git | Names, tokens or addresses appear in old commits | Keep private records outside tracked paths. Inspect source, metadata and history. |

## Operational limits

Client hooks check only supported structured edits. They cannot enforce a sandbox on shell commands, background jobs, arbitrary tool inputs or a client that ignores hooks. The MCP transport uses stdin and stdout. Any process you authorize to run that command can request project data. Checkpoint and board files are plaintext, and imported notes must be treated as untrusted data.

External model dispatch is opt-in and inherits a restricted set of environment variables. The selected executable can still read files, load its own settings or contact a remote service. File arguments are supplied by the operator and cannot prove which files a runner will touch. Encrypted transfer protects the bundle, not the destination account. Never reuse approval state across machines.

The test timeout applies to the immediate child. Child processes may spawn descendants. Check output is discarded, so run a failed command directly in the task checkout if you need logs. The ledger is mutable by its owner. It offers no authentication, immutable audit log or remote isolation. The kit installs no network listener, scheduled worker or Git hook.
