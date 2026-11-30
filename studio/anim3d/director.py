"""Director: turns one script scene (lines, emotions, voice timings) into the 3D scene spec the runtime plays.

The AI only says WHAT happens (who speaks, with which feeling, where). The Director decides HOW it looks:
who stands where, who walks in, gestures and reactions, faces, lip-sync words, the world, and the shot list
(establishing shot, close-ups, over-the-shoulder, two-shots, cuts on speaker changes, never faster than 1.5 s).
"""
from __future__ import annotations

import hashlib
import os
import re

from studio.anim3d import characters as toon
from studio.anim3d import acting as _acting
from studio.anim3d import blocking
from studio.anim3d import models as _models
from studio.anim3d import motions as _motions
from studio.anim3d import props as _props
from studio.anim3d import sets as _sets
from studio.anim3d import story as storyfx

MIN_SHOT = 1.5
NARRATION = ("scenic", "landmark", "high")   # the shots for the narrator's lines
WATER_Z = {"river": -6.6, "lake": -9.0, "ghat": -13.0, "beach": -10.0, "pirate_cove": -12.5, "waterfall": -9.0}   # where the water is

WORLD_RULES = [  # (pattern on setting/prompt text, preset)
    (r"space|planet|rocket|galaxy|moon base|alien|अंतरिक्ष|ग्रह|रॉकेट", "space"),
    (r"snow|winter|ice|frozen|igloo|बर्फ|सर्दी", "snow"),
    (r"beach|sea|ocean|shore|island|समुद्र|बीच|सागर|किनारे", "beach"),
    (r"room|house inside|home|kitchen|bedroom|class|school|indoor|library|shop inside|कमरा|कमरे|घर के अंदर|रसोई|स्कूल|कक्षा", "room"),
    (r"stadium|cricket|lord'?s|\bpitch\b|crease|wicket|boundary|pavilion|football field|match ground|"
     r"स्टेडियम|क्रिकेट|मैदान|पिच|विकेट", "stadium"),
    (r"village|town|market|street|bazaar|city|गाँव|गांव|बाज़ार|बाजार|शहर|गली|मोहल्ला|dholakpur", "village"),
    (r"farm|barn|field|orchard|खेत|बाड़ा|बगीचा", "farm"),
    (r"autumn|fall leaves|पतझड़", "forest_autumn"),
    (r"forest|jungle|wood|tree|park|garden|river|lake|mountain|hill|meadow|जंगल|पेड़|नदी|पहाड़|झील|उद्यान|पार्क", "forest_green"),
]


def _h(*parts) -> int:
    return int(hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:8], 16)


def pick_world(sc: dict, fmt: dict, series: dict, seed: int) -> dict:
    """The set of the scene: place, time of day, weather, era and culture (studio/anim3d/sets.py)."""
    from studio.anim3d import sets
    return sets.scene_set(sc, fmt, series, seed)


def _cast_for(sc: dict, series: dict, fmt: dict) -> list[dict]:
    vault = {c.get("name", "").strip().lower(): c for c in series.get("characters", []) if c.get("name")}
    names: list[str] = []
    for ln in sc.get("lines", []):
        n = (ln.get("speaker") or "").strip()
        if n and n.lower() != "narrator" and n.lower() not in [x.lower() for x in names]:
            names.append(n)
    # and anyone the script's acting names, even when they never speak ("Balu walks out through the door")
    acting = [d.get("who") for ln in sc.get("lines", []) for d in (ln.get("do") or []) if isinstance(d, dict)]
    for n in list(sc.get("characters", []) or []) + acting:
        n = str(n or "").strip()
        if n and n.lower() != "narrator" and n.lower() not in [x.lower() for x in names]:
            names.append(n)
    if not names:   # narrated scene: show the stars of the show reacting
        names = [c.get("name") for c in series.get("characters", [])[:2] if c.get("name")]
    if not names:
        names = ["Friend"]
    cast = []
    for n in names[:6]:   # (up to six characters in a scene)
        c = vault.get(n.lower()) or {"name": n, "species": "", "visual_anchor": ""}
        cast.append({"id": re.sub(r"\W+", "_", n.lower()).strip("_") or "c", "name": n, "design": toon.design_for(c, fmt),
                     "kind": str(c.get("species") or "").lower()})   # what they are: "बंदर" (monkey) means Chiki
    return cast


# what a character is, in the words a line uses for it: a cast member who IS that ("Langur Monkey") is the one
# meant by "बंदर", and no second monkey is brought into the scene
KIND_WORDS = {
    "monkey": r"monkeys?|bandar|langur|बंदर|लंगूर", "bear": r"bears?|bhalu|भालू", "elephant": r"elephants?|haathi|hathi|हाथी",
    "squirrel": r"squirrels?|gilhari|गिलहरी", "parrot": r"parrots?|tota|tote|तोता|तोते|मिट्ठू",
    "dog": r"dogs?|puppy|kutta|kutte|कुत्ता|कुत्ते|पिल्ला", "cat": r"cats?|kitten|billi|बिल्ली", "rabbit": r"rabbits?|bunny|khargosh|खरगोश",
    "lion": r"lions?|sher|शेर", "tiger": r"tigers?|baagh|bagh|बाघ", "mouse": r"mouse|mice|rats?|chuha|चूहा|चूहे|चुहिया",
    "cow": r"cows?|gaay|गाय", "goat": r"goats?|bakri|बकरी|बकरा", "owl": r"owls?|ullu|उल्लू", "fox": r"fox|foxes|lomdi|लोमड़ी",
    "frog": r"frogs?|medhak|मेंढक", "deer": r"deer|hiran|हिरण|हिरन", "peacock": r"peacocks?|mor|मोर", "duck": r"ducks?|बत्तख",
    "crow": r"crows?|kauwa|kauaa|कौआ|कौवा", "tortoise": r"tortoises?|turtles?|kachhua|कछुआ", "horse": r"horses?|ghoda|घोड़ा",
    "snake": r"snakes?|saanp|साँप|सांप", "fish": r"fish|machhli|मछली", "robot": r"robots?|रोबोट", "ghost": r"ghosts?|bhoot|भूत",
}
_KIND_RX = {k: re.compile(rf"^(?:{p})$", re.I) for k, p in KIND_WORDS.items()}


def _skeleton(word: str) -> str:
    """A name reduced so its spellings meet: "चिकी" → chiki, "Pinky" → pinki, "Kabeer" / "कबीर" → kabir."""
    from studio import roman
    w = roman.to_roman(word) if re.search(r"[ऀ-ॿ]", word) else word
    w = re.sub(r"[^a-z]", "", w.lower())
    for a, b in (("ee", "i"), ("oo", "u"), ("aa", "a"), ("w", "v"), ("ph", "f")):
        w = w.replace(a, b)
    w = re.sub(r"y$", "i", w)
    return re.sub(r"(.)\1+", r"\1", w)


def _same_name(a: str, b: str) -> bool:
    """True when two character names are the same across English/Devanagari spellings."""
    sa, sb = _skeleton(a or ""), _skeleton(b or "")
    return bool(sa and sb and sa == sb)


def _kinds_of(c: dict) -> set:
    return {k for k in KIND_WORDS if re.search(rf"\b{k}", c.get("kind") or "")}


def _who_is_named(word: str, cast: list, speaker) -> dict | None:
    """The cast member a spoken word names (not the one speaking), by name or by what they are, else None."""
    key = storyfx._key(word)
    if len(key) < 2:
        return None
    sk = _skeleton(key)
    others = [c for c in cast if c["id"] != speaker]
    for c in others:
        if len(sk) >= 3 and sk == _skeleton(c.get("name") or ""):
            return c
    kind = next((k for k, rx in _KIND_RX.items() if rx.match(key) or rx.match(re.sub(r"(ों|ें)$", "", key))), None)
    if kind:
        same = [c for c in others if kind in _kinds_of(c)]
        if len(same) == 1:   # one monkey in the scene: that is who is meant
            return same[0]
    return None


GREET = re.compile(r"hello|hi\b|hey|bye|goodbye|welcome|namaste|नमस्ते|नमस्कार|हेलो|हाय|अलविदा|टाटा|स्वागत", re.I)
QUESTION = re.compile(r"\?|क्या |कैसे|क्यों|कौन|कहाँ|कब ")
EMPHASIS = re.compile(r"!|wow|yay|hurray|amazing|वाह|अरे|हुर्रे|शाबाश|ज़बरदस्त|कमाल")


