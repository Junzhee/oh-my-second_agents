"""progress-kit command-line interface. Stdlib only.

Every capture layer (hooks, watchers, explicit agent calls) funnels through
this one CLI, so `progress log` is the stable contract; adapters are just glue.
"""
import argparse
import json
import os
import shutil
import sys

from . import store


def _root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _entry_is_progress(entry):
    if not isinstance(entry, dict):
        return False
    for h in entry.get("hooks", []) or []:
        cmd = str(h.get("command", "")) if isinstance(h, dict) else ""
        if "progress" in cmd and "ingest-hook" in cmd:
            return True
    return False


# --- commands ---------------------------------------------------------------

def cmd_serve(a):
    from . import server
    port = a.port or int(os.environ.get("PROGRESS_PORT", "8787"))
    server.serve(host=a.host, port=port)


def cmd_log(a):
    detail = sys.stdin.read() if a.detail == "-" else a.detail
    ev = store.append_event({
        "type": a.type, "title": a.title, "detail": detail or "",
        "refs": a.ref or [], "level": a.level, "agent": a.agent,
    })
    print(f"logged [{ev['run_id']}] {ev['type']}: {ev['title']}")


def cmd_milestone(a):
    ev = store.append_event({
        "type": "milestone", "level": "milestone",
        "title": " ".join(a.text), "detail": a.detail or "",
        "refs": a.ref or [], "agent": a.agent,
    })
    print(f"milestone [{ev['run_id']}] {ev['title']}")


def cmd_note(a):
    ev = store.append_event({
        "type": "note", "level": "key",
        "title": " ".join(a.text), "agent": a.agent,
    })
    print(f"note [{ev['run_id']}] {ev['title']}")


def cmd_run(a):
    if a.action == "start":
        rid = store.new_run_id(a.name)
        store.set_run_id(rid)
        store.append_event({
            "type": "milestone", "level": "milestone", "run_id": rid,
            "title": f"Task started: {a.name}" if a.name else "Task started",
            "agent": a.agent,
        })
        print(f"run started: {rid}")
    elif a.action == "end":
        store.append_event({
            "type": "milestone", "level": "milestone",
            "title": "Task finished", "agent": a.agent,
        })
        store.clear_run_id()
        print("run ended")
    else:
        print(store.get_run_id())


def cmd_ingest_hook(a):
    """Read an agent hook payload from stdin, distill, append. Never disrupts the agent."""
    try:
        raw = sys.stdin.read()
        if raw.strip():
            payload = json.loads(raw)
            if str(a.agent).startswith("codex"):
                from .distill import distill_codex_hook
                ev = distill_codex_hook(payload, agent=a.agent)
            else:
                from .distill import distill_claude_hook
                ev = distill_claude_hook(payload, agent=a.agent)
            if ev:
                store.append_event(ev)
    except Exception:
        pass  # fire-and-forget: a tracking failure must never break the agent
    sys.exit(0)


def cmd_install_claude_hook(a):
    path = a.settings or os.path.expanduser("~/.claude/settings.json")
    cmd = f"{os.path.join(_root(), 'bin', 'progress')} ingest-hook --agent claude-code"
    data = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            try:
                data = json.load(f)
            except ValueError:
                print(f"x {path} is not valid JSON — aborting, fix it first")
                return
        shutil.copy(path, path + ".bak")
    hooks = data.setdefault("hooks", {})
    ptu = [h for h in hooks.get("PostToolUse", []) if not _entry_is_progress(h)]
    ptu.append({
        "matcher": "Edit|MultiEdit|Write|Bash|WebFetch|mcp__.*",
        "hooks": [{"type": "command", "command": cmd}],
    })
    hooks["PostToolUse"] = ptu
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"ok  hook written -> {path}")
    print(f"    command: {cmd}")
    print("    start a new Claude Code session for it to take effect.")


def cmd_uninstall_claude_hook(a):
    path = a.settings or os.path.expanduser("~/.claude/settings.json")
    if not os.path.exists(path):
        print("nothing to do: settings.json not found")
        return
    with open(path, encoding="utf-8") as f:
        try:
            data = json.load(f)
        except ValueError:
            print(f"x {path} is not valid JSON")
            return
    hooks = data.get("hooks", {})
    ptu = hooks.get("PostToolUse", [])
    kept = [h for h in ptu if not _entry_is_progress(h)]
    if len(kept) == len(ptu):
        print("no progress hook found")
        return
    shutil.copy(path, path + ".bak")
    if kept:
        hooks["PostToolUse"] = kept
    else:
        hooks.pop("PostToolUse", None)
    if not hooks:
        data.pop("hooks", None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"ok  progress hook removed -> {path} (backup at {path}.bak)")


# --- parser ------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(prog="progress",
                                description="real-time, low-token task progress tracking")
    sub = p.add_subparsers(dest="cmd", required=True)
    agent_default = os.environ.get("PROGRESS_AGENT", "unknown")

    s = sub.add_parser("serve", help="start the localhost dashboard")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=None)
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("log", help="record a progress event")
    s.add_argument("--type", default="note",
                   help="code_edit|command|mcp|link|milestone|error|note")
    s.add_argument("--title", required=True)
    s.add_argument("--detail", default="", help="longer text, or '-' to read stdin")
    s.add_argument("--ref", action="append", help="file:line or URL (repeatable)")
    s.add_argument("--level", default="key", choices=["raw", "key", "milestone"])
    s.add_argument("--agent", default=agent_default)
    s.set_defaults(func=cmd_log)

    s = sub.add_parser("milestone", help="record a milestone (highlighted)")
    s.add_argument("text", nargs="+")
    s.add_argument("--detail", default="")
    s.add_argument("--ref", action="append")
    s.add_argument("--agent", default=agent_default)
    s.set_defaults(func=cmd_milestone)

    s = sub.add_parser("note", help="record a short note")
    s.add_argument("text", nargs="+")
    s.add_argument("--agent", default=agent_default)
    s.set_defaults(func=cmd_note)

    s = sub.add_parser("run", help="manage task rounds")
    s.add_argument("action", choices=["start", "end", "show"])
    s.add_argument("name", nargs="?")
    s.add_argument("--agent", default=agent_default)
    s.set_defaults(func=cmd_run)

    s = sub.add_parser("ingest-hook", help="read an agent hook payload from stdin (adapters)")
    s.add_argument("--agent", default="claude-code")
    s.set_defaults(func=cmd_ingest_hook)

    s = sub.add_parser("install-claude-hook", help="wire the hook into Claude Code settings.json")
    s.add_argument("--settings", default=None, help="path (default ~/.claude/settings.json)")
    s.set_defaults(func=cmd_install_claude_hook)

    s = sub.add_parser("uninstall-claude-hook", help="remove the Claude Code hook")
    s.add_argument("--settings", default=None)
    s.set_defaults(func=cmd_uninstall_claude_hook)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
