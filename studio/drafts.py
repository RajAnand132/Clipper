"""Every script written for a show and not made yet, kept in a file, so none is lost (Script Review).

The AI writes a script once (many scenes, many AI calls). Each one is kept here at once, with the pitch it was written
from: writing another script (from another pitch, or the same pitch again) adds a new one beside it, never over it.
Script Review shows the one that is open ("active") and lists the others to switch to; the owner's edits, the acting
and every other AI answer are saved into the script they belong to as they are made. A script leaves the list when it
is approved (made now or queued: production then keeps its own copy) or deleted by the owner.

    data/series/<series>/drafts.json
    {"active": "<id>", "items": [{"id", "ep", "saved_at", "written_at", "source": {"set_id", "idx", "title"},
                                  "script": {...}}]}

The first version kept a single draft in draft.json: it becomes the first item (draft.json is renamed draft.json.old).
"""
from __future__ import annotations

import json
import threading
import time
import uuid

from studio import memory

_lock = threading.RLock()


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _file(sid: str):
    return memory.SERIES_DIR / sid / "drafts.json"


def _read(sid: str) -> dict:
    f = _file(sid)
    try:
        d = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    except (OSError, ValueError):
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.setdefault("items", [])
    d.setdefault("active", None)
    old = memory.SERIES_DIR / sid / "draft.json"
    if old.is_file():   # the single draft of the first version: kept as the first of the list
        try:
            o = json.loads(old.read_text(encoding="utf-8"))
            if isinstance(o, dict) and isinstance(o.get("script"), dict):
                it = {"id": uuid.uuid4().hex[:10], "ep": o.get("ep"), "saved_at": o.get("saved_at") or _now(),
                      "written_at": o.get("saved_at") or _now(), "source": o.get("source") or {}, "script": o["script"]}
                it["script"]["_draft_id"] = it["id"]
                d["items"].insert(0, it)
                d["active"] = d["active"] or it["id"]
                _write(sid, d)
            old.replace(old.with_name("draft.json.old"))
        except (OSError, ValueError):
            pass
    _fill_sources(sid, d)
    if _number_takes(d):
        _write(sid, d)
    return d


def _fill_sources(sid: str, d: dict) -> None:
    """A script kept before its pitch was recorded with it (the first version): the pitch chosen for its episode
    (studio/pitch_store.py "chosen", noted when the script was written) is its source, so its suggestion shows
    "Script written" and the list names it. Saved once found."""
    todo = [it for it in d["items"] if not (it.get("source") or {}).get("set_id") and not (it.get("source") or {}).get("own")]
    if not todo:
        return
    try:
        from studio import pitch_store
        chosen = pitch_store._read(sid).get("chosen") or {}
    except Exception:  # noqa: BLE001
        return
    changed = False
    for it in todo:
        ch = chosen.get(str(it.get("ep") or "")) or {}
        if ch.get("set_id") and isinstance(ch.get("idx"), int):
            it["source"] = {"set_id": ch["set_id"], "idx": ch["idx"],
                            "title": str((ch.get("pitch") or {}).get("title") or (it.get("script") or {}).get("title") or "")[:120]}
            changed = True
    if changed:
        _write(sid, d)


def _write(sid: str, d: dict) -> None:
    f = _file(sid)
    f.parent.mkdir(parents=True, exist_ok=True)
    part = f.with_suffix(".json.part")
    part.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    part.replace(f)


def _take_key(src: dict) -> str:
    """Which suggestion a script is a take of: "<set>:<option>", "plan:<story title>" for a story of the Story plan
    (4 December: before that they counted with the own ideas), or "own" for the owner's own ideas."""
    if src.get("set_id"):
        return f"{src['set_id']}:{src.get('idx')}"
    if str(src.get("plan") or "").isdigit():
        return "plan:" + (str(src.get("plan_title") or "").strip().lower() or f"#{src['plan']}")
    return "own"


