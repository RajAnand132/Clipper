"""New kinds of places: a place none of the set kits fits is designed once and kept (plan 14, Stage 5b, Part 5).

The 3D studio has 57 set kits (jungle, river, village, school, castle, space...; studio/anim3d/sets.py and
web/studio3d/sets.js). A script may take its story somewhere none of them is: a volcano lab, an ice palace, a candy
land, a dinosaur museum. Before, such a place became the nearest word match or a plain forest.

Now, before an episode is made, every such place is designed by the AI once ("Studio: design a place"):
  - "base": the set kit closest to it (its ground, sky and light: an ice palace starts from the snow kit);
  - "items": what dresses it, each with how many, where (back, left, right, around the stage, far away) and how big;
    each item is a model from the 3D library when one fits ("crystal", "barrel", "lamp"), otherwise made from simple
    shapes the AI gives ("a glowing lava pool": a flat orange cylinder that glows);
  - "words": the words a script may use for it.
The design is kept in the series' Location Vault (the place's "design"), so the place looks the same in every episode,
and the Location Vault page shows it like any other place. The Director passes it to the 3D engine (world.design),
which lays the items around the stage after the base set is built, keeping the middle clear for the characters.
"""
from __future__ import annotations

import hashlib
import logging
import random
import re


from studio import ai, memory, usage
from studio.anim3d import models as _models
from studio.anim3d import props as _props
from studio.anim3d import sets as _sets

log = logging.getLogger("peakcut.places")

WHERE = {   # where items may stand: x range, z range (the stage, |x| < 7 and -4.5 < z < 6, stays clear)
    "back": ((-13, 13), (-14, -7)), "left": ((-15, -8), (-9, 3)), "right": ((8, 15), (-9, 3)),
    "around": ((-15, 15), (-16, 4)), "far": ((-28, 28), (-34, -18)),
}
# inside a room (back wall at z = -5, side walls at x = +-11): along the back wall and the sides; no far view
WHERE_INDOOR = {"back": ((-10, 10), (-4.6, -3.6)), "left": ((-10.4, -7.6), (-3.4, 4)), "right": ((7.6, 10.4), (-3.4, 4))}
# words that do not change what a thing looks like much: "an old wooden barrel" is still the library's barrel,
# but "a lava rock" or "an ice pillar" is not the library's grey rock or stone pillar (the AI's drawing is kept)
PLAIN_WORDS = {"old", "big", "small", "little", "tall", "short", "large", "long", "round", "new", "wooden", "wood",
               "metal", "stone", "simple", "tiny", "huge"}
MAX_ITEMS = 10
MAX_COUNT = 8

PLACE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "base": {"type": "STRING"},
        "words": {"type": "ARRAY", "items": {"type": "STRING"}},
        "items": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "thing": {"type": "STRING"}, "count": {"type": "INTEGER"}, "where": {"type": "STRING"},
            "size": {"type": "NUMBER"},
            "parts": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "shape": {"type": "STRING"}, "size": {"type": "ARRAY", "items": {"type": "NUMBER"}},
                "pos": {"type": "ARRAY", "items": {"type": "NUMBER"}}, "rot": {"type": "ARRAY", "items": {"type": "NUMBER"}},
                "color": {"type": "STRING"}, "glow": {"type": "BOOLEAN"}},
                "required": ["shape", "size", "pos", "color"]}}},
            "required": ["thing", "count", "where", "size"]}},
    },
    "required": ["base", "items"],
}


def _place_text(sc: dict) -> str:
    st = sc.get("set") if isinstance(sc.get("set"), dict) else {}
    return str(st.get("location_name") or st.get("place") or sc.get("setting") or "").strip()


def known(sc: dict) -> bool:
    """Does one of the set kits already fit this scene's place (by the kit the script named, or its words)?"""
    st = sc.get("set") if isinstance(sc.get("set"), dict) else {}
    kit = str(st.get("kit") or "").strip().lower()
    if kit in _sets.KITS:
        return True
    if kit:   # the script writer said "new", or named a set the studio does not have ("volcano_lab")
        return False
    words = " ".join(str(x) for x in (st.get("place", ""), st.get("location_name", ""), sc.get("setting", ""))).lower()
    return bool(_sets._first(_sets.PLACE_RULES, words))   # no set named: known when its words name one


def _clean(res: dict, name: str) -> dict | None:
    """The AI's design made safe: a real base kit, at most 10 items of known kinds, sizes and counts within reason,
    shapes as the Prop Vault draws them, and each item's model from the library when one fits."""
    base = str(res.get("base") or "").strip().lower()
    if base not in _sets.KITS:
        # (not a real set: the nearest one its words or the place's name point to)
        base = _sets._first(_sets.PLACE_RULES, base.replace("_", " ") + " " + name.lower()) or "forest_green"
    items = []
    for it in (res.get("items") or [])[:MAX_ITEMS]:
        if not isinstance(it, dict) or not str(it.get("thing") or "").strip():
            continue
        thing = _props._norm(str(it["thing"]))[:40]
        rec = {"thing": thing, "count": max(1, min(MAX_COUNT, int(it.get("count") or 1))),
               "where": str(it.get("where") or "around").lower() if str(it.get("where") or "").lower() in WHERE else "around",
               "size": round(max(0.3, min(12.0, float(it.get("size") or 1.5))), 2)}
        parts = [q for q in it.get("parts") or [] if isinstance(q, dict) and q.get("shape") in _props.SHAPES][:12]
        if parts:
            rec["parts"] = parts
        extra = set(re.findall(r"[a-z]+", thing)[:-1]) - PLAIN_WORDS
        mid = _props.library_match(thing) if not (parts and extra) else None
        if mid:
            rec["model"] = mid
        if rec.get("model") or rec.get("parts"):
            items.append(rec)
    if not items:
        return None
    words = sorted({name.lower(), *[str(w).strip().lower() for w in res.get("words") or [] if str(w).strip()]})[:12]
    return {"base": base, "items": items, "words": words, "from": "ai"}


