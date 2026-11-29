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
from studio.anim3d import blocking
from studio.anim3d import sets as _sets
from studio.anim3d import story as storyfx

MIN_SHOT = 1.5
NARRATION = ("scenic", "landmark", "high")   # the shots for the narrator's lines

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
    for n in sc.get("characters", []) or []:
        n = str(n).strip()
        if n and n.lower() != "narrator" and n.lower() not in [x.lower() for x in names]:
            names.append(n)
    if not names:   # narrated scene: show the stars of the show reacting
        names = [c.get("name") for c in series.get("characters", [])[:2] if c.get("name")]
    if not names:
        names = ["Friend"]
    cast = []
    for n in names[:4]:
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

    # who walks in (from where the set allows), who arrives later, who steps or paces while talking, who leaves
    trails = blocking.plan(cast, lines, total, world, seed, idx)
    if trails:
        world = dict(world, paths=trails)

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

    # shots
    shots: list[dict] = []
    est_end = min(max(1.8, lines[0]["e"] if lines else total), 3.2, total)
    shots.append({"kind": "establish", "t0": 0.0, "t1": est_end})
    kinds = ["close", "ots", "two", "close", "two", "ots"]
    for i, l in enumerate(lines):
        t0 = max(0.0, l["s"] - 0.12)
        if t0 < shots[-1]["t0"] + MIN_SHOT:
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
    story, shots = _story(sc, cast, lines, spans, words, total, shots, emotions, actions, world)
    # someone arriving later, or walking off: a wide shot, so we see them come in or go
    comings = [{"kind": "wide", "t0": w["t0"] + 0.3, "t1": min(total, w["t1"] + 0.4)}
               for c in cast for w in c.get("walk", []) if (w["kind"] == "in" and w["t0"] > 1.0) or w["kind"] == "out"]
    if comings:
        shots = _overlay(shots, comings, total)

    # rain, snow or a storm over the whole scene
    have ={f["name"] for f in story.get("fx", [])}
    story["fx"] = story.get("fx", []) + [f for f in _sets.weather_fx(world, total) if f["name"] not in have]
    night = world["mood"] in ("night", "dark") or world.get("time") in ("night", "midnight")
    w, h = size
    return {
        "w": w, "h": h, "fps": fps, "duration": round(total, 3), "seed": seed,
        "world": world,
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
           emotions: list, actions: list, world: dict | None = None) -> tuple[dict, list]:
    """Props, sky effects, looks and cut-in shots for the things the scene's lines talk about."""
    cues = storyfx.find_cues(sc.get("lines", []), spans, words, total)
    props, fx, looks, extra = [], [], [], []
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
            if not host:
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
    if not cues and not extra:
        return {"props": [], "fx": [], "looks": looks_named}, shots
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
        if c["kind"] == "prop":
            pid = f"prop{k}"
            if c["how"] == "bubble" and who:
                props.append({"id": pid, "name": c["name"], "how": "bubble", "t0": t0, "t1": t1, "x": 0, "z": 0, "who": who})
                extra.append({"kind": "bubble", "t0": t0 - 0.1, "t1": min(t1, t0 + 2.6), "target": who})
                if others:
                    looks.append({"t0": t0 + 0.2, "t1": min(t1, t0 + 2.4), "prop": pid, "who": others})
                continue
            big = c["name"] in ("car", "bicycle", "boat", "rocket", "horse", "elephant")
            if who:   # on the outer side of whoever names it, a little in front: never between the characters
                me = next(x for x in cast if x["id"] == who)
                out = -1 if me["x"] <= cx else 1
                x = (lo if out < 0 else hi) + out * (2.6 if big else 1.7)
            else:
                x = free.pop(0) if free else cx
            how = c["how"]
            prop_spec = {"id": pid, "name": c["name"], "how": how, "t0": t0, "t1": t1, "x": round(x, 2),
                         "z": 2.2 if big else 1.6, "who": who}
            if "color" in c:
                prop_spec["color"] = c["color"]
            if "scale" in c:
                prop_spec["scale"] = c["scale"]
            props.append(prop_spec)
            show_at = t0 + (0.7 if how == "drive" else 0.15)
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
    return {"props": props, "fx": fx, "looks": looks_named + looks}, _overlay(shots, extra, total)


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
        if clean and s["t1"] - s["t0"] < 0.6 and s["kind"] not in ("sky", "insert", "bubble", "landmark"):
            clean[-1]["t1"] = s["t1"]
            continue
        clean.append(dict(s))
    for i in range(len(clean) - 1):
        clean[i]["t1"] = clean[i + 1]["t0"]
    if clean:
        clean[0]["t0"], clean[-1]["t1"] = 0.0, round(total, 3)
    return clean
