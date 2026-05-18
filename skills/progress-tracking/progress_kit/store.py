"""Append-only event store for progress-kit. Stdlib only.

The single source of truth is one JSONL file (default ``~/.progress_kit/progress.jsonl``).
Every line is one event. ``run_id`` segments events into task rounds.
"""
import datetime
import json
import os
import pathlib
import threading

_LOCK = threading.Lock()
_MAX_DETAIL = 4000  # safety cap; distillation should keep events far smaller


def data_dir():
    d = os.environ.get("PROGRESS_DIR") or os.path.expanduser("~/.progress_kit")
    pathlib.Path(d).mkdir(parents=True, exist_ok=True)
    return d


def log_path():
    return os.path.join(data_dir(), "progress.jsonl")


def _current_run_file():
    return os.path.join(data_dir(), "current_run")


def new_run_id(name=None):
    """Generate a fresh run id, optionally with a human-readable slug suffix."""
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    rid = "run_" + stamp
    if name:
        slug = "".join(c if c.isalnum() else "-" for c in str(name)).lower()
        slug = "-".join(p for p in slug.split("-") if p)
        if slug:
            rid = rid + "_" + slug[:40]
    return rid


def set_run_id(rid):
    with open(_current_run_file(), "w", encoding="utf-8") as f:
        f.write(rid)


def clear_run_id():
    try:
        os.remove(_current_run_file())
    except OSError:
        pass


def get_run_id():
    """Read-only: current run id, or 'default' if none. Never creates one."""
    env = os.environ.get("PROGRESS_RUN_ID")
    if env:
        return env
    p = _current_run_file()
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rid = f.read().strip()
            if rid:
                return rid
    return "default"


def _ensure_run_id():
    """Write-side: lazily create a dated run id if none exists yet."""
    env = os.environ.get("PROGRESS_RUN_ID")
    if env:
        return env
    p = _current_run_file()
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            rid = f.read().strip()
            if rid:
                return rid
    rid = new_run_id()
    set_run_id(rid)
    return rid


def append_event(event):
    """Normalize and append one event. Returns the stored event dict."""
    detail = str(event.get("detail") or "")
    if len(detail) > _MAX_DETAIL:
        detail = detail[:_MAX_DETAIL] + " …(truncated)"
    ev = {
        "ts": datetime.datetime.now().isoformat(timespec="milliseconds"),
        "run_id": event.get("run_id") or _ensure_run_id(),
        "agent": event.get("agent") or os.environ.get("PROGRESS_AGENT") or "unknown",
        "type": event.get("type") or "note",
        "level": event.get("level") or "key",
        "title": str(event.get("title") or "").strip() or "(no title)",
        "detail": detail,
        "refs": [str(r) for r in (event.get("refs") or []) if r],
        "meta": event.get("meta") or {},
    }
    line = json.dumps(ev, ensure_ascii=False)
    with _LOCK:
        with open(log_path(), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return ev


def read_events(run_id=None, limit=None):
    """Read events in chronological order. Optionally filter by run / tail to limit."""
    p = log_path()
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except (ValueError, TypeError):
                continue
            if run_id and ev.get("run_id") != run_id:
                continue
            out.append(ev)
    if limit and len(out) > limit:
        out = out[-limit:]
    return out
