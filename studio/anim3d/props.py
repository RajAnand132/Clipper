"""The Prop Vault: every thing a series' stories show, so anything named can appear (plan 14, Stage 4).

A thing named in a script (in a scene's setup, a line's "show", or what a character points at) is found, in order:
  1. among the built-in things (studio/anim3d/story.py LEXICON: banana, lantern, treasure...), shown as before;
  2. in the series' own vault (things it already has: they look the same in every scene and episode);
  3. in the model library (studio/anim3d/models.py: 1,889 models; "barrel", "bench", "tent", "pumpkin"...);
  4. otherwise the AI designs it from simple shapes (a basket: a woven bowl with a handle) and names the words
     viewers say for it (टोकरी, टोकरियाँ, basket), so a line that says "टोकरी" shows it too.
New things are kept in the series ("props" in series.json). The Director adds the vault's words to the things it
listens for, and gives each prop its model or its shapes.
"""
from __future__ import annotations

import logging
import re

from studio import ai, memory, usage
from studio.anim3d import models as _models
from studio.anim3d import story as _story

log = logging.getLogger("peakcut.props")

# packs that hold things (not buildings or roads), best first
THING_PACKS = ["food", "furniture", "survival", "holiday", "pirate", "graveyard", "fantasy_town", "castle", "car",
               "space", "platformer", "train", "nature", "city_roads",
               # plan 19 Ext 3A and 3C: a shop's goods, a dungeon, toy cars, then KayKit's (after Kenney's: same look)
               "mini_shop", "mini_dungeon", "mini_arena", "toy_car", "retro_urban", "modular_buildings",
               "kaykit_furniture", "kaykit_restaurant", "kaykit_halloween", "kaykit_space_base", "kaykit_dungeon",
               "kaykit_city_builder"]

RECIPE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "name": {"type": "STRING"},
        "words": {"type": "ARRAY", "items": {"type": "STRING"}},
        "size": {"type": "NUMBER"},
        "parts": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "shape": {"type": "STRING"}, "size": {"type": "ARRAY", "items": {"type": "NUMBER"}},
            "pos": {"type": "ARRAY", "items": {"type": "NUMBER"}}, "rot": {"type": "ARRAY", "items": {"type": "NUMBER"}},
            "color": {"type": "STRING"}, "glow": {"type": "BOOLEAN"}},
            "required": ["shape", "size", "pos", "color"]}},
    },
    "required": ["name", "words", "parts"],
}
SHAPES = {"box", "sphere", "cylinder", "cone", "torus", "capsule"}


# Words a line may name that are not a thing to set down in the scene (2 December: "night", "graveyard", "floor",
# "wind", "nose" and "hat" had become things, and popped up beside the characters in every scene). The time and the
# weather are the sky's and the light's (time_events, fx); a place is the set itself; walls, floors and trees are the
# set's own; body parts and the clothes a character wears are the character's.
NOT_A_THING = set("""
night nights day days morning mornings evening evenings midnight dawn dusk noon afternoon sunset sunrise twilight
sunlight moonlight starlight light lights darkness dark shadow shadows time today tonight tomorrow yesterday
wind winds breeze rain rains storm storms fog mist snow cloud clouds sky weather air thunder lightning
graveyard graveyards cemetery cemeteries forest forests jungle jungles village villages city cities town market
markets bazaar house houses home room rooms kitchen kitchens temple temples ruin ruins road roads path paths street
streets lane garden gardens field fields river rivers lake mountain mountains hill hills cave caves world place
places land ground floor floors wall walls ceiling ceilings roof roofs window windows corridor hall courtyard
tree trees grass bush bushes
nose noses tongue tongues tail tails finger fingers hand hands eye eyes ear ears head heads face faces foot feet leg
legs arm arms hair teeth tooth body back mouth
hat hats cap caps coat coats sweater sweaters collar collars shirt shirts scarf scarves shoe shoes dress dresses
sari saree jacket jackets
""".split())


def not_a_thing(name: str) -> bool:
    """A name that is a time, the weather, a place, the set's walls and floor, a body part or worn clothes, not a
    thing to set down ("night", "graveyard", "floor", "nose", "hat"). Judged by its last word ("old wooden floor")."""
    words = re.findall(r"[a-z]+", _norm(name))
    return bool(words) and words[-1] in NOT_A_THING


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text or "").lower()).strip("-")[:40] or "thing"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().lower())


def vault(series: dict | None) -> list[dict]:
    return [p for p in (series or {}).get("props", []) or [] if isinstance(p, dict) and p.get("id")]