def _same_idea(a: dict, b: dict) -> bool:
    """Two scripts written from the same suggestion or the same story of the Story plan (an own idea typed in the
    box has nothing to match it by)."""
    if a.get("set_id") or b.get("set_id"):
        return bool(a.get("set_id")) and a.get("set_id") == b.get("set_id") and str(a.get("idx")) == str(b.get("idx"))
    if str(a.get("plan") or "").isdigit() and str(b.get("plan") or "").isdigit():
        ta, tb = str(a.get("plan_title") or "").strip().lower(), str(b.get("plan_title") or "").strip().lower()
        return ta == tb if ta and tb else int(a["plan"]) == int(b["plan"])
    return False


def _gist(it: dict) -> dict:
    """What an earlier take was, short: its title, story and the scenes one line each (for the next take's prompt)."""
    s = it.get("script") or {}
    scenes = []
    for k, sc in enumerate(s.get("scenes") or []):
        if isinstance(sc, dict):
            what = str(sc.get("activity") or sc.get("dialogue") or "").strip().replace("\n", " ")
            scenes.append(f"{k + 1}. [{str(sc.get('setting') or '')[:40]}] {what[:110]}")
    return {"take": (it.get("source") or {}).get("take"), "title": str(s.get("title") or "")[:120],
            "synopsis": str(s.get("synopsis") or "")[:600], "scenes": scenes[:25]}


def earlier_takes(sid: str, source: dict, also: str | None = None, most: int = 3) -> list[dict]:
    """The scripts already written from the same suggestion or story (newest last, at most `most`), and the script
    named by `also` (✨ Re-write Script: the one written again): the next take is told to go another way."""
    with _lock:
        d = _read(sid)
    out = [it for it in d["items"] if _same_idea(it.get("source") or {}, source or {}) or (also and it.get("id") == also)]
    return [_gist(it) for it in out[-most:]]


def _number_takes(d: dict) -> bool:
    """Scripts kept before takes were counted get theirs, oldest first. True when any was given."""
    takes = d.setdefault("takes", {})
    given = False
    for it in sorted(d["items"], key=lambda x: str(x.get("written_at") or "")):
        src = it.setdefault("source", {})
        if src.get("take"):
            continue
        key = _take_key(src)
        takes[key] = int(takes.get(key) or 0) + 1
        src["take"] = takes[key]
        given = True
    return given


def _item(d: dict, did: str | None):
    did = did or d.get("active")
    return next((it for it in d["items"] if it.get("id") == did), None)


def _public(it: dict | None) -> dict | None:
    return None if it is None else {"id": it["id"], "ep": it.get("ep"), "saved_at": it.get("saved_at"),
                                    "written_at": it.get("written_at"), "source": it.get("source") or {},
                                    "script": it["script"]}


def get(sid: str, did: str | None = None) -> dict | None:
    """A script (the open one when no id is given), or None."""
    with _lock:
        return _public(_item(_read(sid), did))


def listing(sid: str) -> list[dict]:
    """Every kept script, newest last, without the scripts themselves (for the list in Script Review)."""
    with _lock:
        d = _read(sid)
    try:   # each set's number ("Set 2"), for the list: the sets are in pitches.json
        from studio import pitch_store
        set_n = {s.get("id"): s.get("n") for s in pitch_store._read(sid).get("sets") or []}
    except Exception:  # noqa: BLE001
        set_n = {}
    used = used_options(sid)
    out = []
    for it in d["items"]:
        src = dict(it.get("source") or {})
        if src.get("set_id") and _take_key(src) in used:
            continue   # a spare take of a suggestion an episode was made from: not shown (kept in the file)
        if src.get("set_id"):
            src["set_n"] = set_n.get(src["set_id"])   # (None: that set was deleted since)
        out.append({"id": it["id"], "ep": it.get("ep"), "saved_at": it.get("saved_at"), "written_at": it.get("written_at"),
                    "source": src, "title": str((it.get("script") or {}).get("title") or ""),
                    "scenes": len((it.get("script") or {}).get("scenes") or []), "active": it["id"] == d.get("active"),
                    "health": health(it.get("script") or {}, sid, it["id"], it.get("ep"))})
    return out


