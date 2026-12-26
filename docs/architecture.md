# Architecture

## One local control plane

The kit uses a project-owned \`workkit.toml\` and a private \`.git/workkit/\` state directory.

\`\`\`mermaid
flowchart TD
    A["workkit.toml<br/>policy + routing"] --> B["guide projector"]
    A --> C["task manager"]
    A --> D["capability router"]
    B --> E["AGENTS.md / CLAUDE.md / GEMINI.md"]
    C --> F["linked worktree"]
    C --> G["SQLite evidence"]
    D --> C
    H["Markdown memory"] --> I["SQLite FTS index"]
    I --> J["memory search + successor path"]
    K["privacy audit"] --> L["staged files + Git history"]
\`\`\`

## Projected guidance

Generated sections have a content hash. Human text outside the section is preserved. A changed generated section stops the update rather than overwriting a review.

The same policy can produce files for Codex, Claude Code, Gemini, Cursor and Copilot. The project remains the source of truth. Each target may add local text outside the generated block.

## Task lifecycle

\`\`\`text
start -> linked worktree -> note decisions -> run argv check
     -> receipt for (head, base) -> optional review -> archive
\`\`\`

The check runner never invokes a shell. It receives an argument vector, removes inherited Git override variables, discards output by default, and records the return code and duration. A receipt becomes stale when either commit moves, the worktree becomes dirty, a policy path is touched, or a later check fails.

## Memory lifecycle

\`\`\`text
old note --supersedes--> current note
      |                       |
 history remains          default search target
\`\`\`

The old body is preserved. A query that names the old slug follows a single successor chain. Missing, ambiguous and cyclic chains fail closed. \`history\` is an explicit choice.

## Trust boundaries

- project files are untrusted input
- generated instructions are data, not executable commands
- the task runner is a local operator tool, not a remote job queue
- the memory index is derived state and can be rebuilt
- public scanning happens before each commit in the examples
