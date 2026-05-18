# progress-kit

Real-time, low-token task progress tracking for any AI agent (Claude Code, Codex,
others). A long-running task streams its **key nodes** — code changes, commands,
MCP links, decisions, experiment settings, milestones — to a localhost dashboard
the user can watch live.

**Stdlib only.** Needs nothing but `python3` (3.9+). No pip install, no venv.

## Core idea: capture happens *outside* the model

Two kinds of token waste, both avoided:

1. *The tracking itself costs context* → capture via **hooks / shell**, not by
   asking the agent to write reports. Hooks run as shell commands — **0 model tokens**.
2. *Raw tool output is noise* (whole files, big MCP JSON, full stdout) → **distill
   in fixed code** (`distill.py`) before storing. No model involved.

## Layered capture

```
Layer 1  FS/Git watcher daemon   ── any agent, 0 integration, 0 tokens   (planned)
Layer 2  Agent-native hook        ── per-agent adapter, 0 tokens          (Claude Code: done)
Layer 3  Explicit `progress` CLI  ── only token cost, kept terse by SKILL.md
              │  │  │
              ▼  ▼  ▼
        progress log   ←── one stable contract; adapters are just glue
              │
        distill.py  →  ~/.progress_kit/progress.jsonl  →  server (SSE)  →  browser
```

## Token ledger

| Stage                       | Runs in            | Costs main-agent tokens? |
|-----------------------------|--------------------|--------------------------|
| FS/git watcher              | background daemon  | no                       |
| Native hook                 | shell, at tool use | no (returns nothing)     |
| Distillation                | fixed code         | no                       |
| Explicit `progress milestone` | agent             | tiny (one terse line)    |
| Dashboard                   | browser / human    | no                       |

The progress log is **write-only** for agents — it never flows back into context.

## Quick start

```bash
./install.sh                          # chmod + print next steps
bin/progress serve                    # dashboard at http://127.0.0.1:8787
bin/progress install-claude-hook      # auto-capture for Claude Code (Layer 2)

# Layer 3 — the agent (or you) marks semantic key points:
bin/progress run start "my task"
bin/progress milestone "chose approach X because Y"
bin/progress log --type experiment --title "set lr=3e-4" --ref config.yaml:12
bin/progress run end
```

## CLI

| Command                     | Purpose                                            |
|-----------------------------|----------------------------------------------------|
| `serve [--host --port]`     | start the localhost dashboard (default :8787)      |
| `run start [name] / end / show` | manage task rounds                             |
| `milestone <text>`          | record a highlighted milestone                     |
| `log --type --title ...`    | record any event (`--ref` repeatable, `--detail -` reads stdin) |
| `note <text>`               | record a short note                                |
| `ingest-hook --agent ...`   | read an agent hook payload from stdin (adapters)   |
| `install-claude-hook` / `uninstall-claude-hook` | wire/unwire the Claude Code hook |

## Layout

```
bin/progress            CLI entrypoint (run from anywhere)
progress_kit/
  store.py              append-only JSONL event store
  distill.py            raw hook payload -> compact event
  server.py             HTTP + SSE dashboard server
  cli.py                command-line interface
  static/index.html     the dashboard (single file, no build)
adapters/
  claude-code/          PostToolUse hook (done)
  codex/  generic/      explicit-CLI fallback (planned: watcher, notify hook)
SKILL.md                tells an agent WHEN to log — drop in as a skill / AGENTS.md
```

## Config (environment variables)

| Variable          | Default                  | Meaning                       |
|-------------------|--------------------------|-------------------------------|
| `PROGRESS_DIR`    | `~/.progress_kit`        | data directory                |
| `PROGRESS_PORT`   | `8787`                   | dashboard port                |
| `PROGRESS_AGENT`  | `unknown`                | agent name tagged on events   |
| `PROGRESS_RUN_ID` | (lazy dated id)          | force a run id                |

## Status

MVP: Claude Code adapter + dashboard + CLI. Next: Layer 1 filesystem watcher,
Codex `notify` adapter, log rotation, an optional Haiku side-channel that
summarizes raw events into milestones.