# ---------------------------------------------------------------- how complete a script is
ACTING_KEYS = ("setup", "lines", "mentions", "_acting", "_act_error", "_act_tries", "_act_uid", "_acting_for")


def has_acting(sc: dict) -> bool:
    """The scene has acting items (props, starting spots, actions, camera, or reactions)."""
    st = sc.get("setup") if isinstance(sc.get("setup"), dict) else {}
    return bool(st.get("things") or st.get("start")) or any(
        ln.get("do") or ln.get("camera") or ln.get("react") for ln in sc.get("lines") or [] if isinstance(ln, dict))


def _spoken(sc: dict) -> bool:
    return any(str(ln.get("text") or "").strip() for ln in sc.get("lines") or [] if isinstance(ln, dict))         or bool(str(sc.get("dialogue") or "").strip())


def health(script: dict, sid: str | None = None, did: str | None = None, ep: int | None = None) -> dict:
    """How complete a script is, scene by scene, from what is saved: spoken lines, acting (written, being written,
    failed after 3 tries), visual prompts, the chosen cast. ready = nothing that blocks making it is missing; the
    page's Approve and Queue wait for it. Short scenes are only a warning."""
    scenes = [sc for sc in script.get("scenes") or [] if isinstance(sc, dict)]
    busy = set()
    if sid and did:
        try:
            from studio import acting_jobs
            busy = acting_jobs.busy(sid, did)
        except Exception:  # noqa: BLE001
            busy = set()
    no_lines = [i for i, sc in enumerate(scenes) if not _spoken(sc)]
    acted, writing, failed, missing = [], [], [], []
    for i, sc in enumerate(scenes):
        if i in no_lines:
            continue
        if has_acting(sc):
            acted.append(i)
        elif i in busy or sc.get("_acting") == "queued":   # ("pending" from the older page: not written, missing)
            writing.append(i)
        elif sc.get("_acting") == "failed":
            failed.append(i)
        else:
            missing.append(i)
    no_prompt = [i for i, sc in enumerate(scenes) if not str(sc.get("visual_prompt") or "").strip()]
    said = {str(ln.get("speaker") or "").strip().lower() for sc in scenes for ln in sc.get("lines") or [] if isinstance(ln, dict)}
    from studio.anim3d.director import _same_name   # (Kabeer and कबीर are one person: a Hindi show's lines use the latter)
    cast_missing = [n for n in script.get("cast") or [] if str(n).strip().lower() not in said
                    and not any(w.startswith(str(n).strip().lower()) or _same_name(w, str(n)) for w in said)]
    short = list((script.get("length_check") or {}).get("short_scenes") or [])
    blocking = {"no_lines": no_lines, "acting_writing": writing, "acting_failed": failed, "acting_missing": missing,
                "no_prompt": no_prompt, "cast_missing": cast_missing}
    copies = []   # too like an episode already made (plan 20 part J): a warning, never blocking (the owner decides)
    if sid and scenes:
        try:
            from studio import originality
            copies = originality.near_copies(script, sid, ep)[:3]
        except Exception:  # noqa: BLE001
            copies = []
    return {"copies": copies, "scenes": len(scenes), "lines_ok": len(scenes) - len(no_lines), "acting_ok": len(acted),
            "acting_writing": len(writing), "acting_failed": len(failed), "acting_missing": len(missing),
            "prompts_ok": len(scenes) - len(no_prompt), "cast_missing": cast_missing, "short": short,
            "failed_why": {str(i + 1): str(scenes[i].get("_act_error") or "")[:160] for i in failed},
            "todo": {k: [x + 1 if isinstance(x, int) else x for x in v] for k, v in blocking.items() if v},
            "ready": bool(scenes) and not any(blocking.values())}


