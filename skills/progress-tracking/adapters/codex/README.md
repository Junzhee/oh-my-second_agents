# Codex CLI adapter

Codex CLI supports both repo-local skills and lifecycle hooks.

## Skill loading

Expose this skill to Codex by linking or copying it into a Codex skill search
path. For a single repository:

```bash
mkdir -p .agents/skills
ln -s ../../.claude/skills/progress-tracking .agents/skills/progress-tracking
```

Restart Codex, then use `/skills` or mention `$progress-tracking`.

## Hook capture

Add a repo-local hook at `.codex/hooks.json`:

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Bash|apply_patch|Edit|Write|mcp__.*",
        "hooks": [
          {
            "type": "command",
            "command": "PROGRESS_AGENT=codex \"$(git rev-parse --show-toplevel)/.agents/skills/progress-tracking/bin/progress\" ingest-hook --agent codex",
            "timeout": 10,
            "statusMessage": "Recording progress"
          }
        ]
      }
    ]
  }
}
```

Codex will ask you to review/trust the repo-local hook with `/hooks`.

## Explicit milestones

Automatic hooks capture tool events. The agent should still call the CLI for
semantic task nodes:

```bash
PROGRESS_AGENT=codex .agents/skills/progress-tracking/bin/progress run start "task name"
PROGRESS_AGENT=codex .agents/skills/progress-tracking/bin/progress milestone "key decision"
PROGRESS_AGENT=codex .agents/skills/progress-tracking/bin/progress run end
```

Set `PROGRESS_AGENT=codex` in the environment so events are tagged correctly.

Status: explicit CLI and Codex `PostToolUse` hook ingestion work today. A
filesystem/git watcher daemon (`progress watch`) remains planned.
