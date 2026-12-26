# Extension points

## Model routing

Implement a provider adapter that accepts a structured route result:

\`\`\`json
{"tier":"deep","label":"reasoning","reason":"cross-component change","blocked":[],"review":[]}
\`\`\`

The kit does not call a model. A host application can map \`label\` to a local policy-approved model.

## Remote tasks

A remote executor should accept a task ID and an immutable input bundle. Store the remote job ID and output digest in the local \`runs\` table. Never pass a raw shell string from a chat message.

## Memory backends

A different search backend can implement the same operations: \`store\`, \`read\`, \`search\`, \`history\`, \`reindex\`. Keep Markdown as the inspectable source. Keep indexes disposable.
