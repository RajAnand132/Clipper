"""What's on screen (plan 14 Stage 7, roadmap Step 3): for each scene, everything the script mentioned, marked as shown or
not shown, and why.

It is worked out from the scene's 3D scene description (the spec the Director made and the 3D engine played, saved as
scene_XX.scene.json while the episode is made), so it says what was really in the picture, not what was asked for:

  shown       the place (and whether it was newly designed), who is in the scene, every thing (with its colour and
              number, and whether it hangs on a tree, is held or stands far away), the acting done, the learned or
              recorded movements played, night falling and the other time changes, a journey, rain and sparkles...
  not shown   acting that could not be done (with the Director's reason), things with no 3D design yet, and characters
              of the series who are named in a line but are not in the scene.

production.py writes one report per episode (onscreen.json, kept after the scene files are cleaned up); the Episodes
tab shows it scene by scene ("🔎 What's on screen").
"""
from __future__ import annotations

import re
from collections import Counter

from studio.anim3d import director as _director

HOW = {"hang": "hanging on a tree", "hand": "in a hand", "far": "far away", "drop": "dropped in", "pop": "appears",
       "fly": "flying", "drive": "driving in", "float": "floating", "bubble": "in a thought bubble"}
TIME = {"night": "night falls", "evening": "evening comes", "dawn": "dawn breaks", "day": "morning comes",
        "later": "a few days later (up into the sky and back)",
        "sudden": "suddenly (the camera jolts)"}


def _plain(name: str) -> str:
    n = str(name or "")
    if n.startswith("vault:"):
        n = n[6:]
    if n.startswith("place_"):
        n = n[6:] + " (the place)"
    return n.replace("_", " ")


def _split(text: str) -> tuple[str, str]:
    """'Meera: pour (a new movement: ...)' -> ('Meera: pour', 'a new movement: ...')."""
    m = re.match(r"^(.*?)\s*\((.*)\)\s*$", str(text or ""))
    return (m.group(1), m.group(2)) if m else (str(text or ""), "")


def report(spec: dict, series: dict | None = None, idx: int | None = None, texts: list | None = None,
           mentions: list | None = None) -> dict:
    """One scene's "What's on screen": {scene, place, shown: [{kind, what}], not_shown: [{kind, what, why}],
    mentioned: n, mentioned_shown: n}.
    texts: the scene's lines as written (the narrator's too: the scene description keeps only the spoken words).
    mentions: what the acting step says the lines mention; each one is checked against what is really in the picture."""
    world = spec.get("world") or {}
    shown: list[dict] = []
    not_shown: list[dict] = []
    place = {"kit": world.get("preset", ""), "name": world.get("place", ""), "designed": bool(world.get("design")),
             "time": world.get("time", ""), "weather": world.get("weather", "")}
    shown.append({"kind": "place", "what": (place["name"] or place["kit"]).replace("_", " ")
                  + (" (a new kind of place, designed and kept)" if place["designed"] else f" (the {place['kit'].replace('_', ' ')} set)")})
    cast = spec.get("cast") or []
    for c in cast:
        shown.append({"kind": "character", "what": c.get("name", "")})
    # things: grouped by name (three bananas are one line), with how they are shown
    props = (spec.get("story") or {}).get("props") or []
    groups: Counter = Counter()
    how: dict = {}
    for p in props:
        key = (_plain(p.get("name")), p.get("color"))
        groups[key] += 1
        how.setdefault(key, HOW.get(p.get("how"), "in the place" if p.get("t0", 0) == 0 else "appears at its word"))
    for (name, color), n in groups.items():
        what = f"{n} × {name}" if n > 1 else name
        shown.append({"kind": "thing", "what": f"{what}, {how[(name, color)]}" + (" (coloured as said)" if color is not None else "")})
    acting = spec.get("acting") or {}
    for a in acting.get("done") or []:
        if str(a).startswith("setup:"):
            continue
        shown.append({"kind": "action", "what": str(a)})
    for name, rec in (spec.get("motions") or {}).items():
        src = "recorded from a real person" if (rec or {}).get("from") == "library" else "designed by the AI"
        shown.append({"kind": "movement", "what": f"{name.replace('_', ' ')} ({src})"})
    for e in spec.get("time_events") or []:
        if e.get("to") in TIME:
            shown.append({"kind": "time", "what": f"{TIME[e['to']]} at {e['t']:.1f}s"})
    j = spec.get("journey")
    if j:
        shown.append({"kind": "journey", "what": f"they set off down a road to the {j.get('dest', 'far place')} at {j['t0']:.1f}s"})
    for f in (spec.get("story") or {}).get("fx") or []:
        shown.append({"kind": "effect", "what": str(f.get("name", "")).replace("_", " ")})
    # what could not be shown
    for a in acting.get("dropped") or []:
        what, why = _split(a)
        kind = "thing" if what.startswith("setup:") or what.startswith("camera on") else "action"
        not_shown.append({"kind": kind, "what": what.replace("setup: ", ""), "why": why or "not something the 3D studio can do yet"})
    # characters of the series named in a line who are not in the scene
    if series:
        in_scene = {_director._skeleton(c.get("name", "")) for c in cast}
        said = {_director._skeleton(w.get("w", "")) for w in spec.get("words") or [] if w.get("w")}
        said |= {_director._skeleton(w) for t in texts or [] for w in re.findall(r"[\wऀ-ॿ]+", str(t))}
        for ch in series.get("characters") or []:
            sk = _director._skeleton(ch.get("name", ""))
            if len(sk) >= 3 and sk not in in_scene and sk in said:
                not_shown.append({"kind": "character", "what": ch.get("name", ""),
                                  "why": "named in a line but not in this scene (a thought bubble for them comes later)"})
    # everything the lines mention (the acting step's list), checked against the picture
    m_total = m_shown = 0
    if mentions:
        from studio.anim3d import props as _props, story as _story, motions as _motions
        vault = _props.lexicon(series) if series else None
        prop_names = {_plain(p.get("name")).lower() for p in props} | {str(p.get("name", "")).lower() for p in props}
        fx_names = {str(f.get("name", "")).lower() for f in (spec.get("story") or {}).get("fx") or []}
        acted = " ".join(str(a).lower() for a in acting.get("done") or []) + " " + " ".join((spec.get("motions") or {}).keys())
        cast_sk = {_director._skeleton(c.get("name", "")) for c in cast}
        here = " ".join(str(x) for x in (place["name"], place["kit"], (j or {}).get("dest", ""))).lower().replace("_", " ")
        times = {e.get("to") for e in spec.get("time_events") or []}
        listed = {x["what"].lower() for x in not_shown}
        for m in mentions:
            what, kind = str(m.get("what") or "").strip(), m.get("kind")
            if not what:
                continue
            m_total += 1
            w = what.lower()
            if kind in ("thing", "weather"):
                hit = _story.thing_named(what, vault) or _story.thing_named(str(m.get("said") or ""), vault)
                ok = w in prop_names or (hit and hit[0].lower() in prop_names | fx_names) or any(w in f or f in w for f in fx_names if f)
                why = "said in a line, but there is no 3D design for it yet" if not hit else "said in a line, but nothing in the scene shows it"
            elif kind == "action":
                n = _motions.canon(what)
                ok = bool(n) and (n in acted or n.replace("_", " ") in acted)
                why = "said in a line, but nobody acts it (no one was given it, or the studio cannot do it yet)"
            elif kind == "place":
                ok = any(word in here for word in re.findall(r"[a-z]+", w) if len(word) > 3)
                why = "said in a line, but the scene is set somewhere else"
            elif kind == "character":
                ok = _director._skeleton(what) in cast_sk
                why = "named in a line but not in this scene (a thought bubble for them comes later)"
            elif kind == "time":
                ok = any(k in w for k in ("night", "evening", "morning", "later", "sudden", "day")) and bool(times)
                why = "said in a line, but the light does not change"
            else:
                continue
            if ok:
                m_shown += 1
            elif w not in listed and not any(w in x for x in listed):
                not_shown.append({"kind": "weather" if kind == "weather" else kind, "what": what, "why": why})
                listed.add(w)
    out = {"place": place, "shown": shown, "not_shown": not_shown, "mentioned": m_total, "mentioned_shown": m_shown,
           "measures": measures(spec)}
    for what, why in out["measures"].pop("warnings", []):
        not_shown.append({"kind": "check", "what": what, "why": why})
    if idx is not None:
        out["scene"] = idx
    return out


