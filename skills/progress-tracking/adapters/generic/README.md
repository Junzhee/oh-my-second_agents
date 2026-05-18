# Generic adapter (any agent, no hooks)

For agents with no plugin/hook system at all. Two layers still apply:

- **Layer 3 — explicit CLI.** Give the agent the `SKILL.md` instructions (as a
  system prompt preamble or equivalent). It calls `progress run start`,
  `progress milestone`, `progress log` at key nodes.
- **Layer 1 — filesystem watcher** (`progress watch`, planned). A background
  daemon that diffs the working tree and emits `code_edit` events with zero
  agent involvement and zero tokens.

Set `PROGRESS_AGENT=<name>` in the environment to tag events.

Everything funnels into the same `progress log` contract, so the dashboard and
event store are identical regardless of agent.
