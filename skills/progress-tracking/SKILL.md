---
name: progress-tracking
description: Report key task milestones to the live progress dashboard. Use when starting a task, making a major decision, configuring an experiment, hitting a milestone, finishing, or encountering a blocker. Routine edits/commands/MCP calls are captured automatically — do NOT log those.
---

# Progress tracking

A localhost dashboard shows the user your task progress in real time. Most events
are captured automatically by a hook (code edits, shell commands, MCP calls) — you
do **not** report those. Your job is only the **semantic key points** a machine
cannot infer.

## The one command

```bash
progress run start "<task name>"     # once, when a task begins
progress milestone "<one line>"      # a key node was reached
progress log --type error --title "<blocker>"   # something is blocking you
progress run end                     # once, when the task is done
```

If a `progress` binary is not on PATH, use the absolute path to `bin/progress`.

## When to log — only these

- **Task start** → `progress run start "..."`
- **Major decision** taken (architecture, approach, tool choice)
- **Experiment / config set** (e.g. parameters chosen, and the one-line why)
- **Milestone reached** (a sub-goal done, a phase passed)
- **Blocker or error** that changes the plan
- **Task finished** → `progress run end`

## When NOT to log — never these

- Individual file edits, `Bash` commands, `Read`/`Grep` — the hook already has them.
- Routine intermediate steps with no decision in them.
- Anything you would not put in a one-line status update to a teammate.

## Rules

- **One line.** Terse. Present tense. No paragraphs.
- **Never paste tool output, diffs, or file contents** into a title or `--detail`.
- Aim for a handful of milestones per task, not dozens. This is the only layer
  that costs tokens — keep it cheap and high-signal.
- Use `--ref` for a file:line or URL when it helps the user jump to context.

## Examples

```bash
progress run start "add retry to funding-fee consumer"
progress milestone "Chose exponential backoff; max 5 retries to bound DLQ growth"
progress log --type experiment --title "Set base_delay=2s, factor=2 (covers Binance 1s rate window)"
progress milestone "Retry path passing; 12/12 integration tests green" --ref src/services/retry.py:88
progress log --type error --title "DLQ replay blocked: Kafka offset reset needed — pausing for input"
progress run end
```
