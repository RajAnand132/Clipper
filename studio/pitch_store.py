"""Episode pitches kept in a file, so none are lost and no AI call is wasted (the AI Pitches tab).

Each press of "Refresh AI Ideas" asks the AI once and adds a numbered set to the show. Sets belong to the show, not to
one episode, and are never removed by making an episode: the owner switches between them, edits any pitch, deletes a
set by hand, and picks a pitch to write the script from, for this episode or a later one. When an episode is
finished, the pitch it was made from is marked with that episode ("made_ep": shown green) and also kept with the
episode, like its script.

    data/series/<series>/pitches.json
    {"sets": [{"id", "n", "made_at", "for_ep", "recipe", "pitches": [{..., "made_ep"?}]}],
     "chosen": {"<ep>": {"pitch": {...}, "set_id": "...", "idx": 0}}}
"""
from __future__ import annotations

import json
import threading
import time
import uuid

from studio import memory

_lock = threading.Lock()
EDITABLE = ("title", "logline", "hook", "story")


def _file(sid: str):
    return memory.SERIES_DIR / sid / "pitches.json"


def _read(sid: str) -> dict:
    f = _file(sid)
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        d = {}
    if "episodes" in d:   # the first version kept sets per episode: they become the show's sets
        sets, chosen = list(d.get("sets") or []), dict(d.get("chosen") or {})
        for ep, e in sorted(d.pop("episodes").items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0):
            for st in e.get("sets") or []:
                st.setdefault("for_ep", int(ep) if str(ep).isdigit() else None)
                sets.append(st)
            if e.get("chosen"):
                chosen[str(ep)] = {"pitch": e["chosen"]}
        for i, st in enumerate(sets):
            st["n"] = i + 1
        d["sets"], d["chosen"] = sets, chosen
    d.setdefault("sets", [])
    d.setdefault("chosen", {})
    return d


def _write(sid: str, d: dict) -> None:
    f = _file(sid)
    f.parent.mkdir(parents=True, exist_ok=True)
    part = f.with_suffix(".json.part")
    part.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    part.replace(f)


def get(sid: str, ep: int) -> dict:
    """Every set of the show, and the pitch chosen for this episode (no AI call)."""
    d = _read(sid)
    ch = d["chosen"].get(str(int(ep))) or {}
    _mark_in_production(sid, d)
    _mark_made(sid, d)
    _mark_scripted(sid, d)
    return {"ep": int(ep), "sets": d["sets"], "chosen": ch.get("pitch")}


def _main_title(t) -> str:
    """A pitch's title without its English part in brackets: "चुड़ैल की घड़ी (The Watch)" -> "चुड़ैल की घड़ी"."""
    return str(t or "").split(" (")[0].strip()


def _mark_made(sid: str, d: dict) -> None:
    """Every finished episode marks the pitch it came from ("made_ep": ✅ Made as Episode N), even when the link was
    not kept when it was made (2 December: Episode 2 showed no tag). Found from the episode's saved script (where
    it came from), else the pitch kept with the episode, else the pitch with the same title (one not used yet)."""
    made = {p.get("made_ep") for st in d["sets"] for p in st["pitches"] if p.get("made_ep")}
    for ep in (memory.get_series(sid) or {}).get("episodes") or []:
        n = int(ep.get("episode_num") or 0)
        if ep.get("status") != "completed" or not n or n in made:
            continue
        src, title = {}, str((ep.get("pitch") or {}).get("title") or ep.get("title") or "")
        try:
            sc = json.loads((memory.SERIES_DIR / sid / "episodes" / f"ep_{n:03d}" / "script.json").read_text(encoding="utf-8"))
            src = sc.get("_source") if isinstance(sc.get("_source"), dict) else {}
            title = title or str(sc.get("title") or "")
        except (OSError, ValueError):
            pass
        free = lambda q: not q.get("made_ep") and not q.get("making_ep")  # noqa: E731
        st = next((x for x in d["sets"] if x.get("id") == src.get("set_id")), None) if src.get("set_id") else None
        i = src.get("idx")
        p = st["pitches"][i] if st is not None and isinstance(i, int) and 0 <= i < len(st["pitches"]) else None
        if p is None or not free(p):
            pid = (ep.get("pitch") or {}).get("id")
            p = next((q for x in d["sets"] for q in x["pitches"] if pid and q.get("id") == pid and free(q)), None)
        if p is None:
            p = next((q for x in d["sets"] for q in x["pitches"]
                      if free(q) and str(q.get("title") or "").strip() == title.strip()), None) or                 next((q for x in d["sets"] for q in x["pitches"]
                      if free(q) and _main_title(q.get("title")) and _main_title(q.get("title")) == _main_title(title)), None)
        if p is not None:
            p["made_ep"] = n
            made.add(n)