def design(series_id: str, name: str, about: str = "", lang: str = "en") -> dict | None:
    """Design a new kind of place with the AI and keep it in the series' Location Vault. None without an AI."""
    if not ai.ready():
        return None
    s = memory.get_series(series_id) or {}
    kits = ", ".join(_sets.KITS)
    prompt = f"""Design the 3D set for a place in a children's cartoon: "{name}". {('About the scene: ' + about) if about else ''}

1. "base": the ONE set from this list that is closest to it, for its ground, sky and light: {kits}.
2. "items": 4 to 10 kinds of things that make this place recognisable, standing AROUND the actors (they need the
   middle of the stage free). For each: "thing" (one or two plain English words, e.g. "lava rock", "ice pillar",
   "giant lollipop", "computer desk"), "count" (1 to 8), "where" (back, left, right, around or far: far is the distant
   view, like volcanoes or mountains), "size" (its real largest size in metres), and "parts": the thing drawn with 2 to
   10 simple shapes, in case no 3D model of it exists. Shapes: box (size [width, height, depth]), sphere ([radius]),
   cylinder ([radius top, radius bottom, height]), cone ([radius, height]), torus ([radius, tube]), capsule
   ([radius, length]). "pos" is each shape's centre [x, y, z] in metres with the thing standing on the ground (lowest
   point y = 0), "rot" [x, y, z] in degrees, "color" "#rrggbb" (bright, cartoon colours), "glow" true only for things
   that give light (lava, lamps, magic crystals).
3. "words": the words a script may use for this place, in English and in {'Hindi (Devanagari)' if lang == 'hi' else lang.upper()}."""
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, PLACE_SCHEMA, "Studio: design a place", s.get("title", ""), timeout=60)
            res = raw[0] if isinstance(raw, tuple) else raw
            d = _clean(res or {}, name)
            if d:
                loc = memory.save_location_design(series_id, name, d)
                return (loc or {}).get("design") or d
        except Exception as e:  # noqa: BLE001
            log.warning("designing the place %s with %s failed: %s", name, m, e)
    return None


def prepare(series_id: str, scenes: list, lang: str = "en", limit: int = 4, say=None,
            tried: set | None = None) -> list[str]:
    """Before an episode is made: every place its scenes go to that no set kit fits, and that is not designed yet,
    is designed (at most `limit` new ones). Returns the names designed. tried: places this episode already asked
    for and got no design: skipped, and new failures added (a resume does not ask again)."""
    done: list[str] = []
    seen: set = set()
    tried = tried if tried is not None else set()
    for sc in scenes:
        name = _place_text(sc)
        if not name or name.lower() in seen or name.lower() in tried or known(sc):
            continue
        seen.add(name.lower())
        s = memory.get_series(series_id) or {}
        have = memory.find_location(s, name)
        if have and (have.get("design") or have.get("edited")):
            continue
        if len(done) >= limit:
            break
        if say:
            say(name, 0)
        if design(series_id, name, str(sc.get("setting") or ""), lang):
            done.append(name)
        else:
            tried.add(name.lower())
    return done


def layout(d: dict, seed_text: str) -> list[dict]:
    """Where each item of a designed place stands: the same every time for the same place (seeded by its name).
    Indoors (a lab, a classroom) along the walls, inside the room; outdoors around the stage and in the distance.
    Returns [{model | parts, x, z, size, rot}] for the 3D engine."""
    rng = random.Random(int(hashlib.md5(seed_text.encode("utf-8")).hexdigest()[:8], 16))
    indoor = d.get("base") in _sets.INDOOR
    out = []
    for it in d.get("items") or []:
        where = it.get("where")
        if indoor:
            if where == "far":   # no view out of a room
                continue
            where = where if where in WHERE_INDOOR else rng.choice(list(WHERE_INDOOR))
            (x0, x1), (z0, z1) = WHERE_INDOOR[where]
        else:
            (x0, x1), (z0, z1) = WHERE.get(where, WHERE["around"])
        for _ in range(int(it.get("count") or 1)):
            for _try in range(12):
                x, z = rng.uniform(x0, x1), rng.uniform(z0, z1)
                clear = abs(x) < 7 and (-3.4 if indoor else -4.5) < z < 6   # where the characters act
                if not clear and all(abs(x - o["x"]) + abs(z - o["z"]) > 1.6 for o in out):
                    break
            size = min(it["size"], 3.0) if indoor else it["size"]
            size *= rng.uniform(0.85, 1.15)
            rec = {"x": round(x, 2), "z": round(z, 2), "size": round(size, 2), "rot": round(rng.uniform(0, 6.28), 2)}
            if it.get("model"):
                rec["model"] = it["model"]
            if it.get("parts"):
                rec["parts"] = it["parts"]
            out.append(rec)
    return out


def models_of(d: dict | None) -> list[str]:
    """The library models a designed place needs loaded."""
    return [it["model"] for it in (d or {}).get("items") or [] if it.get("model") and it["model"] in _models.catalog()]