def lexicon(series: dict | None) -> list:
    """The vault's things as extra entries for story.find_cues: (name, word pattern, "prop", how it enters)."""
    out = []
    for p in vault(series):
        if not_a_thing(p.get("name", "")):   # (kept from before 2 December: never shown, see NOT_A_THING)
            continue
        # each word kept as said ("magic lamp", matched whole by story.thing_named) and run together ("magiclamp")
        said = [str(w) for w in [p.get("name", "")] + list(p.get("words") or [])]
        words = sorted({k for w in said for k in (" ".join(_story._key(x) for x in w.split() if _story._key(x)),
                                                  _story._key(w)) if k}, key=len, reverse=True)
        if words:
            out.append((f"vault:{p['id']}", re.compile(rf"^(?:{'|'.join(re.escape(w) for w in words)})$", re.I), "prop", p.get("how") or "pop"))
    return out


def entry(series: dict | None, name: str) -> dict | None:
    """The vault entry a prop name ("vault:<id>") stands for."""
    if not str(name).startswith("vault:"):
        return None
    pid = str(name)[6:]
    return next((p for p in vault(series) if p["id"] == pid), None)


def look_of(series: dict | None, name: str) -> dict:
    """What the 3D runtime needs to build a prop: {"model"} or {"recipe", "size"} (or {} for a built-in thing)."""
    e = entry(series, name)
    if e:
        if e.get("model") and e["model"] in _models.catalog():
            return {"model": e["model"]}
        if e.get("recipe"):
            return {"recipe": e["recipe"], "size": float(e.get("size") or 0.8)}
        return {}
    from studio.anim3d import animals   # an animal that really moves (animals.py), when downloaded
    beast = animals.for_story(name)
    if beast:
        return {"animal": beast}
    mid = _models.prop_model(name)
    return {"model": mid} if mid else {}


def library_match(text: str) -> str | None:
    """A library model whose name is this thing ("barrel" → pirate/barrel), preferring packs of things."""
    nouns = [w for w in re.findall(r"[a-z]+", _norm(text)) if len(w) > 2]
    if not nouns:
        return None
    best, score = None, None
    for mid, m in _models.catalog().items():
        mw = m.get("words") or []
        for k, noun in enumerate(reversed(nouns)):   # the last word is usually the thing ("old wooden barrel")
            cands = {noun, noun.rstrip("s"), noun + "s"}
            if mw and mw[0] in cands:
                rank = THING_PACKS.index(m["pack"]) if m["pack"] in THING_PACKS else 99
                sc = (k, rank, len(mw))
                if score is None or sc < score:
                    best, score = mid, sc
                break
    return best


def find(series: dict | None, text: str) -> dict | None:
    """What a thing named in a script is, without asking the AI: {"name": prop name, ...} or None."""
    m = _story.thing_named(text, lexicon(series))
    if m and m[1] == "prop":
        return {"name": m[0]}
    if m and m[1] == "fx":   # (birds, wind, rain, the sun... are the sky's own effects, and win in the scene: never
        return {"name": m[0], "fx": True}   # designed as a thing, which was asked again on every run, unseen)
    return None


def design(series_id: str, text: str, hint: str = "", again: dict | None = None) -> dict | None:
    """A new thing for the vault: a library model when one fits, else designed by the AI from simple shapes.
    again: an existing vault thing to design afresh from shapes (the Things page's Redesign), keeping its id and
    words; hint: what to change ("make it bigger, with a red lid")."""
    s = memory.get_series(series_id) or {}
    have = None if again else find(s, text)
    if have:
        return entry(s, have["name"]) or have
    name = _norm(again.get("name") if again else text)[:60]
    if not again and not_a_thing(name):   # a time, a place, a wall, a body part, worn clothes: not a thing
        log.info("not made into a thing: %s", name)
        return None
    rec = {"id": again["id"] if again else _slug(name), "name": name,
           "words": list(again.get("words") or [name]) if again else [name], "how": (again or {}).get("how") or "pop"}
    mid = None if again else library_match(name)
    if mid:
        rec["model"] = mid
    elif ai.ready():
        lang = (s.get("default_language") or "en").lower()
        prompt = f"""Design "{name}" as a simple, cute, clearly recognisable 3D model for a children's cartoon, made of 3 to
14 basic shapes. Shapes: box (size [width, height, depth]), sphere ([radius]), cylinder ([radius top, radius bottom,
height]), cone ([radius, height]), torus ([radius, tube]; it stands upright, turn it 90 degrees on x to lie flat),
capsule ([radius, length]). "pos" is the centre of each shape [x, y, z] in metres, the whole thing standing on the
ground (lowest point at y = 0), centred on x = 0, z = 0. "rot" is [x, y, z] in degrees. "color" is "#rrggbb" (real
colours of the thing; details like handles, stalks or labels in their own colours). "glow" only for things that
give light. "size" is its real largest size in metres. "words": the words viewers would say for it, in English and
in {'Hindi (Devanagari, singular and plural, e.g. टोकरी, टोकरियाँ)' if lang == 'hi' else lang.upper()}.""" + (
            f"\nThe owner's wish for this design: {hint[:300]}" if hint else "") + (
            "\nIt was designed before; make a clearly better, different design." if again else "")
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, RECIPE_SCHEMA, "Studio: design a thing", s.get("title", ""), timeout=45)
                res = raw[0] if isinstance(raw, tuple) else raw
                parts = [q for q in (res or {}).get("parts", []) if isinstance(q, dict) and q.get("shape") in SHAPES][:14]
                if parts:
                    rec["recipe"] = parts
                    rec["size"] = max(0.2, min(3.0, float(res.get("size") or 0.8)))
                    rec["words"] = sorted({name, *rec["words"], *[_norm(w) for w in res.get("words") or [] if str(w).strip()]})[:12]
                    break
            except Exception as e:  # noqa: BLE001
                log.warning("designing %s with %s failed: %s", name, m, e)
    if not rec.get("model") and not rec.get("recipe"):
        return None
    if again:   # designed from shapes now: the library model it had is dropped
        rec["model"] = ""
    memory.save_prop(series_id, rec)
    return rec


