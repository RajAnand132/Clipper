"""Is this episode its own? (plan 20 part J, 2 December)

YouTube takes money away from channels whose videos look template-made or repeated ("inauthentic content"). Before
an episode is approved, its title and story are compared with every episode already made, in every show: a title
almost the same, or a story that shares much of its telling (the same runs of words in the synopsis and the lines),
is shown as a warning on the script (it never blocks: the owner decides).

How: the title with difflib's ratio; the story as runs of three words ("shingles") — the share of this script's runs
found in an earlier one. The characters' names alone never make two episodes alike (one show's episodes share them)."""
from __future__ import annotations

import difflib
import hashlib
import json
import re
from pathlib import Path

from studio import memory

TITLE_SAME = 0.82   # titles this alike read as the same title
STORY_SAME = 0.30   # this share of the story's three-word runs found in an earlier episode: a near-copy
_WORD = re.compile(r"[\wऀ-ॿ]+")


def _words(text: str) -> list[str]:
    return [w for w in _WORD.findall(str(text or "").lower()) if not w.isdigit()]


def story_text(script: dict) -> str:
    """What a viewer would call the story: the synopsis, and every line said (with the settings)."""
    parts = [str(script.get("synopsis") or "")]
    for sc in script.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        parts.append(str(sc.get("setting") or ""))
        lines = sc.get("lines") or []
        if lines:
            parts += [str(ln.get("text") or "") for ln in lines if isinstance(ln, dict)]
        else:
            parts.append(str(sc.get("dialogue") or ""))
    return " ".join(parts)


def _runs(script: dict, names: set[str]) -> set[tuple]:
    w = [x for x in _words(story_text(script)) if x not in names]
    return {tuple(w[i:i + 3]) for i in range(len(w) - 2)}


def _names(*scripts: dict) -> set[str]:
    out = set()
    for s in scripts:
        for n in s.get("cast") or []:
            out.update(_words(n))
        for sc in s.get("scenes") or []:
            for ln in (sc.get("lines") or []) if isinstance(sc, dict) else []:
                if isinstance(ln, dict):
                    out.update(_words(ln.get("speaker")))
    return out


def compare(a: dict, b: dict) -> dict:
    """How alike two scripts are: {"title": 0..1, "story": 0..1 (the share of a's runs found in b)}."""
    ta, tb = str(a.get("title") or "").strip().lower(), str(b.get("title") or "").strip().lower()
    title = difflib.SequenceMatcher(None, ta, tb).ratio() if ta and tb else 0.0
    names = _names(a, b)
    ra, rb = _runs(a, names), _runs(b, names)
    story = len(ra & rb) / len(ra) if ra and rb else 0.0
    return {"title": round(title, 2), "story": round(story, 2)}


_made: dict = {"key": None, "list": []}


def made_episodes() -> list[tuple[str, str, int, dict]]:
    """Every episode made (or being made) in every show: (show id, show name, episode number, its script).
    Read again only when a script file was added or changed (the page asks often)."""
    files = sorted(Path(memory.SERIES_DIR).glob("*/episodes/ep_*/script.json"))
    key = tuple((str(f), f.stat().st_mtime) for f in files)
    if key == _made["key"]:
        return _made["list"]
    out = []
    for f in files:
        try:
            sid = f.parents[2].name
            ep = int(f.parent.name.split("_")[-1])
            out.append((sid, str((memory.get_series(sid) or {}).get("name") or sid), ep,
                        json.loads(f.read_text(encoding="utf-8"))))
        except Exception:  # noqa: BLE001  (an unreadable script is skipped)
            continue
    _made.update(key=key, list=out)
    return out


_cache: dict[str, list] = {}


def near_copies(script: dict, sid: str | None = None, ep: int | None = None) -> list[dict]:
    """The earlier episodes this script is too like: [{"series", "name", "ep", "title", "why", "title_same", "story_same"}],
    most alike first. The episode itself (sid, ep) is left out."""
    made = [m for m in made_episodes() if not (m[0] == sid and ep is not None and m[2] == int(ep))]
    key = hashlib.md5(json.dumps([story_text(script), script.get("title"), sid, ep,
                                  [(m[0], m[2], m[3].get("title")) for m in made]],
                                 ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    if key in _cache:
        return _cache[key]
    out = []
    for s2, name, ep2, sc2 in made:
        c = compare(script, sc2)
        why = []
        if c["title"] >= TITLE_SAME:
            why.append(f"the title is almost the same ({round(c['title'] * 100)}%)")
        if c["story"] >= STORY_SAME:
            why.append(f"{round(c['story'] * 100)}% of the story is told the same way")
        if why:
            out.append({"series": s2, "name": name, "ep": ep2, "title": str(sc2.get("title") or ""),
                        "why": " and ".join(why), "title_same": c["title"], "story_same": c["story"]})
    out.sort(key=lambda x: -(x["story_same"] + x["title_same"]))
    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = out
    return out