def build_spec(sc: dict, series: dict, fmt: dict, lang: str, spans: list, words: list, total: float, idx: int,
               aspect: str, seed_key: str = "", size: tuple[int, int] = (1920, 1080), fps: int = 30) -> dict:
    seed = _h(seed_key, idx)
    cast = _cast_for(sc, series, fmt)
    world = pick_world(sc, fmt, series, seed)
    blocking.arrange(cast, str(world.get("preset") or ""), seed)   # who stands where: shuffled, not always the speaker on the left
    ids = {c["name"].lower(): c["id"] for c in cast}
    lines = []
    for ln, sp in zip(sc.get("lines", []), spans):
        who = ids.get((ln.get("speaker") or "").strip().lower())
        lines.append({"who": who, "s": float(sp[0]), "e": float(sp[1]), "emotion": str(ln.get("emotion") or "").lower(),
                      "text": ln.get("text", "")})
    spoken = [{"w": w["w"], "s": w["s"], "e": w["e"],
               "who": next((l["who"] for l in lines if l["s"] - 0.02 <= w["s"] <= l["e"] + 0.02), None)} for w in words]
    spoken = [w for w in spoken if w["who"]]

    # the script's own acting (studio/anim3d/acting.py): where everyone starts, and the moves it asks for
    act = _acting.plan(sc, cast, lines, words, total)
    _acting.place_start(cast, act["setup"]["start"])
    for i, mv in act["moves"].items():
        lines[i]["moves"] = mv
    # the things in the place, before anyone walks: so "walks to the tree", "picks the banana", "opens the door"
    # can walk them to where the thing really stands (Stage 5: director._with_things)
    _acted_things_into_setup(act, cast, world)
    placed = _place_things(sc, act, cast, total, series, _props.lexicon(series), world)
    with_things = _with_things_moves(act, cast, lines, placed[0], world)

    # who walks in (from where the set allows), who arrives later, who steps or paces while talking, who leaves
    trails = blocking.plan(cast, lines, total, world, seed, idx)
    if trails:
        world = dict(world, paths=trails)
    journey = _journey(sc, lines, words, act, world, cast, total)   # setting off somewhere: down a road together
    if journey:
        world = dict(world, road={"dest": journey["dest"]}, paths=[])

    actions, emotions = [], []
    bounced: set = set()   # a happy hop once per character per scene, at most two in a scene: not a dance
    for i, l in enumerate(lines):
        who, emo = l["who"], l["emotion"]
        if who and emo:
            emotions.append({"who": who, "t0": l["s"], "t1": l["e"] + 0.25, "emo": emo})
        if who and GREET.search(l["text"]):
            actions.append({"who": who, "type": "wave", "t0": l["s"], "t1": min(l["e"], l["s"] + 1.4)})
        elif (who and emo in ("happy", "excited") and EMPHASIS.search(l["text"]) and who not in bounced
              and len(bounced) < 2):
            bounced.add(who)
            actions.append({"who": who, "type": "bounce", "t0": l["s"], "t1": min(l["e"], l["s"] + 0.9)})
        elif who and QUESTION.search(l["text"]) and (seed + i) % 2 == 0:
            actions.append({"who": who, "type": "shrug", "t0": l["e"] - 0.8, "t1": l["e"]})
        elif who and emo in ("mysterious", "whisper"):
            actions.append({"who": who, "type": "look_around", "t0": l["s"], "t1": l["e"]})
        elif who and (seed + i) % 4 == 1:
            actions.append({"who": who, "type": "point", "t0": l["s"] + 0.3, "t1": min(l["e"], l["s"] + 1.6)})
        for other in cast:   # listeners react
            if other["id"] == who:
                continue
            if emo in ("surprised", "scared"):
                emotions.append({"who": other["id"], "t0": l["s"] + 0.3, "t1": l["e"] + 0.3, "emo": emo})
            elif emo in ("happy", "excited") and (seed + i) % 2 == 0:
                actions.append({"who": other["id"], "type": "nod", "t0": l["s"] + 0.4, "t1": l["s"] + 1.4})
            elif emo == "sad":
                emotions.append({"who": other["id"], "t0": l["s"] + 0.5, "t1": l["e"], "emo": "sad"})
        # (while the narrator speaks the cast just lives: breathing, small weight shifts, looking at each other;
        # no posing. What the narration describes is shown by the camera and the story visuals.)
    tail = lines[-1]["e"] if lines else 0
    last_emo = lines[-1]["emotion"] if lines else ""
    if last_emo in ("happy", "excited") and total - tail > 0.4:
        # one short celebration by whoever spoke last (or the first of the cast), not everyone jumping to the end
        star = lines[-1]["who"] or (cast[0]["id"] if cast else None)
        if star:
            actions.append({"who": star, "type": "jump", "t0": tail + 0.05, "t1": min(total, tail + 1.25)})
        friend = next((c["id"] for c in cast if c["id"] != star), None)
        if friend:
            actions.append({"who": friend, "type": "wave", "t0": tail + 0.2, "t1": min(total, tail + 1.4)})

    rides, events_on, states = _with_things_after(with_things, cast, placed[0], actions, total, lines)
    # the script's gestures and faces come first: an automatic gesture that would clash with one is left out
    if act["gestures"]:
        actions = [a for a in actions if a.get("thing") or not any(g["who"] == a["who"] and a["t0"] < g["t1"]
                                                                   and g["t0"] < a["t1"] for g in act["gestures"])]
        actions += act["gestures"]
    emotions[:0] = act["faces"]

    # shots
    shots: list[dict] = []
    est_end = min(max(1.8, lines[0]["e"] if lines else total), 3.2, total)
    shots.append({"kind": "establish", "t0": 0.0, "t1": est_end})
    kinds = ["close", "ots", "two", "close", "two", "ots"]
    for i, l in enumerate(lines):
        t0 = max(0.0, l["s"] - 0.12)
        if t0 < shots[-1]["t0"] + MIN_SHOT:
            continue
        cam = act["camera"].get(i)
        if cam and cam["shot"] != "thing":   # the shot the script asked for (a thing's shot is cut in by _story)
            on = cam.get("on") or l["who"] or (cast[0]["id"] if cast else None)
            other = cam.get("with") or next((c["id"] for c in cast if c["id"] != on), None)
            kind = {"close": "close", "two": "two", "over_shoulder": "ots", "wide": "wide", "high": "high"}[cam["shot"]]
            if kind in ("two", "ots") and not other:
                kind = "close"
            shots.append({"kind": kind, "t0": t0, "target": on, "other": other, "asked": True})
            continue
        if l["who"] and len(cast) > 1:
            other = next((c["id"] for c in cast if c["id"] != l["who"]), None)
            k = kinds[(seed + i) % len(kinds)]
            shots.append({"kind": k, "t0": t0, "target": l["who"], "other": other})
        elif l["who"]:
            shots.append({"kind": "close" if i % 2 else "wide", "t0": t0, "target": l["who"]})
        else:
            # the narrator: the place itself, not people posing. A slow sweep across the set, the camera rising
            # over it, or (outdoors) a look at the place's main view; what the words name cuts in on top (_story)
            narr = sum(1 for s in shots if s["kind"] in NARRATION)
            view = _sets.FOCUS.get(str(world.get("preset") or "")) if str(world.get("preset") or "") not in _sets.INDOOR else None
            kinds_n = ["scenic", "landmark", "high"] if view else ["scenic", "high"]
            k = kinds_n[(narr + seed) % len(kinds_n)]
            shots.append({"kind": k, "t0": t0, "narr": True, **({"at": view} if k == "landmark" else {})})
    if last_emo in ("happy", "excited") and total - tail > 1.0 and tail - shots[-1]["t0"] >= MIN_SHOT:
        shots.append({"kind": "pull", "t0": tail})
    for i, s in enumerate(shots):
        s["t1"] = shots[i + 1]["t0"] if i + 1 < len(shots) else total
        s["t0"], s["t1"] = round(s["t0"], 3), round(s["t1"], 3)
    shots = [s for s in shots if s["t1"] - s["t0"] > 0.05]

    _keep_on_set(shots, cast)
    # what the narration talks about, on screen at the word (studio/anim3d/story.py, web/studio3d/story.js)
    # the show's characters who are not in this scene, in case a line names one (a thought bubble shows them)
    here_names = {c["name"].lower() for c in cast}
    absent = [{"id": re.sub(r"\W+", "_", str(c.get("name", "")).lower()).strip("_") or "x", "name": c["name"],
               "design": toon.design_for(c, fmt)}
              for c in (series.get("characters") or [])[:12] if c.get("name") and c["name"].lower() not in here_names]
    story, shots = _story(sc, cast, lines, spans, words, total, shots, emotions, actions, world, act, series, placed,
                          absent)
    for p in story["props"]:   # what the characters do to things: its moves (in a hand, put down, thrown) and events
        if p["id"] in states:
            p["states"] = states[p["id"]]
        if p["id"] in events_on:
            p.setdefault("events", []).extend(events_on[p["id"]])
        if p["name"] in SEAT_THINGS and any(r["prop"] == p["id"] for r in rides):   # a seat: big enough, facing us
            p["scale"] = max(float(p.get("scale") or 1), SEAT_THINGS[p["name"]])
            p["seat_thing"] = True
            p.pop("model", None)
        elif any(r["prop"] == p["id"] for r in rides):   # a boat or vehicle people get into is big enough for them
            # as big as its biggest rider needs (animals are built bigger than children)
            by_c = {c["id"]: c for c in cast}
            need = max((float((by_c.get(r["who"]) or {}).get("design", {}).get("scale") or 0.8)
                        * (1.3 if (by_c.get(r["who"]) or {}).get("design", {}).get("type") == "animal" else 1.0)
                        for r in rides if r["prop"] == p["id"]), default=0.8) / 0.8
            grow = max(1.0, min(1.2 if p["name"] == "bus" else 1.8, need)) if p["name"] in VEHICLES else 1.0
            p["scale"] = max(float(p.get("scale") or 1), round(RIDE_SCALE.get(p["name"], 2.0) * grow, 2))
            if p["name"] in VEHICLES:   # drawn (clear glass, open sides) rather than the library model: riders show
                p.pop("model", None)
                p["ridden"] = True
                # where the place has a road that runs away from the camera, it drives off down the road
                if str(world.get("preset") or "") in ROAD_AWAY or journey:
                    p["away"] = True   # turned along the road: its back half a length behind the actors
                    p["z"] = round(min(float(p.get("z") or -2.8), -1.6 - VEHICLE_LEN.get(p["name"], 2.0) * p["scale"] / 2), 2)
    time_events = _time_events(lines, words, total)
    # someone arriving later, or walking off: a wide shot, so we see them come in or go
    comings = [{"kind": "wide", "t0": w["t0"] + 0.3, "t1": min(total, w["t1"] + 0.4)}
               for c in cast for w in c.get("walk", []) if (w["kind"] == "in" and w["t0"] > 1.0) or w["kind"] == "out"]
    asked = [s for s in shots if s.get("asked")]
    comings = [w for w in comings if not any(min(w["t1"], a["t1"]) - max(w["t0"], a["t0"]) > 0.4 for a in asked)]
    if comings:   # (a shot the script asked for wins over these)
        shots = _overlay(shots, comings, total)

    shots = _camera_rules(shots, lines, cast, words, total, emotions)   # group shots, reactions, no long still shots
    ridden = {p["id"] for p in story["props"] if p.get("ridden")}
    if ridden:   # getting into a vehicle and driving off: a wide shot, so we see them climb in and go
        t_in = min(r["t0"] for r in rides if r["prop"] in ridden)
        shots = _overlay(shots, [{"kind": "wide", "t0": round(max(0.0, t_in - 0.2), 2), "t1": total}], total)
    if journey:   # from the journey's start the camera travels with them
        shots = _journey_shots(shots, journey)

    # rain, snow or a storm over the whole scene
    have ={f["name"] for f in story.get("fx", [])}
    story["fx"] = story.get("fx", []) + [f for f in _sets.weather_fx(world, total) if f["name"] not in have]
    night = world["mood"] in ("night", "dark") or world.get("time") in ("night", "midnight")
    # real models from the library (studio/anim3d/models.py) for the place's trees, rocks and plants
    kit = str(world.get("preset") or "")
    lib = _models.world_set(kit, kit in _sets.INDOOR)
    if lib:
        world = dict(world, lib=lib)
    need = [i for ids in lib.values() for i in ids] + [p["model"] for p in story.get("props", []) if p.get("model")]
    need += [d["model"] for d in world.get("design") or [] if d.get("model")]   # a new kind of place's things
    w, h = size
    return {
        "w": w, "h": h, "fps": fps, "duration": round(total, 3), "seed": seed,
        "world": world,
        "models": _models.spec_models(need),   # loaded by the runtime before the place is built
        # what the script's acting asked for: done, and left out (with why), for "What's on screen"
        "acting": {"done": act["done"], "dropped": act["dropped"]},
        "rides": rides,               # who sits in a boat from when (and rows it)
        "journey": journey,           # setting off down a road to a far place (roadmap Step 2)
        "time_events": time_events,   # night falls, morning comes, "a few days later", "suddenly"
        # the learned movements this scene plays (the Motion Vault, studio/anim3d/motions.py): name -> key poses
        "motions": {a["name"]: _motions.recipe(a["name"]) for a in actions
                    if a.get("type") == "motion" and _motions.recipe(a["name"])},
        "cast": [{"id": c["id"], "name": c["name"], "design": c["design"], "x": c["x"], "z": c["z"], "yaw": c["yaw"],
                  "walk": c.get("walk") or [], "show": c.get("show"), "hide": c.get("hide"), "night_rim": night}
                 for c in cast],
        "lines": [{"who": l["who"], "s": l["s"], "e": l["e"]} for l in lines],
        "words": spoken, "actions": actions, "emotions": emotions, "shots": shots, "story": story,
        "fov": 36 if aspect == "16:9" else 50,
        # the series' own look ("real" film finish, or "toon"), else the format's (real for every format)
        "render_style": "toon" if series.get("look") == "toon" else "cinematic" if series.get("look") == "real"
                        else fmt.get("render_style", "cinematic"),
        # the camera finish (depth of field, glow, film grade): PEAKCUT_3D_FINISH=0 turns it off on slow machines
        "finish": os.environ.get("PEAKCUT_3D_FINISH", "1") != "0",
    }