# how the scene is cut and how much moves in it (plan 20 part K): the numbers a film editor would look at
SHOT_SIZE = {"wide": 0, "establish": 0, "two": 1, "medium": 2, "ots": 2, "close": 3}


def measures(spec: dict) -> dict:
    """{shots, avg_shot, shortest, longest, size_jumps, moves_per_min, warnings: [(what, why)]} from the scene
    description: its shots (lengths, and jumps of two sizes or more on the same character: wide straight to close)
    and its movement (walks and acted actions per minute; a scene of talking heads has almost none)."""
    shots = [s for s in spec.get("shots") or [] if s.get("t1") is not None]
    total = float(spec.get("duration") or 0) or 1.0
    lens = [float(s["t1"]) - float(s["t0"]) for s in shots]
    jumps = 0
    for a, b in zip(shots, shots[1:]):
        sa, sb = SHOT_SIZE.get(a.get("kind")), SHOT_SIZE.get(b.get("kind"))
        if sa is not None and sb is not None and a.get("target") and a.get("target") == b.get("target") and abs(sa - sb) >= 3:
            jumps += 1
    walks = sum(1 for c in spec.get("cast") or [] for w in c.get("walk") or [] if w.get("kind") in ("move", "in", "out"))
    acts = sum(1 for a in spec.get("actions") or [] if not a.get("narrated"))
    per_min = round((walks + acts) / (total / 60.0), 1)
    out = {"shots": len(shots), "avg_shot": round(sum(lens) / len(lens), 1) if lens else 0.0,
           "shortest": round(min(lens), 1) if lens else 0.0, "longest": round(max(lens), 1) if lens else 0.0,
           "size_jumps": jumps, "moves_per_min": per_min, "warnings": []}
    if lens and min(lens) < 0.8:
        out["warnings"].append((f"a shot of {min(lens):.1f} s", "too short to see: it flashes past"))
    if jumps:
        out["warnings"].append((f"{jumps} jump{'s' if jumps > 1 else ''} from a wide shot straight to a close-up",
                                "on the same character, the picture jumps; a medium shot between them reads better"))
    if total >= 20 and per_min < 2:
        out["warnings"].append((f"little movement ({per_min} moves a minute)", "mostly talking heads: nobody walks or acts"))
    return out