def mark_scene(sid: str, did: str, idx: int, fields: dict, sent: dict | None = None) -> bool:
    """Set a scene's acting state in its kept script (queued, failed with why): only while its lines are unchanged."""
    with _lock:
        d = _read(sid)
        it = _item(d, did)
        if it is None:
            return False
        scenes = it["script"].get("scenes") or []
        if not 0 <= int(idx) < len(scenes):
            return False
        sc = scenes[idx]
        if sent is not None and _said(sc) != _said(sent):
            return False
        if has_acting(sc) and fields.get("_acting") != "done":
            return False   # (written meanwhile: kept)
        sc.update(fields)
        it["saved_at"] = _now()
        _write(sid, d)
        return True


def missing_acting(sid: str, did: str, only: list | None = None) -> list:
    """The scenes of a kept script that have lines but no acting yet (or that failed): to be written."""
    rec = get(sid, did)
    if not rec:
        return []
    out = []
    for i, sc in enumerate(rec["script"].get("scenes") or []):
        if only is not None and i not in only:
            continue
        if isinstance(sc, dict) and _spoken(sc) and not has_acting(sc):
            out.append(i)
    return out


def used_options(sid: str) -> set:
    """The suggestions ("<set>:<option>") an episode was made from, or is being made from: their other takes are
    spares, not shown in Script Review (an episode used one take of it; the rest are leftovers)."""
    try:
        from studio import pitch_store
        d = pitch_store._read(sid)
        pitch_store._mark_in_production(sid, d)
    except Exception:  # noqa: BLE001
        return set()
    return {f"{st.get('id')}:{i}" for st in d.get("sets") or [] for i, p in enumerate(st.get("pitches") or [])
            if p.get("made_ep") or p.get("making_ep")}


def new(sid: str, script: dict, ep: int | None = None, source: dict | None = None) -> dict:
    """A newly written script, kept beside the others and opened."""
    with _lock:
        d = _read(sid)
        src = {k: v for k, v in (source or {}).items() if v not in (None, "")}
        # its take for that suggestion (Take 1, Take 2...): counted per suggestion and never given twice, even after
        # a script is deleted or approved; a rewrite remembers which take it was written again from
        key = _take_key(src)
        takes = d.setdefault("takes", {})
        if key.startswith("plan:") and key not in takes:   # (a story's scripts kept before it was counted on its own)
            takes[key] = sum(1 for it in d["items"] if _same_idea(it.get("source") or {}, src))
        takes[key] = int(takes.get(key) or 0) + 1
        src["take"] = takes[key]
        if src.get("rewrite_of"):
            was = _item(d, src["rewrite_of"])
            src["rewrite_of_take"] = (was or {}).get("source", {}).get("take") if was else None
        it = {"id": uuid.uuid4().hex[:10], "ep": int(ep) if ep else None, "saved_at": _now(), "written_at": _now(),
              "source": src, "script": script}
        script["_draft_id"] = it["id"]
        d["items"].append(it)
        d["active"] = it["id"]
        _write(sid, d)
        return _public(it)


def save(sid: str, script: dict, ep: int | None = None, did: str | None = None) -> dict:
    """The owner's edits (and the acting) saved into their script: the one named, else the one in the script
    (_draft_id), else the open one; a new one when there is none."""
    with _lock:
        d = _read(sid)
        it = _item(d, did or script.get("_draft_id"))
        if it is None:
            return new(sid, script, ep)
        _keep_server_acting(it["script"], script)
        it["script"], it["saved_at"] = script, _now()
        script["_draft_id"] = it["id"]
        if ep:
            it["ep"] = int(ep)
        _write(sid, d)
        return _public(it)


def open_(sid: str, did: str) -> dict | None:
    """Make a kept script the open one."""
    with _lock:
        d = _read(sid)
        it = _item(d, did)
        if it is None:
            return None
        d["active"] = it["id"]
        _write(sid, d)
        return _public(it)


def remove(sid: str, did: str | None = None) -> bool:
    """A script leaves the list (approved, or deleted by the owner); the newest other one is opened."""
    with _lock:
        d = _read(sid)
        it = _item(d, did)
        if it is None:
            return False
        d["items"] = [x for x in d["items"] if x is not it]
        if d.get("active") == it["id"]:   # the newest one still shown opens (not a spare take of a used suggestion)
            used = used_options(sid)
            shown = [x for x in d["items"] if not ((x.get("source") or {}).get("set_id") and _take_key(x.get("source") or {}) in used)]
            d["active"] = shown[-1]["id"] if shown else None
        _write(sid, d)
        return True