def _mark_scripted(sid: str, d: dict) -> None:
    """A pitch with scripts written from it and kept in Script Review (studio/drafts.py) is marked "scripts": how many
    (shown in its own colour, so no script is paid for twice by mistake). Worked out each time, not stored."""
    try:
        from studio import drafts
        counts = drafts.scripted(sid)
    except Exception:  # noqa: BLE001
        return
    for st in d["sets"]:
        for i, p in enumerate(st.get("pitches") or []):
            n = counts.get((st.get("id"), i), 0)
            if n:
                p["scripts"] = n
            else:
                p.pop("scripts", None)


def _mark_in_production(sid: str, d: dict) -> None:
    """A pitch whose episode is being made, or was stopped part-way (approved: its script is in the episode's folder,
    and the episode is not finished), is marked "making_ep" (shown green, "In production"; not written again). Worked
    out each time, not stored: a finished episode is marked "made_ep" by finish() instead."""
    seen_eps: set[int] = set()
    for ep, ch in (d.get("chosen") or {}).items():
        try:
            n = int(ep)
        except (TypeError, ValueError):
            continue
        if not (memory.SERIES_DIR / sid / "episodes" / f"ep_{n:03d}" / "script.json").is_file():
            continue   # written but not approved yet
        if ((memory.get_episode(sid, n) or {}).get("status")) == "completed":
            continue
        st = next((s for s in d["sets"] if s.get("id") == ch.get("set_id")), None)
        i = ch.get("idx")
        p = st["pitches"][i] if st is not None and isinstance(i, int) and 0 <= i < len(st["pitches"]) else None
        if p is None:   # recorded before the set was known: the pitch with the same title
            title = str((ch.get("pitch") or {}).get("title") or "").strip()
            p = next((q for s in d["sets"] for q in s["pitches"] if title and str(q.get("title") or "").strip() == title), None)
        if p is not None and not p.get("made_ep"):
            p["making_ep"] = n
            seen_eps.add(n)
    ep_root = memory.SERIES_DIR / sid / "episodes"
    if not ep_root.is_dir():
        return
    for ep_dir in sorted(ep_root.glob("ep_*")):
        try:
            n = int(ep_dir.name[3:])
        except ValueError:
            continue
        if n in seen_eps or ((memory.get_episode(sid, n) or {}).get("status")) == "completed":
            continue
        sf = ep_dir / "script.json"
        if not sf.is_file():
            continue
        try:
            sc = json.loads(sf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        src = sc.get("_source") if isinstance(sc.get("_source"), dict) else {}
        st = next((s for s in d["sets"] if s.get("id") == src.get("set_id")), None) if src.get("set_id") else None
        i = src.get("idx")
        p = st["pitches"][i] if st is not None and isinstance(i, int) and 0 <= i < len(st["pitches"]) else None
        if p is None:
            title = str(src.get("title") or sc.get("title") or "").strip()
            p = next((q for s in d["sets"] for q in s["pitches"]
                      if title and not q.get("made_ep") and not q.get("making_ep")
                      and str(q.get("title") or "").strip() == title), None)
        if p is not None and not p.get("made_ep") and not p.get("making_ep"):
            p["making_ep"] = n
            seen_eps.add(n)


def add_set(sid: str, ep: int, pitches: list, recipe: dict | None = None, length: dict | None = None) -> dict:
    """Keep a new set of pitches (made while episode `ep` was next); returns the set."""
    with _lock:
        d = _read(sid)
        n = max([s.get("n", 0) for s in d["sets"]] or [0]) + 1
        st = {"id": uuid.uuid4().hex[:10], "n": n, "made_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "for_ep": int(ep), "recipe": recipe or None,
              "length": length or None,   # {"scenes": 12, "sec": 60}: the episode length chosen when it was made
              "pitches": [dict(p) for p in pitches if isinstance(p, dict)]}
        for i, p in enumerate(st["pitches"]):
            p["id"] = p.get("id") or f"pitch_{i + 1}"
            p.pop("made_ep", None)
        d["sets"].append(st)
        _write(sid, d)
        return st


def _set(d: dict, set_id: str):
    return next((s for s in d["sets"] if s.get("id") == set_id), None)


def edit(sid: str, ep: int, set_id: str, idx: int, fields: dict) -> dict | None:
    """Change a pitch's title, story or hook; returns the pitch."""
    with _lock:
        d = _read(sid)
        st = _set(d, set_id)
        if not st or not (0 <= idx < len(st["pitches"])):
            return None
        p = st["pitches"][idx]
        for k in EDITABLE:
            if k in fields and fields[k] is not None:
                p[k] = str(fields[k]).strip()[:1500]
        p["edited"] = True
        _write(sid, d)
        return p


def delete_set(sid: str, ep: int, set_id: str) -> bool:
    with _lock:
        d = _read(sid)
        before = len(d["sets"])
        d["sets"] = [s for s in d["sets"] if s.get("id") != set_id]
        if len(d["sets"]) == before:
            return False
        _write(sid, d)
        return True


def choose(sid: str, ep: int, pitch, set_id: str = "", idx: int | None = None) -> None:
    """Remember the pitch (or the owner's own idea, as text) an episode's script is written from, and which set it
    came from."""
    with _lock:
        d = _read(sid)
        p = pitch if isinstance(pitch, dict) else {"title": "", "logline": str(pitch or "")[:3000], "own": True}
        d["chosen"][str(int(ep))] = {"pitch": p, "set_id": set_id or "", "idx": idx}
        _write(sid, d)


def chosen_set(sid: str, ep: int) -> str:
    """The set the pitch chosen for this episode came from ("" for the owner's own idea, or none chosen)."""
    with _lock:
        ch = _read(sid)["chosen"].get(str(int(ep))) or {}
        return str(ch.get("set_id") or "")


def finish(sid: str, ep: int) -> dict | None:
    """The episode is made: its pitch is marked with the episode in its set (the set shows green; every set stays)
    and handed back, to keep with the episode."""
    with _lock:
        d = _read(sid)
        ch = d["chosen"].pop(str(int(ep)), None)
        if ch is None:   # no link kept: where the episode's saved script says it came from
            try:
                sc = json.loads((memory.SERIES_DIR / sid / "episodes" / f"ep_{int(ep):03d}" / "script.json").read_text(encoding="utf-8"))
                src = sc.get("_source") if isinstance(sc.get("_source"), dict) else {}
            except (OSError, ValueError):
                src = {}
            if not src.get("set_id"):
                return None
            ch = {"set_id": src.get("set_id"), "idx": src.get("idx"), "pitch": None}
        st = _set(d, ch.get("set_id") or "")
        i = ch.get("idx")
        if st is not None and isinstance(i, int) and 0 <= i < len(st["pitches"]):
            st["pitches"][i]["made_ep"] = int(ep)
            ch["pitch"] = ch.get("pitch") or st["pitches"][i]
        _write(sid, d)
        return ch.get("pitch")
