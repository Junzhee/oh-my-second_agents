"""Distill raw agent hook events into compact progress events. Stdlib only.

This is the de-noising layer: it runs in a shell process (the hook), never in the
model's context, so it costs zero model tokens. Raw tool payloads (whole files,
big MCP JSON, full stdout) are reduced to a one-line title + minimal refs.
"""
import json
import re

_URL_RE = re.compile(r'https?://[^\s"\'<>)\]}]+')


def _short(path, n=52):
    if not path:
        return "?"
    base = str(path).rstrip("/").rsplit("/", 1)[-1]
    return base if len(base) <= n else base[:n] + "…"


def _oneline(s, n=100):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[:n] + "…"


def _nlines(s):
    s = s or ""
    return (s.count("\n") + 1) if s else 0


def _extract_urls(obj, cap=8):
    try:
        text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    except (TypeError, ValueError):
        text = str(obj)
    seen = []
    for m in _URL_RE.findall(text or ""):
        u = m.rstrip(".,;'\"")
        if u not in seen:
            seen.append(u)
        if len(seen) >= cap:
            break
    return seen


def _as_dict(obj):
    return obj if isinstance(obj, dict) else {}


def _tool_input_command(tin):
    """Return the command-like payload used by Bash/apply_patch hooks."""
    if isinstance(tin, dict):
        return str(tin.get("command") or tin.get("cmd") or "")
    return str(tin or "")


def _extract_patch_refs(command, cap=8):
    refs = []
    for line in str(command or "").splitlines():
        m = re.match(r"\*\*\* (?:Add|Update|Delete) File: (.+)", line.strip())
        if not m:
            continue
        ref = m.group(1).strip()
        if ref and ref not in refs:
            refs.append(ref)
        if len(refs) >= cap:
            break
    return refs


def _exit_code(tool_response):
    if not isinstance(tool_response, dict):
        return None
    for key in ("exit_code", "exitCode", "returncode", "return_code", "status"):
        val = tool_response.get(key)
        if isinstance(val, int):
            return val
        if isinstance(val, str) and val.lstrip("-").isdigit():
            return int(val)
    return None


def distill_claude_hook(payload, agent="claude-code"):
    """Map a Claude Code PostToolUse hook payload to a compact event dict.

    Returns ``None`` for tools that are not key progress nodes (those get dropped).
    """
    if not isinstance(payload, dict):
        return None
    evt_name = payload.get("hook_event_name")
    if evt_name not in (None, "PostToolUse"):
        return None

    tool = payload.get("tool_name") or ""
    tin = payload.get("tool_input") or {}
    tresp = payload.get("tool_response")
    meta = {"tool": tool}
    sid = payload.get("session_id")
    if sid:
        meta["session"] = str(sid)[:8]
    base = {"agent": agent, "meta": meta}

    if tool in ("Edit", "MultiEdit"):
        fp = tin.get("file_path", "?")
        if tool == "MultiEdit":
            n = len(tin.get("edits", []) or [])
            title = f"Edit {_short(fp)} ({n} hunks)"
        else:
            added = _nlines(tin.get("new_string", ""))
            removed = _nlines(tin.get("old_string", ""))
            title = f"Edit {_short(fp)} (+{added}/-{removed})"
        return dict(base, type="code_edit", level="key", title=title, refs=[fp])

    if tool == "Write":
        fp = tin.get("file_path", "?")
        title = f"Write {_short(fp)} ({_nlines(tin.get('content', ''))} lines)"
        return dict(base, type="code_edit", level="key", title=title, refs=[fp])

    if tool == "Bash":
        cmd = (tin.get("command") or "").strip()
        desc = tin.get("description") or ""
        title = f"$ {_oneline(cmd)}"
        detail = cmd if (len(cmd) > 100 or "\n" in cmd) else ""
        if desc:
            detail = (desc + "\n" + detail).strip()
        return dict(base, type="command", level="key", title=title, detail=detail)

    if tool == "WebFetch":
        url = tin.get("url", "")
        return dict(base, type="link", level="key",
                    title=f"WebFetch {_short(url, 70)}",
                    refs=[url] if url else [])

    if tool.startswith("mcp__"):
        name = tool[len("mcp__"):]
        urls = _extract_urls(tresp)
        title = f"MCP {name}"
        if urls:
            title += f" -> {len(urls)} link(s)"
        return dict(base, type="mcp", level="key", title=title, refs=urls)

    # Read / Grep / Glob / LS / etc. — not key nodes, drop.
    return None


def distill_codex_hook(payload, agent="codex"):
    """Map a Codex hook payload to a compact event dict.

    Codex command hooks receive one JSON object on stdin. This distiller is
    intentionally lossy: it records the useful shape of the event without
    storing raw stdout, diffs, prompts, or large MCP payloads.
    """
    if not isinstance(payload, dict):
        return None

    evt_name = payload.get("hook_event_name") or ""
    if evt_name != "PostToolUse":
        return None

    tool = payload.get("tool_name") or ""
    tin = _as_dict(payload.get("tool_input"))
    tresp = payload.get("tool_response")
    meta = {"tool": tool, "event": evt_name}
    sid = payload.get("session_id")
    tid = payload.get("turn_id")
    if sid:
        meta["session"] = str(sid)[:8]
    if tid:
        meta["turn"] = str(tid)[:8]
    base = {"agent": agent, "meta": meta}

    if tool == "Bash":
        cmd = _tool_input_command(tin).strip()
        title = f"$ {_oneline(cmd)}"
        code = _exit_code(tresp)
        if code not in (None, 0):
            title += f" (exit {code})"
            base["level"] = "milestone"
        detail = cmd if (len(cmd) > 100 or "\n" in cmd) else ""
        return dict(base, type="command", level=base.get("level", "key"),
                    title=title, detail=detail)

    if tool == "apply_patch":
        patch = _tool_input_command(tin)
        refs = _extract_patch_refs(patch)
        if refs:
            shown = ", ".join(_short(r) for r in refs[:3])
            if len(refs) > 3:
                shown += f" +{len(refs) - 3} more"
            title = f"Patch {shown}"
        else:
            title = "Patch applied"
        return dict(base, type="code_edit", level="key", title=title, refs=refs)

    if tool.startswith("mcp__"):
        name = tool[len("mcp__"):]
        urls = _extract_urls(tresp)
        title = f"MCP {name}"
        if urls:
            title += f" -> {len(urls)} link(s)"
        return dict(base, type="mcp", level="key", title=title, refs=urls)

    # Codex may expose older edit-style names through aliases or other clients.
    if tool in ("Edit", "MultiEdit", "Write"):
        return distill_claude_hook(payload, agent=agent)

    return None