def _keep_server_acting(old: dict, new: dict) -> None:
    """The page saves its copy every few seconds; the acting is written on the server meanwhile. A scene whose lines
    are the same in both, written (or failed, or waiting) on the server and not on the page, keeps the server's."""
    olds = old.get("scenes") or []
    for i, sc in enumerate(new.get("scenes") or []):
        if i >= len(olds) or not isinstance(sc, dict) or not isinstance(olds[i], dict):
            continue
        was = olds[i]
        same = _said(sc) == _said(was) or (was.get("_acting_for") is not None and _said(sc) == was["_acting_for"])
        if not same or sc.get("_acting") in ("done", "cleared"):
            continue   # (rewritten on the page, or its acting edited/cleared there: the page's wins)
        if has_acting(was) or was.get("_acting") in ("failed", "queued"):
            for k in ACTING_KEYS:
                if k in was:
                    sc[k] = was[k]


def clear(sid: str, did: str | None = None) -> bool:
    """(approved) the script that was approved leaves the list: production keeps its own copy now."""
    return remove(sid, did)


def scripted(sid: str) -> dict:
    """{(set_id, idx): how many kept scripts were written from that pitch}."""
    out: dict = {}
    for it in listing(sid):
        src = it.get("source") or {}
        if src.get("set_id") and isinstance(src.get("idx"), int):
            k = (src["set_id"], src["idx"])
            out[k] = out.get(k, 0) + 1
    return out


def _said(scene: dict) -> str:
    return "\n".join(str(ln.get("text") or "") for ln in scene.get("lines") or [] if isinstance(ln, dict))


def keep(sid: str, how: str, idx: int, result: dict, sent: dict | None = None, base: dict | None = None,
         did: str | None = None) -> bool:
    """An AI answer for a script under review, written into its kept script the moment it arrives (each one is a paid
    AI call: a closed tab, a reload or a crash must not lose it). did: the script it is for (else the open one). how:
      "acting"  - a scene's acting (setup, lines with their do/camera/react, mentions); only onto the same scene as it
                  was sent (sent: that scene), never onto lines that were rewritten meanwhile
      "scene"   - a scene written again: its fields replace those of scene idx
      "prompts" - visual-prompt ideas for scene idx, kept with the scene (_prompt_ideas)
    base: the script the page holds (title, synopsis, scenes), used when there is no kept script yet. True when written."""
    with _lock:
        d = _read(sid)
        it = _item(d, did)
        if it is None:
            if not (isinstance(base, dict) and isinstance(base.get("scenes"), list)):
                return False
            it = {"id": uuid.uuid4().hex[:10], "ep": None, "saved_at": _now(), "written_at": _now(), "source": {},
                  "script": dict(base)}
            it["script"]["_draft_id"] = it["id"]
            d["items"].append(it)
            d["active"] = d["active"] or it["id"]
        scenes = it["script"].setdefault("scenes", [])
        if not 0 <= int(idx) < len(scenes):
            return False
        elif how == "acting":
            sc = scenes[idx]
            if sent is not None and _said(sc) != _said(sent):
                return False   # the scene was rewritten meanwhile: this acting is for lines that are gone
            # the words the acting was written for: the acting may tidy the lines (an action moved into brackets),
            # and the page still holding those words is the same scene, not one rewritten meanwhile
            sc["_acting_for"] = _said(sc)
            for f in ("setup", "lines", "mentions"):
                if f in result:
                    sc[f] = result[f]
            sc["_acting"] = "done"
            sc.pop("_act_error", None)
            sc.pop("_act_tries", None)
        elif how == "scene":
            scenes[idx].update(result)
        elif how == "prompts":
            scenes[idx]["_prompt_ideas"] = result.get("prompts") or []
        else:
            return False
        it["saved_at"] = _now()
        _write(sid, d)
        return True
