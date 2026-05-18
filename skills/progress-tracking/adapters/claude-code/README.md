# Claude Code adapter

Captures key tool calls automatically via a `PostToolUse` hook — **zero model tokens**,
because the hook runs as a shell command outside the model's context.

## Install (recommended)

```bash
bin/progress install-claude-hook                     # → ~/.claude/settings.json
bin/progress install-claude-hook --settings .claude/settings.json   # project-scoped
```

This backs up the existing `settings.json` to `settings.json.bak`, merges the hook,
and is idempotent (re-running replaces the old entry). Start a new Claude Code
session for it to take effect.

## What gets captured

The `matcher` only fires for tools that are real progress nodes:

| Tool                | Event        |
|---------------------|--------------|
| `Edit` / `MultiEdit`| code change  |
| `Write`             | code change  |
| `Bash`              | command run  |
| `WebFetch`          | link fetched |
| `mcp__*`            | MCP call + any URLs in the result |

`Read` / `Grep` / `Glob` / `LS` never match → no overhead, no noise.

## Design notes

- The hook is **fire-and-forget**: it prints nothing and always exits 0, so it can
  never disrupt or feed tokens back into the agent.
- Raw payloads (whole files, big MCP JSON, full stdout) are distilled to a one-line
  title + minimal refs by `progress_kit/distill.py` before being stored.

## Uninstall

```bash
bin/progress uninstall-claude-hook
```
