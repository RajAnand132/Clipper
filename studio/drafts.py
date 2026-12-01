"""The script being reviewed, kept in a file, so a reload, a restart or another tab never loses it (Script Review).

The AI writes a script once (many scenes, many AI calls); it is saved here at once, the owner's edits and the acting
are saved as they are made, and Script Review opens it again. It is cleared when the episode is approved (made now or
queued): production then keeps its own copy of the script.

    data/series/<series>/draft.json   {"ep": 2, "saved_at": "...", "script": {...}}
"""
from __future__ import annotations

import json
import threading
import time

from studio import memory

_lock = threading.Lock()


def _file(sid: str):
    return memory.SERIES_DIR / sid / "draft.json"


def get(sid: str) -> dict | None:
    f = _file(sid)
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("script"), dict) else None


def save(sid: str, script: dict, ep: int | None = None) -> dict:
    with _lock:
        rec = {"ep": int(ep) if ep else None, "saved_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "script": script}
        f = _file(sid)
        f.parent.mkdir(parents=True, exist_ok=True)
        part = f.with_suffix(".json.part")
        part.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
        part.replace(f)
        return rec


def clear(sid: str) -> bool:
    with _lock:
        f = _file(sid)
        if f.is_file():
            f.unlink()
            return True
        return False