def _keep_on_set(shots: list, cast: list) -> None:
    """A shot never points at someone who has not walked in yet, or has already left."""
    for sh in shots:
        here = [c["id"] for c in cast if blocking.visible_at(c, sh["t0"] + 0.3)]
        if not here:
            continue
        for key in ("target", "other"):
            if sh.get(key) and sh[key] not in here:
                rest = [i for i in here if i != sh.get("target" if key == "other" else "other")]
                if rest:
                    sh[key] = rest[0]
                elif key == "other":
                    sh.pop("other")
                else:
                    sh["kind"] = "wide"
                    sh.pop("target")


def _story(sc: dict, cast: list, lines: list, spans: list, words: list, total: float, shots: list,
           emotions: list, actions: list, world: dict | None = None, act: dict | None = None,
           series: dict | None = None, placed: tuple | None = None, absent: list | None = None) -> tuple[dict, list]:
    """Props, sky effects, looks and cut-in shots for the things the scene's lines talk about."""
    vault = _props.lexicon(series)   # the series' own things (Prop Vault) are listened for too
    cues = storyfx.find_cues(sc.get("lines", []), spans, words, total, vault)
    fx, looks, extra = [], [], []
    act = act or {"setup": {"things": []}, "looks": [], "camera": {}, "dropped": []}
    # the things standing in the place from the start were made before the walks (build_spec: _place_things)
    props, setup_ids = (placed[0], placed[1]) if placed else _place_things(sc, act, cast, total, series, vault)
    # someone named in a line, by name in any script ("Chiki", "चिकी") or by what they are ("बंदर" is Chiki the
    # monkey): a short close-up of them at that word, and they react
    mentions = 0
    looks_named: list = []
    for l in lines:
        if mentions >= 3:
            break
        for w in words:
            if not (l["s"] - 0.05 <= float(w["s"]) <= l["e"] + 0.05):
                continue
            c = _who_is_named(w.get("w", ""), cast, l["who"])
            if c is None or not blocking.visible_at(c, l["s"] + 0.3):
                continue
            tm = float(w["s"])
            host = next((s for s in shots if s["t0"] <= tm < s["t1"]), None) if tm + 1.6 <= total else None
            if host and host["kind"] == "establish" and tm < host["t0"] + MIN_SHOT:
                tm = host["t0"] + MIN_SHOT   # named in the first moments: the opening view first, then them
            if not host or host.get("asked") or tm + 1.6 > total:   # (a shot the script chose stays)
                continue
            rt0, rt1 = round(tm, 3), round(tm + 1.6, 3)
            if rt0 - host["t0"] < MIN_SHOT:
                rt0, rt1 = host["t0"], round(host["t0"] + 1.6, 3)
            if host["t1"] - rt1 < MIN_SHOT:
                rt1 = host["t1"]
            if not (rt1 - rt0 >= MIN_SHOT and (rt0 == host["t0"] or rt0 - host["t0"] >= MIN_SHOT)
                    and (rt1 == host["t1"] or host["t1"] - rt1 >= MIN_SHOT)):
                continue
            # framed from the speaker's side: the one named turns to whoever said it, so we see their face
            extra.append({"kind": "close", "t0": rt0, "t1": rt1, "target": c["id"], "named": True,
                          **({"other": l["who"]} if l["who"] else {})})
            # for the moment the camera is on them, they look out towards it, as if called
            looks_named.append({"t0": rt0, "t1": rt1, "at": [round(c.get("x", 0.0), 2), 1.4, 10.0], "who": [c["id"]]})
            if l["who"]:   # someone says their name: they nod back (the narrator naming them needs no gesture)
                actions.append({"who": c["id"], "type": "nod", "t0": rt0 + 0.2, "t1": min(rt1, rt0 + 1.2)})
            mentions += 1
            break
    _absent_named(absent or [], cast, lines, words, total, props, extra, looks)
    script_looks, script_extra = _script_looks(act, cast, lines, total, setup_ids, cues, vault)
    extra += script_extra
    if not cues and not extra:
        return {"props": props, "fx": [], "looks": script_looks + looks_named}, shots
    xs = [c["x"] for c in cast] or [0.0]
    cx = sum(xs) / len(xs)
    ids = [c["id"] for c in cast]
    cast_kinds = set().union(*(_kinds_of(c) for c in cast)) if cast else set()
    free = [cx - 3.0, cx + 3.0, cx]          # spots in front of the cast for things nobody in particular names
    lo, hi = min(xs), max(xs)
    from studio.anim3d.sets import INDOOR
    indoor = (world or {}).get("preset") in INDOOR
    for k, c in enumerate(cues):
        li = c["line"]
        who = lines[li]["who"] if 0 <= li < len(lines) else None
        t0, t1 = c["t0"], c["t1"]
        others = [i for i in ids if i != who]
        if c["kind"] == "place":
            _named_place(c, k, who, others, ids, cast, cx, lo, hi, world or {}, total, props, looks, extra, actions)
            continue
        if c["kind"] == "prop" and c["name"] in cast_kinds:
            continue   # "बंदर" with Chiki the monkey here: the camera goes to Chiki (above), no second monkey appears
        if c["kind"] == "prop" and c["name"] in setup_ids and c["how"] != "bubble":
            # already standing in the place (the scene's setup): the camera goes to it, and everyone looks
            pid0 = setup_ids[c["name"]]
            for p0 in props:   # what the words say happens to it (the door opens, the bananas sway) happens to it
                if p0["id"] == pid0 or p0["id"].startswith(pid0.rsplit("_", 1)[0] + "_"):
                    if c.get("events"):
                        p0.setdefault("events", []).extend(e for e in c["events"] if e not in p0.get("events", []))
            extra.append({"kind": "insert", "t0": c["t0"] + 0.15, "t1": min(total, c["t0"] + 2.0), "target": pid0})
            looks.append({"t0": c["t0"] + 0.1, "t1": min(c["t1"], c["t0"] + 2.6), "prop": pid0, "who": ids})
            continue
        if c["kind"] == "prop":
            pid = f"prop{k}"
            if c["how"] == "bubble" and who:
                props.append({"id": pid, "name": c["name"], "how": "bubble", "t0": t0, "t1": t1, "x": 0, "z": 0, "who": who})
                extra.append({"kind": "bubble", "t0": t0 - 0.1, "t1": min(t1, t0 + 2.6), "target": who})
                if others:
                    looks.append({"t0": t0 + 0.2, "t1": min(t1, t0 + 2.4), "prop": pid, "who": others})
                continue
            big = c["name"] in ("car", "bicycle", "boat", "rocket", "horse", "elephant", "auto", "bus", "tractor",
                                "cart", "scooter")
            if who:   # on the outer side of whoever names it, a little in front: never between the characters
                me = next(x for x in cast if x["id"] == who)
                out = -1 if me["x"] <= cx else 1
                x = (lo if out < 0 else hi) + out * (2.6 if big else 1.7)
            else:
                x = free.pop(0) if free else cx
            how, p_t0 = c["how"], t0
            if c.get("place") == "tree":   # hanging on a tree: it was there all along, the words point to it
                how, p_t0 = "hang", 0.0
            elif c.get("place") == "hand" and who:   # held by whoever says it
                how = "hand"
            z = 2.2 if big else 1.6
            water_z = WATER_Z.get(str((world or {}).get("preset") or ""))
            if c["name"] == "boat" and water_z is not None:   # a boat in a place with water floats on it
                how, z = "set", water_z
            prop_spec = {"id": pid, "name": c["name"], "how": how, "t0": p_t0, "t1": t1, "x": round(x, 2),
                         "z": z, "who": who}
            for k2 in ("color", "scale", "events"):
                if k2 in c:
                    prop_spec[k2] = c[k2]
            if c.get("in") and how not in ("hand", "hang"):
                prop_spec["in_thing"] = c["in"]   # put in or on its container below
            prop_spec.update(_props.look_of(series, c["name"]))   # its model, or its shapes (Prop Vault)
            props.append(prop_spec)
            for j in range(1, int(c.get("count") or 1)):   # "तीन केले": the others beside it
                props.append(dict(prop_spec, id=f"{pid}_{j}", x=round(x + (j % 2 * 2 - 1) * 0.45 * ((j + 1) // 2), 2),
                                  z=round(prop_spec["z"] - 0.25 * ((j + 1) // 2), 2)))
            show_at = t0 + (0.7 if how == "drive" else 0.15)
            if how == "hand":   # held: a close-up of who holds it, with the thing in their hand (not from behind them)
                extra.append({"kind": "medium", "t0": show_at, "t1": min(total, show_at + 2.0), "target": who, "asked": True})
            else:
                extra.append({"kind": "insert", "t0": show_at, "t1": min(total, show_at + (2.2 if how == "fly" else 1.8)),
                              "target": pid})
            looks.append({"t0": t0 + 0.1, "t1": min(t1, t0 + 2.6), "prop": pid, "who": ids})
            for o in others:
                emotions.append({"who": o, "t0": t0 + 0.2, "t1": min(t1, t0 + 1.8), "emo": "surprised"})
        else:
            if indoor and (c["name"] in storyfx.SKY_FX or c["name"] in ("rain", "snowfall")):
                continue   # inside a train or a room the rain is heard (studio/sfx.py), not falling through the ceiling
            f = {"name": c["name"], "t0": t0, "t1": t1}
            if "color" in c:
                f["color"] = c["color"]   # blue sparkles, golden fireworks
            if c["name"] == "sparkles":
                f["who"] = who
            fx.append(f)
            if c["name"] in storyfx.SKY_FX:
                extra.append({"kind": "sky", "t0": max(0.0, t0 - 0.1), "t1": min(total, t0 + 2.5)})
                # up and towards the camera's side, so the faces show, lifted in wonder
                looks.append({"t0": t0, "t1": min(total, t0 + 3.0), "at": [round(cx, 2), 9.0, 12.0], "who": ids})
                for o in others:
                    emotions.append({"who": o, "t0": t0 + 0.2, "t1": min(total, t0 + 2.2), "emo": "surprised"})
                if who:
                    actions.append({"who": who, "type": "point", "t0": t0, "t1": min(total, t0 + 1.6)})
    _into_containers(props, series)
    return {"props": props, "fx": fx, "looks": script_looks + looks_named + looks}, _overlay(shots, extra, total)


def _absent_named(absent: list, cast: list, lines: list, words: list, total: float, props: list, extra: list,
                  looks: list) -> None:
    """Someone of the show named in a line but not in this scene ("काश राजू यहाँ होता"): a small figure of them in
    a thought bubble over the one who says it, for a few seconds, and the others look up at it. At most two."""
    shown = 0
    for a in absent:
        if shown >= 2:
            break
        sk = _skeleton(a["name"])
        if len(sk) < 3:
            continue
        hit = None
        for l in lines:
            for w in words:
                if l["s"] - 0.05 <= float(w["s"]) <= l["e"] + 0.05 and _skeleton(storyfx._key(w.get("w", ""))) == sk:
                    hit = (l, float(w["s"]))
                    break
            if hit:
                break
        if not hit:
            continue
        l, tm = hit
        who = l["who"] or (cast[0]["id"] if cast else None)
        if not who or tm + 1.0 > total:
            continue
        t0, t1 = round(tm, 3), round(min(total, tm + 3.4), 3)
        pid = f"dream_{a['id']}"
        props.append({"id": pid, "name": "figure", "how": "bubble", "t0": t0, "t1": t1, "x": 0, "z": 0, "who": who,
                      "figure": a["design"], "figure_name": a["name"]})
        extra.append({"kind": "bubble", "t0": max(0.0, t0 - 0.1), "t1": min(t1, t0 + 2.6), "target": who})
        others = [c["id"] for c in cast if c["id"] != who]
        if others:
            looks.append({"t0": t0 + 0.2, "t1": min(t1, t0 + 2.4), "prop": pid, "who": others})
        shown += 1


def _into_containers(props: list, series: dict | None) -> None:
    """A thing said to be in or on another ("आम टोकरी में", "the key on the table") sits in or on it: on the
    container already in the scene, else on one that appears with it. A dropped thing falls into it; nothing rolls
    away out of a basket."""
    from studio.anim3d import story as _story
    on_count: dict = {}
    for p in list(props):
        want = p.pop("in_thing", None)
        if not want:
            continue
        box = next((q for q in props if q is not p and q.get("name") == want
                    and q.get("how") not in ("bubble", "far", "hand", "fly", "drive")), None)
        if box is None:
            box = {"id": f"{p['id']}_holder", "name": want, "how": "set" if want in SEAT_THINGS or want == "table" else "pop",
                   "t0": p["t0"], "t1": p["t1"], "x": p["x"], "z": p["z"], "who": p.get("who")}
            box.update(_props.look_of(series, want))
            props.insert(props.index(p), box)
        k = on_count.get(box["id"], 0)
        on_count[box["id"]] = k + 1
        p.update(on=box["id"], on_how=_story.CONTAINERS.get(want, "on"), on_k=k, x=box["x"], z=box["z"],
                 t0=max(p["t0"], box["t0"]), t1=min(p["t1"], box["t1"]) if box["t1"] > p["t0"] else p["t1"])
        if p.get("how") in ("drive", "fly", "float"):
            p["how"] = "pop"


# ---------------------------------------------------------------- the script's setup and looks (acting.py)
def _setup_things(act: dict, cast: list, total: float, props: list, series: dict | None = None, vault: list | None = None, world: dict | None = None) -> dict:
    """The things the scene's setup puts in the place, standing there from the start (no entrance), with their
    colour, number and size. Returns {thing name: prop id} so a line naming one cuts to it instead of adding
    another."""
    xs = [c["x"] for c in cast] or [0.0]
    lo, hi, cx = min(xs), max(xs), sum(xs) / len(xs)
    by_name = {c["name"].lower(): c for c in cast}
    out: dict[str, str] = {}
    for k, th in enumerate(act["setup"].get("things") or []):
        text = str(th.get("thing") or "")
        m = storyfx.thing_named(text, vault)
        if not m or m[1] != "prop":
            act.setdefault("dropped", []).append(f"setup: {text} (no 3D design for it yet)")
            continue
        name = m[0]
        if name in out and not th.get("count"):   # the same thing listed twice: one is enough
            continue
        mods = storyfx._modifiers([storyfx._key(w) for w in f"{th.get('color') or ''} {th.get('size') or ''} {text}".split()])
        where = str(th.get("where") or "").lower()
        if where.startswith("at:"):   # an exact spot (a boat on the water)
            try:
                x, z = (float(v) for v in where[3:].split(","))
            except ValueError:
                x, z = hi + 2.3, -1.0
        elif where.startswith("near "):
            who = by_name.get(where[5:].strip())
            x, z = ((who["x"] + (1.4 if who["x"] >= cx else -1.4)), who["z"] + 0.7) if who else (cx + 2.4, -1.0)
        else:
            x, z = {"left": (lo - 2.3, -1.0), "right": (hi + 2.3, -1.0), "center": (cx + 0.6, -2.6),
                    "back": (cx - 0.8, -3.2), "front-left": (lo - 1.4, 1.9), "front-right": (hi + 1.4, 1.9)}.get(where, (hi + 2.3, -1.0))
        try:
            n = max(1, min(5, int(th.get("count") or 1)))
        except (TypeError, ValueError):
            n = 1
        for j in range(n):
            pid = f"set{k}_{j}"
            is_tree_hang = where in ("on_tree", "tree", "on tree", "on the tree") or (
                name != "tree" and (bool(HANG_WORDS.search(where)) or bool(HANG_WORDS.search(text)))
            )
            how = "hang" if is_tree_hang else "set"
            water_z = WATER_Z.get(str((world or {}).get("preset") or ""))
            pz = z
            if name == "boat" and water_z is not None and not where.startswith(("at:", "in_hand:")):
                how, pz = "set", water_z
            if how == "hang" and th.get("_acted"):   # to be picked: on a tree beside them, within reach
                x, pz = x, round(min(-1.2, pz - 1.0), 2)
            holder = by_name.get(where.split(":", 1)[1].strip()) if where.startswith("in_hand:") else None
            if holder:
                how = "hand"
            p = {"id": pid, "name": name, "how": how, "t0": 0.0, "t1": total, "who": holder["id"] if holder else None,
                 "x": round(x + (j % 3 - 1) * 0.55 * (1 if j else 0), 2), "z": round(pz - (j // 3) * 0.5, 2)}
            p.update({k2: mods[k2] for k2 in ("color", "scale") if k2 in mods})
            p.update(_props.look_of(series, name))
            props.append(p)
            out.setdefault(name, pid)
        act.setdefault("done", []).append(f"setup: {text}")
    return out


def _script_looks(act: dict, cast: list, lines: list, total: float, setup_ids: dict, cues: list, vault: list | None = None):
    """The looks the script asks for (at someone, at a thing), and the cut-in shots it asks for on a thing."""
    spot = {c["id"]: [round(c["x"], 2), 1.4, round(c["z"], 2)] for c in cast}
    said = {c["name"]: f"prop{k}" for k, c in enumerate(cues) if c["kind"] == "prop"}

    def thing_id(text):
        m = storyfx.thing_named(str(text or ""), vault)
        return (setup_ids.get(m[0]) or said.get(m[0])) if m else None

    looks, extra = [], []
    for lk in act.get("looks") or []:
        one = {"t0": lk["t0"], "t1": lk["t1"], "who": lk["who"]}
        if lk.get("at_who") in spot:
            one["at"] = spot[lk["at_who"]]
        elif thing_id(lk.get("thing")):
            one["prop"] = thing_id(lk.get("thing"))
        else:
            continue
        looks.append(one)
    for i, cam in (act.get("camera") or {}).items():
        if cam.get("shot") == "thing" and i < len(lines):
            pid = thing_id(cam.get("thing"))
            if pid:
                l = lines[i]
                extra.append({"kind": "insert", "t0": max(0.0, l["s"] - 0.1), "t1": min(total, max(l["e"], l["s"] + 2.2)),
                              "target": pid})
            else:
                act.setdefault("dropped", []).append(f"camera on {cam.get('thing')} (not in the scene)")
    return looks, extra

# ---------------------------------------------------------------- camera rules (plan 14, Stage 4)
GROUP = re.compile(r"^(?:सब|सभी|सबको|सबने|सबका|सबकी|तीनों|दोनों|चारों|पाँचों|दोस्तों|साथियों|everyone|everybody|all|guys|friends)$", re.I)
KEEP = ("insert", "sky", "bubble", "landmark", "scenic", "high", "establish", "pull")   # shots the rules never cut into


def _camera_rules(shots: list, lines: list, cast: list, words: list, total: float, emotions: list) -> list:
    """Three habits of a real editor:
    - "सब", "तीनों दोस्त", "everyone": a wide shot of the group at that word;
    - after a surprising or exciting line, a moment on a listener's face (their reaction);
    - no shot of people talking lasts more than about 6 seconds: it changes angle (close, two-shot, over the
      shoulder) the way a conversation is cut.
    A shot the script asked for, a cut to a thing, the sky, a place or the narrator's views are left as they are."""
    if len(cast) < 2:
        return _no_long_shots(shots)
    protected = [s for s in shots if s["kind"] in KEEP or s.get("asked") or s.get("named")]

    def free(t0, t1):
        return t1 - t0 >= 1.0 and not any(min(t1, p["t1"]) - max(t0, p["t0"]) > 0.15 for p in protected)

    extra, groups, reacts = [], 0, 0
    for w in words:   # 1. the group, at its word
        if groups >= 2:
            break
        if GROUP.match(storyfx._key(w.get("w", ""))):
            t0 = float(w["s"])
            if t0 > MIN_SHOT and free(t0, min(total, t0 + 2.2)):
                extra.append({"kind": "wide", "t0": t0, "t1": min(total, t0 + 2.2), "group": True})
                groups += 1
    for l in lines:   # 2. a listener's reaction at the end of a surprising line
        if reacts >= 3 or not l["who"] or l["e"] - l["s"] < 3.2:
            continue
        if not (EMPHASIS.search(l["text"]) or l["emotion"] in ("surprised", "excited", "scared", "shocked")):
            continue
        me = next((c for c in cast if c["id"] == l["who"]), None)
        others = [c for c in cast if c["id"] != l["who"] and blocking.visible_at(c, l["e"] - 0.6)]
        if not me or not others:
            continue
        o = min(others, key=lambda c: abs(c["x"] - me["x"]))
        t0, t1 = l["e"] - 1.3, l["e"]
        if free(t0, t1) and not any(min(t1, e["t1"]) - max(t0, e["t0"]) > 0 for e in extra):
            extra.append({"kind": "close", "t0": round(t0, 3), "t1": round(t1, 3), "target": o["id"], "other": l["who"],
                          "react": True})
            emo = "surprised" if l["emotion"] in ("surprised", "scared", "shocked") else "happy"
            emotions.append({"who": o["id"], "t0": round(t0, 3), "t1": round(t1 + 0.3, 3), "emo": emo})
            reacts += 1
    if extra:
        shots = _overlay(shots, extra, total)
    return _no_long_shots(shots)


def _no_long_shots(shots: list, longest: float = 6.5, piece: float = 4.5) -> list:
    """A shot of people talking longer than `longest` seconds changes angle every `piece` seconds."""
    turn = {"close": ["close", "two", "ots"], "ots": ["ots", "close", "two"], "two": ["two", "close", "ots"],
            "wide": ["wide", "two", "close"]}
    out = []
    for s in shots:
        span = s["t1"] - s["t0"]
        if s["kind"] not in turn or s.get("asked") or s.get("narr") or span <= longest or not s.get("target"):
            out.append(s)
            continue
        n = max(2, int(round(span / piece)))
        cuts = [round(s["t0"] + span * k / n, 3) for k in range(n + 1)]
        for k in range(n):
            kind = turn[s["kind"]][k % 3]
            if kind in ("two", "ots") and not s.get("other"):
                kind = "close"
            out.append({**s, "kind": kind, "t0": cuts[k], "t1": cuts[k + 1]})
    return out


# ---------------------------------------------------------------- acting with things (plan 14, Stage 5)
def _place_things(sc: dict, act: dict, cast: list, total: float, series: dict | None, vault: list, world: dict | None = None) -> tuple:
    """The things standing in the place from the start: the script's setup, what the setting names ("पुराने लकड़ी के
    दरवाज़े के सामने"), and what the scene before left here. Returns (props, {thing name: prop id})."""
    st0 = sc.get("set") if isinstance(sc.get("set"), dict) else {}
    have = {storyfx.thing_named(str(t.get("thing") or ""), vault) for t in act["setup"].get("things") or []}
    for text in [sc.get("setting", ""), st0.get("place", ""), st0.get("location_name", "")] + list(st0.get("landmarks") or []):
        m = storyfx.thing_named(str(text or ""), vault)
        if m and m[1] == "prop" and m not in have:
            have.add(m)
            act["setup"].setdefault("things", []).append({"thing": m[0], "where": "back"})
    props: list = []
    setup_ids = _setup_things(act, cast, total, props, series, vault, world)
    for k, c0 in enumerate(sc.get("_carry") or []):   # left here by the scene before, in the same place
        if c0.get("name") and c0["name"] not in setup_ids:
            pid = f"carry{k}"
            props.append(dict(c0, id=pid, t0=0.0, t1=total, who=None))
            setup_ids[c0["name"]] = pid
    return props, setup_ids


NEED_HAND = {"hold", "eat", "peel", "throw", "read", "bat"}   # these use the thing in the character's hand
DEFAULT_THING = {"read": "book", "cook": "pot", "bat": "bat", "kick": "ball"}   # the thing when none is named
# vehicles people get into (web/studio3d/story.js draws them with clear glass or open sides, so who sits inside shows)
VEHICLES = {"car", "auto", "bus", "tractor", "cart", "scooter", "bicycle"}
ROAD_AWAY = {"city_street", "highway", "bus_stop", "village"}   # places whose road runs away from the camera
VEHICLE_LEN = {"car": 2.2, "auto": 1.7, "bus": 4.4, "tractor": 1.6, "cart": 2.8, "scooter": 1.2, "bicycle": 1.3}   # as drawn
SEAT_THINGS = {"bench": 1.3, "chair": 1.2, "sofa": 1.4, "stool": 1.2, "log": 1.4, "charpai": 1.4}   # thing -> size
RIDE_SCALE = {"boat": 2.8, "car": 2.0, "auto": 1.9, "bus": 2.0, "tractor": 1.9, "cart": 1.9, "scooter": 1.5, "bicycle": 1.45}
HANG_WORDS = re.compile(r"पेड़|पेड़ों|पेड|डाल|tree|branch|लटक|hang", re.I)


def _acted_things_into_setup(act: dict, cast: list, world: dict) -> None:
    """A thing a character picks, holds, eats, opens or sits on, that is not in the place yet, is put near them
    (on a tree for picking when its line says it hangs; on the water for a boat)."""
    names = {c["id"]: c["name"] for c in cast}
    known = {str(t.get("thing") or "").lower() for t in act["setup"].get("things") or []}
    for th in act.get("things") or []:
        text = str(th.get("thing") or th.get("target") or DEFAULT_THING.get(th["act"], "")).strip()
        if not text or th.get("to") or text.lower() in known or th["act"] in ("give", "row", "clap", "fall", "hide", "sleep", "travel"):
            continue
        if text.lower() in ("ground", "away", "floor"):
            continue
        known.add(text.lower())
        where = f"near {names.get(th['who'], '').lower()}"
        if th["act"] == "pick" and HANG_WORDS.search(str(th.get("line_text") or "")):
            where = "on_tree"
        named = (storyfx.thing_named(text) or [None])[0]
        if th["act"] == "board" and named not in VEHICLES:   # a boat to get into floats on the water of the place
            where = f"at:{round(cast[0]['x'] if cast else 0, 2)},{WATER_Z.get(str(world.get('preset') or ''), -8.0)}"
        elif th["act"] == "sit" and named in SEAT_THINGS:   # a seat stands just behind them, to sit on facing us
            mid = sum(c["x"] for c in cast) / max(1, len(cast)) if cast else 0.0
            where = f"at:{round(mid, 2)},-1.9"
        elif th["act"] in ("board", "drive") and named in VEHICLES:   # a vehicle stands behind them, ready to leave
            mid = sum(c["x"] for c in cast) / max(1, len(cast)) if cast else 0.0
            where = f"at:{round(mid + (0.8 if mid >= 0 else -0.8), 2)},-2.8"
        if th["act"] in NEED_HAND:
            where = f"in_hand:{names.get(th['who'], '').lower()}"
        act["setup"].setdefault("things", []).append({"thing": text, "where": where, "_acted": True})


def _thing_pid(props: list, text) -> str | None:
    """The prop a thing named in the acting stands for ("banana", "the old door")."""
    m = storyfx.thing_named(str(text or ""))
    name = m[0] if m else None
    for p in props:
        if name and p["name"] == name:
            return p["id"]
        if str(p["name"]).startswith("vault:") and str(text or "").lower() in str(p["name"]).lower():
            return p["id"]
    return None


def _with_things_moves(act: dict, cast: list, lines: list, props: list, world: dict) -> list:
    """Before the walks are planned: walk to the thing (to pick it, open it, sit on it, board the boat), run,
    and come in or go out through a door. Returns the actions to finish once the walks are known."""
    by_id = {c["id"]: c for c in cast}
    pos = {p["id"]: p for p in props}
    out = []
    for th in act.get("things") or []:
        c = by_id.get(th["who"])
        if not c:
            continue
        pid = _thing_pid(props, th.get("thing") or th.get("target"))
        th = dict(th, pid=pid)
        p = pos.get(pid)
        moves = lines[th["line"]].setdefault("moves", []) if 0 <= th["line"] < len(lines) else []
        if th["act"] == "give" and th.get("to") in by_id:   # handing over: walk up to who takes it
            r = by_id[th["to"]]
            side = -1 if r["x"] >= c["x"] else 1
            moves.append({"who": c["id"], "act": "to_point", "to": [round(r["x"] + side * 1.05, 2), r["z"]], "t": th["t"]})
            th["walks"] = True
        elif th["act"] == "enter_through" and p:
            c["enter_from"] = [p["x"], p["z"]]   # the blocking planner brings them in through it
            moves.append({"who": c["id"], "act": "walk_in", "t": th["t"]})
        elif th["act"] == "exit_through" and p:
            c["exit_to"] = [p["x"], p["z"]]
            moves.append({"who": c["id"], "act": "walk_out", "t": th["t"]})
        elif p and th["act"] in ("walk_to", "run", "pick", "open", "push", "sit", "climb", "board", "put", "close", "kick",
                                 "cook") and p.get("how") != "hand":
            side = -1 if p["x"] >= c["x"] else 1   # stand beside it, on their own side
            to = [round(p["x"] + side * 0.85, 2), round(min(2.4, max(-3.0, p["z"] + 0.45)), 2)]
            if th["act"] == "board":
                to = [round(p["x"] + side * 0.3, 2), round(p["z"] + 1.5, 2)]   # to the water's edge, then into the boat
            moves.append({"who": c["id"], "act": "to_point", "to": to, "t": th["t"],
                          "speed": 4.6 if th["act"] == "run" else None})
            th["walks"] = True
        out.append(th)
    return out


def _arrive(c: dict, t: float) -> float:
    """When a character's walk that starts near t has ended (or t, when they did not walk)."""
    w = next((w for w in c.get("walk") or [] if abs(w["t0"] - t) < 0.7 and w["kind"] == "move"), None)
    return w["t1"] if w else t


def _with_things_after(items: list, cast: list, props: list, actions: list, total: float, lines: list):
    """After the walks: the poses (reach, sit, eat, clap...), what happens to each thing (in a hand, put down, given,
    thrown, eaten, opened), and who rides in a boat. Returns (rides, events per prop, states per prop)."""
    by_id = {c["id"]: c for c in cast}
    pos = {p["id"]: p for p in props}
    states: dict[str, list] = {}
    events: dict[str, list] = {}
    rides: list = []
    held: dict[str, str] = {p["who"]: p["id"] for p in props if p.get("how") == "hand" and p.get("who")}
    seats: dict[str, int] = {}

    def pose(who, kind, t0, t1):   # ("thing": an action with a thing the script asked for: never left out for a gesture)
        actions.append({"who": who, "type": kind, "t0": round(t0, 2), "t1": round(min(total, max(t0 + 0.4, t1)), 2),
                        "thing": True})

    for th in sorted(items, key=lambda x: x["t"]):
        c = by_id.get(th["who"])
        if not c:
            continue
        a, pid = th["act"], th.get("pid")
        t = _arrive(c, th["t"]) if th.get("walks") else th["t"]
        end = max(th.get("end", t + 1.5), t + 1.2)
        p = pos.get(pid)
        if a in ("pick", "hold") and pid:
            if a == "pick":
                pose(c["id"], "reach_up" if p and p.get("how") == "hang" else "reach_down", t, t + 0.9)
            states.setdefault(pid, []).append({"t": round(t + (0.6 if a == "pick" else 0), 2), "how": "hand", "who": c["id"]})
            held[c["id"]] = pid
        elif a == "put":
            hid = held.pop(c["id"], None)
            if hid:
                dest = pos.get(pid) if pid and pid != hid else None
                x, z = (dest["x"], dest["z"]) if dest else (c["x"] + (0.7 if c["x"] < 0 else -0.7), c["z"] + 0.6)
                pose(c["id"], "reach_down", t, t + 0.9)
                states.setdefault(hid, []).append({"t": round(t + 0.6, 2), "how": "at", "x": round(x, 2), "z": round(z, 2),
                                                   "y": 0.45 if dest else 0.0})
        elif a == "give":
            hid, to = held.pop(c["id"], None), th.get("to")
            if hid and to in by_id:
                pose(c["id"], "give", t, t + 1.2)
                pose(to, "give", t + 0.3, t + 1.2)
                states.setdefault(hid, []).append({"t": round(t + 0.6, 2), "how": "hand", "who": to})
                held[to] = hid
        elif a in ("eat", "peel", "throw"):
            hid = held.get(c["id"]) or pid
            if hid and hid != held.get(c["id"]):   # not held yet: it comes to their hand first
                states.setdefault(hid, []).append({"t": round(t, 2), "how": "hand", "who": c["id"]})
                held[c["id"]] = hid
            if not hid:
                continue
            if a == "eat":
                pose(c["id"], "eat", t + 0.2, t + 3.2)
                events.setdefault(hid, []).append({"t": round(t + 0.4, 2), "do": "eaten"})
                held.pop(c["id"], None)
            elif a == "peel":
                pose(c["id"], "peel", t, t + 1.6)
                events.setdefault(hid, []).append({"t": round(t + 0.3, 2), "do": "peel"})
            else:
                to = by_id.get(th.get("to") or "")
                tx = to["x"] if to else c["x"] + (3.5 if c["x"] < 0 else -3.5)
                pose(c["id"], "throw", t, t + 0.7)
                states.setdefault(hid, []).append({"t": round(t + 0.35, 2), "how": "throw", "x": round(tx, 2),
                                                   "z": round((to["z"] if to else c["z"]) + 0.6, 2)})
                held.pop(c["id"], None)
                if to:   # thrown to someone: they catch it (it lands in their hand)
                    pose(to["id"], "give", t + 0.6, t + 1.5)
                    states[hid].append({"t": round(t + 1.1, 2), "how": "hand", "who": to["id"]})
                    held[to["id"]] = hid
        elif a == "open" and pid:
            pose(c["id"], "push", t, t + 0.9)
            events.setdefault(pid, []).append({"t": round(t + 0.3, 2), "do": "open"})
        elif a == "close":   # a door or gate swings shut
            pose(c["id"], "push", t, t + 0.9)
            if pid:
                events.setdefault(pid, []).append({"t": round(t + 0.3, 2), "do": "close"})
        elif a == "kick":    # the foot swings, the thing flies off away from them
            pose(c["id"], "kick", t, t + 0.9)
            if pid and pid != held.get(c["id"]):
                p0 = pos.get(pid) or {}
                out = 1 if float(p0.get("x", c["x"])) >= c["x"] else -1
                states.setdefault(pid, []).append({"t": round(t + 0.35, 2), "how": "throw",
                                                   "x": round(float(p0.get("x", c["x"])) + out * 5.5, 2),
                                                   "z": round(float(p0.get("z", c["z"])) - 2.5, 2)})
        elif a == "read":    # the book (letter, map) in their hands, looking at it
            hid = pid or held.get(c["id"])
            if hid and hid != held.get(c["id"]):
                states.setdefault(hid, []).append({"t": round(t, 2), "how": "hand", "who": c["id"]})
                held[c["id"]] = hid
            pose(c["id"], "read", t, end + 1.5)
        elif a == "cook":    # stirring the pot
            pose(c["id"], "stir", t, end + 2.0)
        elif a == "bat":     # the bat in their hands, a swing
            if pid and pid != held.get(c["id"]):
                states.setdefault(pid, []).append({"t": round(t, 2), "how": "hand", "who": c["id"]})
                held[c["id"]] = pid
            pose(c["id"], "bat", t + 0.4, t + 1.8)
        elif a in ("enter_through", "exit_through") and pid:   # the door opens: just before they come in, or as they reach it
            w = next((w for w in c.get("walk") or [] if w["kind"] == ("in" if a == "enter_through" else "out")), None)
            at = (w["t0"] - 0.6) if w and a == "enter_through" else (w["t0"] + (w["t1"] - w["t0"]) * 0.45 - 0.7) if w else t
            events.setdefault(pid, []).append({"t": round(max(0.0, at), 2), "do": "open"})
        elif a == "push":
            pose(c["id"], "push", t, t + 1.2)
        elif a == "sit" and p and p.get("name") in SEAT_THINGS:   # on the bench (chair, sofa...): sitting on it
            k = seats.get(pid, 0)
            seats[pid] = k + 1
            import math as _m   # gets up only for a real walk somewhere (not the small step a speaker takes to talk)
            later = [w["t0"] for w in c.get("walk") or [] if w["t0"] > t + 0.5 and (w["kind"] == "out" or (
                     w["kind"] == "move" and sum(_m.dist(w["pts"][i], w["pts"][i + 1]) for i in range(len(w["pts"]) - 1)) >= 1.5))]
            rides.append({"who": c["id"], "prop": pid, "t0": round(t, 2), "seat": k,
                          **({"t1": round(min(later), 2)} if later else {})})   # (gets up when they next walk somewhere)
        elif a in ("sit", "sleep", "clap", "fall", "hide", "climb"):
            last = {"sit": end + 1.5, "sleep": end + 2.5, "clap": t + 1.6, "fall": t + 1.8, "hide": end + 1.0, "climb": t + 2.6}[a]
            pose(c["id"], a, t, last)
        elif a == "board" and pid:
            k = seats.get(pid, 0)
            seats[pid] = k + 1
            rides.append({"who": c["id"], "prop": pid, "t0": round(t, 2), "seat": k})
        elif a == "drive":   # off they go in it (getting in first, if they are not in it yet)
            name_of = {p["id"]: p["name"] for p in props}
            veh = next((r for r in rides if r["who"] == c["id"]), None)
            vid = veh["prop"] if veh else (pid if pid and name_of.get(pid) in VEHICLES else
                                           next((p["id"] for p in props if p["name"] in VEHICLES), None))
            if not vid:
                continue
            if not veh:
                k = seats.get(vid, 0)
                seats[vid] = k + 1
                veh = {"who": c["id"], "prop": vid, "t0": round(t, 2), "seat": k}
                rides.append(veh)
            # the walk to it and the hop in take a moment; then it leaves (with everyone who got in)
            go = max(t, veh["t0"] + 3.0, max((r["t0"] + 3.0 for r in rides if r["prop"] == vid), default=0))
            if not any(e["do"] == "drive" for e in events.get(vid, [])):
                events.setdefault(vid, []).append({"t": round(min(go, total - 0.6), 2), "do": "drive"})
                if name_of.get(vid) not in ("bicycle",) and _motions.recipe("drive"):   # the driver steers (arms only:
                    actions.append({"who": c["id"], "type": "motion", "name": "drive",   # they stay sitting)
                                    "t0": round(max(0.0, min(go, total - 0.6) - 0.3), 2), "t1": round(total, 2), "only": "arms"})
        elif a == "row":
            boat = next((r["prop"] for r in rides if r["who"] == c["id"]), None)
            if not boat:
                boat = pid or next((p["id"] for p in props if p["name"] == "boat"), None)
                if boat:
                    k = seats.get(boat, 0)
                    seats[boat] = k + 1
                    rides.append({"who": c["id"], "prop": boat, "t0": round(t, 2), "seat": k})
            if boat:
                pose(c["id"], "row", t, end + 3)
                events.setdefault(boat, []).append({"t": round(t, 2), "do": "sail"})
    for v in states.values():
        v.sort(key=lambda s: s["t"])
    return rides, events, states


TIME_WORDS = [
    ("night", re.compile(r"रात हो|रात ढल|अँधेरा (?:हो|छा)|अंधेरा (?:हो|छा)|night fell|it got dark|darkness fell|by nightfall", re.I)),
    ("evening", re.compile(r"शाम हो|सूरज ढल|सूरज डूब|sun (?:set|went down)|evening came", re.I)),
    ("day", re.compile(r"सुबह हो|सवेरा हो|सूरज निकल|दिन निकल|morning came|the sun rose|sunrise|it was morning", re.I)),
    ("later", re.compile(r"कुछ (?:दिन|दिनों|घंटे|घंटों|समय|देर) बाद|अगले दिन|अगली सुबह|few (?:days|hours) later|next (?:day|morning)|later that day", re.I)),
    ("sudden", re.compile(r"अचानक|एकाएक|suddenly|all of a sudden", re.I)),
]


def _time_events(lines: list, words: list, total: float) -> list:
    """The light changing as the narration says: night falls, evening, morning; "a few days later" fades out and in;
    "suddenly" jolts the camera. Each at the line that says it."""
    out = []
    for l in lines:
        for kind, rx in TIME_WORDS:
            m = rx.search(l.get("text") or "")
            if m and not any(e["to"] == kind for e in out):
                first = m.group(0).split()[0]
                t = next((float(w["s"]) for w in words if l["s"] - 0.05 <= float(w["s"]) <= l["e"] + 0.05
                          and storyfx._key(first) and storyfx._key(first) in storyfx._key(w.get("w", ""))), l["s"])
                out.append({"t": round(t, 2), "to": kind})
    return out

# ---------------------------------------------------------------- journeys (roadmap Step 2)
# "They set off towards the mountain" / "पहाड़ की ओर चल पड़े": the cast walks off together down a road that leads to the
# place, the place far away at its end, and the camera travels with them (beside them, ahead of them, behind them
# looking down the road). Only in open places, where a road can run without going through a building.
JOURNEY_KITS = {"forest_green", "forest_autumn", "jungle", "field", "farm", "mountain", "desert", "snow", "night", "village"}
JOURNEY_RX = re.compile(
    r"(?:की\s+(?:ओर|तरफ़|तरफ)|के\s+लिए)\s+(?:चल\s+(?:पड़े|पड़ी|पड़ा|दिए|दी|दिया)|निकल\s+(?:पड़े|पड़ी|पड़ा)|बढ़\s+(?:चले|चली|चला))"
    r"|(?:यात्रा|सफ़र|सफर)\s+(?:पर|शुरू)|रास्ते\s+(?:पर|में)\s+(?:चल|बढ़)"
    r"|\b(?:set|sets|setting)\s+off\b|\bon\s+(?:the|their)\s+way\s+to\b|\b(?:walk|walked|walking|head|headed|heading|journey(?:ed)?|"
    r"travel(?:led|ed|ing)?|march(?:ed|ing)?)\s+(?:off\s+)?(?:towards?|to|for)\s+the\b", re.I)
DESTINATIONS = [
    ("mountain", r"mountain|hill|peak|पहाड़|पर्वत|पहाड़ी|चोटी"), ("temple", r"temple|shrine|मंदिर"),
    ("castle", r"castle|fort|palace|किला|क़िला|महल"), ("village", r"village|गाँव|गांव"),
    ("city", r"city|town|शहर|नगर|बाज़ार|बाजार"), ("river", r"river|lake|pond|sea|नदी|झील|तालाब|समुद्र"),
    ("forest", r"forest|jungle|woods|जंगल|वन"),
]


def _journey(sc: dict, lines: list, words: list, act: dict, world: dict, cast: list, total: float) -> dict | None:
    """The scene's journey, if a line sets the cast off somewhere (or the acting says "travel"): the walks along the
    road are put in place, and {t0, t1, dest} returned for the camera and the road."""
    if str(world.get("preset") or "") not in JOURNEY_KITS or not cast:
        return None
    t0, dest_text = None, ""
    for th in act.get("things") or []:
        if th.get("act") == "travel":
            t0, dest_text = th["t"], str(th.get("thing") or th.get("target") or "")
            break
    if t0 is None:
        for l in lines:
            m = JOURNEY_RX.search(l.get("text") or "")
            if m:
                first = m.group(0).split()[0]
                t0 = next((float(w["s"]) for w in words if l["s"] - 0.05 <= float(w["s"]) <= l["e"] + 0.05
                           and storyfx._key(first) and storyfx._key(first) in storyfx._key(w.get("w", ""))), l["s"] + 0.3)
                dest_text = l.get("text") or ""
                break
    if t0 is None or total - t0 < 2.5:
        return None
    dest = next((k for k, rx in DESTINATIONS if re.search(rx, dest_text + " " + str(sc.get("setting") or ""), re.I)), "mountain")
    walkers = sorted([c for c in cast if (c.get("show") is None or c["show"] <= t0) and (c.get("hide") is None or c["hide"] > t0)],
                     key=lambda c: c["x"])
    if not walkers:
        return None
    dur = total - t0
    dist = min(28.0, 1.15 * dur)
    n = len(walkers)
    for i, c in enumerate(walkers):
        last = [w for w in c.get("walk") or [] if w["t0"] < t0]
        start = last[-1]["pts"][-1] if last and last[-1]["t1"] <= t0 else [c["x"], c["z"]]
        c["walk"] = [w for w in c.get("walk") or [] if w["t1"] <= t0]   # what they did before; nothing after
        c["hide"] = None
        off, back = (i - (n - 1) / 2) * 1.1, (i % 2) * 0.6   # side by side, a little staggered
        pts = [[round(start[0], 2), round(start[1], 2)]]
        for k in range(1, 7):
            z = 1.0 - dist * k / 6 - back
            pts.append([round(road_x(z) + off, 2), round(z, 2)])
        c["walk"].append({"t0": round(t0, 2), "t1": round(total + 0.5, 2), "pts": pts, "kind": "move"})
    return {"t0": round(t0, 2), "t1": round(total, 2), "dest": dest}


def road_x(z: float) -> float:
    """Where the road runs (its middle) at depth z: a gentle curve, the same in runtime.js (roadX)."""
    import math
    return round(2.4 * math.sin(z * 0.055), 3)


def _journey_shots(shots: list, j: dict) -> list:
    """From the journey's start, the camera travels with the cast: beside them, ahead of them, behind them looking down
    the road at where they are going."""
    out = [dict(s, t1=min(s["t1"], j["t0"])) for s in shots if s["t0"] < j["t0"]]
    kinds, t, k = ["track_side", "track_lead", "track_dest"], j["t0"], 0
    while t < j["t1"] - 0.05:
        t1 = min(j["t1"], t + 3.8)
        out.append({"kind": kinds[k % 3], "t0": round(t, 2), "t1": round(t1, 2)})
        t, k = t1, k + 1
    return out


def _named_place(c, k, who, others, ids, cast, cx, lo, hi, world, total, props, looks, extra, actions):
    """A place named in a line. In that very place: the camera turns to its building or view and everyone looks.
    Somewhere else: the place appears in the distance (in open country) or in a thought bubble (indoors, by water,
    or when it is remembered), with a shot of it."""
    from studio.anim3d import sets as _sets
    kit = str(world.get("preset") or "")
    t0, t1, pid = c["t0"], c["t1"], f"place{k}"
    here = kit in storyfx.place_kits(c["name"])
    if here:
        if kit in _sets.INDOOR or c["name"] == "tree":
            return               # inside it already (a train, a school), or trees all around: nothing to turn to
        at = _sets.FOCUS.get(kit, [0, 3, -12, 6])
        extra.append({"kind": "landmark", "t0": t0 + 0.1, "t1": min(total, t0 + 2.8), "at": at})
        looks.append({"t0": t0, "t1": min(total, t0 + 3.0), "at": at[:3], "who": ids})
        if who:
            actions.append({"who": who, "type": "point", "t0": t0, "t1": min(total, t0 + 1.6)})
        return
    if c["name"] == "tree" and kit in storyfx.NATURE:
        return
    far = c["how"] != "bubble" and kit in _sets.OPEN and c["name"] not in ("river", "lake")
    if not far:
        if not who:
            return
        props.append({"id": pid, "name": "place_" + c["name"], "how": "bubble", "t0": t0, "t1": min(t1, t0 + 3.6),
                      "x": 0, "z": 0, "who": who})
        extra.append({"kind": "bubble", "t0": t0 - 0.1, "t1": min(total, t0 + 2.8), "target": who})
        if others:
            looks.append({"t0": t0 + 0.2, "t1": min(total, t0 + 2.6), "prop": pid, "who": others})
        return
    me = next((x for x in cast if x["id"] == who), None)
    side = (-1 if me["x"] <= cx else 1) if me else (1 if k % 2 else -1)
    props.append({"id": pid, "name": "place_" + c["name"], "how": "far", "t0": t0, "t1": total,
                  "x": round(side * 11.0, 2), "z": -22.0 if c["name"] != "mountain" else -45.0, "who": who})
    extra.append({"kind": "landmark", "t0": t0 + 0.3, "t1": min(total, t0 + 3.0), "target": pid})
    looks.append({"t0": t0 + 0.1, "t1": min(total, t0 + 3.2), "prop": pid, "who": ids})
    if who:
        actions.append({"who": who, "type": "point", "t0": t0, "t1": min(total, t0 + 1.6)})


def _overlay(shots: list, extra: list, total: float) -> list:
    """Cut the story's shots into the shot list at their times; what was there carries on after them."""
    for e in sorted(extra, key=lambda x: x["t0"]):
        t0, t1 = max(0.0, e["t0"]), min(total, e["t1"])
        if t1 - t0 < 1.0:
            continue
        out = []
        for s in shots:
            if s["t1"] <= t0 or s["t0"] >= t1:
                out.append(s)
                continue
            if s["t0"] < t0:
                out.append({**s, "t1": t0})
            if s["t1"] > t1:
                out.append({**s, "t0": t1})
        out.append({**e, "t0": round(t0, 3), "t1": round(t1, 3)})
        shots = sorted(out, key=lambda s: s["t0"])
    # no flash cuts: a piece shorter than 0.6 s joins the shot before it
    clean: list = []
    for s in shots:
        short = s["t1"] - s["t0"]
        if clean and (short < 0.3 or (short < 0.6 and s["kind"] not in ("sky", "insert", "bubble", "landmark"))):
            clean[-1]["t1"] = s["t1"]
            continue
        clean.append(dict(s))
    for i in range(len(clean) - 1):
        clean[i]["t1"] = clean[i + 1]["t0"]
    if clean:
        clean[0]["t0"], clean[-1]["t1"] = 0.0, round(total, 3)
    return clean
