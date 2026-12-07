#!/usr/bin/env python3
"""Claude Code status line that also hands Claude's usage limits to Herdr.

Claude Code runs its status line command with a JSON description of the
session on stdin; for subscribers it carries `rate_limits` (five_hour and
seven_day: used_percentage, resets_at in Unix seconds). This script keeps the
latest of them in a small file that limits.py reads, and prints a short line
for Claude Code to show. No token, no network: Claude Code itself gives the
numbers, the same ones `/usage` shows.

Turn it on in ~/.claude/settings.json (see ACCESS.md):
  "statusLine": {"type": "command",
                 "command": "python3 ~/.config/herdr-app/mods/prodsovet/claude-statusline.py"}
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time

WINDOWS = {"five_hour": "5h", "seven_day": "7d"}


def cache_file():
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    return Path(base) / "herdr-prodsovet" / "claude-limits.json"


def limits(session):
    """The windows Claude Code reported, as {"five_hour": {...}, ...}; {} without any."""
    rate = session.get("rate_limits") if isinstance(session, dict) else None
    out = {}
    for key in WINDOWS:
        w = rate.get(key) if isinstance(rate, dict) else None
        used = w.get("used_percentage") if isinstance(w, dict) else None
        if isinstance(used, (int, float)) and not isinstance(used, bool):
            resets = w.get("resets_at")
            out[key] = {"used_percentage": float(used),
                        "resets_at": resets if isinstance(resets, (int, float)) and not isinstance(resets, bool) else None}
    return out


def save(windows, path=None, now=None):
    path = path or cache_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps({"at": time.time() if now is None else now, **windows})
    # Several Claude sessions may write at once: replace the file whole.
    fd, tmp = tempfile.mkstemp(prefix=".claude-limits-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def line(session, windows):
    model = session.get("model") if isinstance(session, dict) else None
    name = model.get("display_name") if isinstance(model, dict) else None
    parts = [name] if isinstance(name, str) and name else []
    parts += [f"{label} {round(windows[key]['used_percentage'])}%" for key, label in WINDOWS.items() if key in windows]
    return " · ".join(parts)


def main():
    try:
        session = json.load(sys.stdin)
    except ValueError:
        session = {}
    windows = limits(session)
    if windows:
        try:
            save(windows)
        except OSError:
            pass  # The status line still shows; Herdr keeps its last numbers.
    print(line(session, windows))


if __name__ == "__main__":
    main()