def colours(p: dict) -> list[str]:
    """The colours a designed thing is made of, the most used first."""
    count: dict = {}
    for part in p.get("recipe") or []:
        c = str(part.get("color") or "").lower()
        if re.fullmatch(r"#[0-9a-f]{6}", c):
            count[c] = count.get(c, 0) + 1
    return sorted(count, key=lambda c: -count[c])


def recolour(series_id: str, prop_id: str, new: str, old: str = "") -> dict | None:
    """Every part of one colour (old, else the main colour) takes the new colour."""
    new = str(new or "").lower()
    if not re.fullmatch(r"#[0-9a-f]{6}", new):
        return None
    p = next((x for x in vault(memory.get_series(series_id)) if x["id"] == prop_id), None)
    if not p or not p.get("recipe"):
        return None
    old = (old or (colours(p) or [""])[0]).lower()
    p["recipe"] = [dict(part, color=new) if str(part.get("color") or "").lower() == old else part for part in p["recipe"]]
    memory.save_prop(series_id, {"id": p["id"], "recipe": p["recipe"]})
    return p


def script_things(script: dict) -> list[str]:
    """Every thing a script names in English: its scenes' setup things, the lines' "show" things, and what
    characters point at or look at."""
    out = []
    for sc in script.get("scenes") or []:
        st = sc.get("setup") if isinstance(sc.get("setup"), dict) else {}
        out += [str(t.get("thing") or "") for t in st.get("things") or [] if isinstance(t, dict)]
        for ln in sc.get("lines") or []:
            out += [str((x.get("thing") if isinstance(x, dict) else x) or "") for x in ln.get("show") or []]
            out += [str(d.get("target") or "") for d in ln.get("do") or [] if isinstance(d, dict)
                    and str(d.get("act") or "") in ("point", "look_at", "walk_to")]
        # things and sky things the lines mention (the acting step's list): a missing one is designed and kept, with
        # its words, so the line that says it shows it
        # (not weather: rain, wind and the night are the sky's and the light's, never a thing)
        out += [str(m.get("what") or "") for m in sc.get("mentions") or [] if isinstance(m, dict)
                and m.get("kind") == "thing"]
    seen, uniq = set(), []
    for t in out:
        k = _norm(t)
        if k and k not in seen and re.search(r"[a-z]", k) and not not_a_thing(k):
            seen.add(k)
            uniq.append(k)
    return uniq


def prepare(series_id: str, script: dict, limit: int = 12, say=None, tried: set | None = None) -> list[str]:
    """Before an episode is made: every thing the script names gets a look (library or AI design), at most
    `limit` new ones. Returns the names that were added to the vault. say(detail, frac) is told each one.
    tried: names this episode already asked for and got no look (studio/production.py prep_memo): skipped, and
    the ones that get no look now are added to it, so a resume does not ask again."""
    s = memory.get_series(series_id) or {}
    people = {c.get("name", "").lower() for c in s.get("characters", [])}
    added = []
    tried = tried if tried is not None else set()
    todo = [n for n in script_things(script) if n not in people and n not in tried and not find(s, n)][:limit]
    for k, name in enumerate(todo):
        if len(added) >= limit or find(s, name):
            continue
        if say:
            say(f"{k + 1} of {len(todo)} ({name})", k / max(1, len(todo)))
        rec = design(series_id, name)
        if rec and rec.get("id"):
            added.append(rec["name"])
            s = memory.get_series(series_id) or s
        else:
            tried.add(name)
    return added
