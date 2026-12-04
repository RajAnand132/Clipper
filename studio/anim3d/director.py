"""Director: turns one script scene (lines, emotions, voice timings) into the 3D scene spec the runtime plays.

The AI only says WHAT happens (who speaks, with which feeling, where). The Director decides HOW it looks:
who stands where, who walks in, gestures and reactions, faces, lip-sync words, the world, and the shot list
(establishing shot, close-ups, over-the-shoulder, two-shots, cuts on speaker changes, never faster than 1.5 s).
"""
from __future__ import annotations

import hashlib
import math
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
from studio.anim3d import walks as _walks

MIN_SHOT = 1.5
NARRATION = ("scenic", "landmark", "high")   # the shots for the narrator's lines
# small things people carry (the same names as HELD in web/studio3d/story.js): one a character names is in their
# hand, shown, not dropped on the ground beside them; one the narrator names is in the hand of who talks next
# (3 December: "the ball" popped up on the ground beside the cart, big, and the camera cut to it alone)
HOLDABLE = {"ball", "football", "apple", "orange", "mango", "egg", "coin", "marble", "key", "ring", "phone", "letter",
            "book", "cup", "tea", "glass", "bottle", "kettle", "lantern", "lamp", "candle", "flower", "banana", "sweet",
            "laddoo", "icecream", "ice_cream", "bat", "stick", "umbrella", "kite", "bag", "gift", "torch", "sword",
            "wand", "map", "camera", "watch", "pen", "pencil", "bread", "roti", "carrot", "chocolate", "toy", "doll",
            "trophy", "cap", "hat", "feather", "shell", "stone", "leaf", "brush"}


# words that show a thing as one's own or as the one right here ("मेरी गेंद", "यह देखो", "my ball", "look at this"),
# and words that put it somewhere else ("वहाँ", "near the window"): then it is not in a hand
SHOWING_RX = re.compile(r"\b(?:my|this|here|look at|see this|take this|catch)\b|मेरा|मेरी|मेरे|अपना|अपनी|अपने|"
                        r"(?:^|\s)(?:यह|ये|इस|इसे|देखो|लो|पकड़ो)(?:\s|$|[!?,।])", re.I)
ELSEWHERE_RX = re.compile(r"\b(?:there|near|over|under|behind|beside|in the|on the|at the)\b|वहाँ|वहां|उधर|पास|"
                          r"नीचे|ऊपर|पीछे|के अंदर|में रखा|पर रखा", re.I)


def _carrier(lines: list, li: int, who: str | None, name: str) -> str | None:
    """Who holds a small thing named in line li, or None (it is not in anyone's hand): the speaker, when their words
    show it as theirs or as the one right here and do not put it somewhere else; for the narrator, who talks next when
    their stage direction names it ("(गेंद हाथ में घुमाते हुए)")."""
    from studio.anim3d import story as _story
    if not (0 <= li < len(lines)):
        return None
    if who:
        said = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", lines[li].get("text") or "")
        return who if SHOWING_RX.search(said) and not ELSEWHERE_RX.search(said) else None
    nxt = next((l for l in lines[li + 1:] if l.get("who")), None)
    if nxt:
        how = " ".join(a or b for a, b in re.findall(r"\(([^)]*)\)|\[([^\]]*)\]", nxt.get("text") or ""))
        m = _story.thing_named(how) if how else None
        if m and m[0] == name:
            return nxt["who"]
    return None


# a character who works somewhere (a shop, a stall, a counter): already there when the others arrive
STAYS_RX = re.compile(r"owner|shopkeeper|vendor|seller|stall|chaiwala|waiter|cook|chef|teacher|guard|watchman|"
                      r"दुकानदार|दुकान|ठेला|विक्रेता|चायवाला|रसोइया|शिक्षक|चौकीदार", re.I)


WATER_Z = {"river": -6.6, "lake": -9.0, "ghat": -13.0, "beach": -10.0, "pirate_cove": -12.5, "waterfall": -9.0}   # where the water is

WORLD_RULES = [  # (pattern on setting/prompt text, preset)
    (r"space|planet|rocket|galaxy|moon base|alien|अंतरिक्ष|ग्रह|रॉकेट", "space"),
    (r"snow|winter|ice|frozen|igloo|बर्फ|सर्दी", "snow"),
    (r"beach|sea|ocean|shore|island|समुद्र|बीच|सागर|किनारे", "beach"),
    (r"room|house inside|home|kitchen|bedroom|class|school|indoor|library|shop inside|कमरा|कमरे|घर के अंदर|रसोई|स्कूल|कक्षा", "room"),
    (r"stadium|cricket|lord'?s|\bpitch\b|crease|wicket|boundary|pavilion|football field|match ground|"
     r"स्टेडियम|क्रिकेट|मैदान|पिच|विकेट", "stadium"),
    (r"village|town|market|street|bazaar|city|गाँव|गांव|बाज़ार|बाजार|शहर|गली|मोहल्ला", "village"),
    (r"farm|barn|field|orchard|खेत|बाड़ा|बगीचा", "farm"),
    (r"autumn|fall leaves|पतझड़", "forest_autumn"),
    (r"forest|jungle|wood|tree|park|garden|river|lake|mountain|hill|meadow|जंगल|पेड़|नदी|पहाड़|झील|उद्यान|पार्क", "forest_green"),
]


def _h(*parts) -> int:
    return int(hashlib.md5("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:8], 16)


def pick_world(sc: dict, fmt: dict, series: dict, seed: int) -> dict:
    """The set of the scene: place, time of day, weather, era and culture (studio/anim3d/sets.py)."""
    from studio.anim3d import photoreal, sets
    world = sets.scene_set(sc, fmt, series, seed)
    try:   # a real photo sky and real ground or floor, when downloaded (photoreal.py; the film look only)
        photo = photoreal.pick(world)
        if photo:
            world["photo"] = photo
    except Exception:  # noqa: BLE001  (without them the scene looks as before)
        pass
    return world


def _walk_styles(cast: list, emotions: list) -> dict:
    """Each walk's style from real people (Step 6 part A5; walks.py): who the character is, how they feel while they
    walk, how fast they go. The walk segment gets its style's name, the character the styles it uses:
    {character id: {style: one step}}. Without the 100STYLE download: nothing (the cartoon walk, as before)."""
    out: dict = {}
    if not _walks.have():
        return out
    for c in cast:
        for w in c.get("walk") or []:
            if w.get("run") or w.get("t1", 0) <= w.get("t0", 0):
                continue
            mid = (w["t0"] + w["t1"]) / 2
            feel = next((e.get("emo", "") for e in emotions if e.get("who") == c["id"] and e["t0"] <= mid <= e["t1"]), "")
            pts = w.get("pts") or []
            far = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
            name = _walks.style_for(c.get("about", ""), c.get("design"), feel, far / max(0.1, w["t1"] - w["t0"]))
            step = _walks.walk_for(name) if name else None
            if step:
                w["style"] = name
                out.setdefault(c["id"], {})[name] = step
    return out


def _canon_name(name: str, series: dict) -> str:
    """The show's own name for a character the script names in any spelling: "कबीर" (its saved Hindi spelling, or
    the same name in Hindi letters) is Kabeer. A name the show does not know stays as it is."""
    n = str(name or "").strip()
    chars = [c for c in series.get("characters", []) if c.get("name")]
    for c in chars:
        if n.lower() == str(c["name"]).strip().lower() or (c.get("name_hi") and n == str(c["name_hi"]).strip()):
            return c["name"]
    for c in chars:   # a name it had before it was renamed (memory.rename_character keeps them in "aka")
        if any(n.lower() == str(a).strip().lower() for a in c.get("aka") or []):
            return c["name"]
    return next((c["name"] for c in chars if _same_name(n, c["name"])), n)


def split_names(name: str) -> list[str]:
    """The separate people in a name that joins several ("गुल्लू और चिंकी", "Maya and Rohan", "A, B, C"); one name
    gives a list of one. A person's name is never two names joined (4 December: "गुल्लू और चिंकी" was saved in the
    Character Vault as one character)."""
    parts = [p.strip() for p in re.split(r"\s*(?:\bऔर\b|और|\bतथा\b|\bएवं\b|\band\b|&|,|\+)\s*", str(name or "").strip(), flags=re.I)]
    return [p for p in parts if p] or ([str(name).strip()] if str(name or "").strip() else [])


def _joint(name: str, series: dict) -> list[str]:
    """The show's characters a line spoken together names ("गुल्लू और चिंकी", "Maya and Rohan", "A, B"), first one
    first; [] when it is one name, or a part is not one of the show's characters. (4 December: "गुल्लू और चिंकी"
    became a fifth child on screen, speaking in the narrator's voice.)"""
    parts = split_names(name)
    if len(parts) < 2:
        return []
    known = {str(c.get("name") or "").strip().lower() for c in series.get("characters", [])}
    names = [_canon_name(p, series) for p in parts]
    return names if all(n.strip().lower() in known for n in names) else []


def _break_long(shots: list, cast: list | None = None) -> list:
    """A shot of people held 12 s or more becomes views of about 6 s each (close, over the shoulder, both of them),
    like an editor cuts a long speech; one two-shot held 15 s on a 20 s line looked frozen (2 December). Shots of
    the place, things, thought bubbles and moving journeys are left as they are."""
    out = []
    for sh in shots:
        span = sh["t1"] - sh["t0"]
        if sh.get("kind") in ("wide", "high") and not sh.get("target") and span >= 8.0 and cast and not sh.get("ride"):
            # a very wide view of small figures, held long: about 5 s, then the people in it, one view after another
            # (4 December: long wide and high shots of tiny figures)
            n = max(2, min(4, int(span // 5.0)))
            for m in range(n):
                a = round(sh["t0"] + m * span / n, 3)
                b = round(sh["t0"] + (m + 1) * span / n, 3) if m < n - 1 else sh["t1"]
                here = [c["id"] for c in cast if blocking.visible_at(c, a + 0.3) and blocking.visible_at(c, b - 0.3)]
                if m == 0 or not here:
                    out.append(dict(sh, t0=a, t1=b))
                    continue
                who = here[(m - 1) % len(here)]
                other = next((i for i in here if i != who), None)
                kind = "two" if other and m % 2 else "medium"
                out.append({"kind": kind, "t0": a, "t1": b, "target": who, **({"other": other} if kind == "two" else {}),
                            "move": "drift", "angle": "eye", **({"narr": True} if sh.get("narr") else {})})
            continue
        if sh.get("kind") not in SIZE or not sh.get("target") or span < 12.0 or sh.get("journey"):
            out.append(sh)
            continue
        n = min(4, int(span // 6.0))
        other = sh.get("other")
        cycle = [sh["kind"]] + [k for k in ("close", "ots" if other else "medium", "two" if other else "close") if k != sh["kind"]]
        for m in range(n):
            piece = dict(sh, kind=cycle[m % len(cycle)], t0=round(sh["t0"] + m * span / n, 3),
                         t1=round(sh["t0"] + (m + 1) * span / n, 3) if m < n - 1 else sh["t1"])
            if piece["kind"] in ("ots", "two") and not other:
                piece["kind"] = "close"
            out.append(piece)
    return out


def _cast_for(sc: dict, series: dict, fmt: dict) -> list[dict]:
    vault = {c.get("name", "").strip().lower(): c for c in series.get("characters", []) if c.get("name")}
    names: list[str] = []
    # every name in the show's own spelling first: a scene naming "कबीर" and "Kabeer" (or "पप्पू" for Pappu the dog)
    # drew two Kabeers and a human Pappu beside the dog, in a made-up look (2 December)
    for ln in sc.get("lines", []):
        for n in _joint(ln.get("speaker"), series) or [_canon_name(ln.get("speaker"), series)]:   # (two at once: both)
            if n and n.lower() != "narrator" and n.lower() not in [x.lower() for x in names]:
                names.append(n)
    # and anyone the script's acting names, even when they never speak ("Balu walks out through the door")
    acting = [d.get("who") for ln in sc.get("lines", []) for d in (ln.get("do") or []) if isinstance(d, dict)]
    for n0 in list(sc.get("characters", []) or []) + acting:
        for n in _joint(n0, series) or [_canon_name(n0, series)]:   # ("गुल्लू और चिंकी" in the list: the two of them)
            if n and n.lower() != "narrator" and n.lower() not in [x.lower() for x in names]:
                names.append(n)
    if not names:   # narrated scene: show the stars of the show reacting
        names = [c.get("name") for c in series.get("characters", [])[:2] if c.get("name")]
    if not names:
        names = ["Friend"]
    cast = []
    for n in names[:6]:   # (up to six characters in a scene)
        c = vault.get(n.lower()) or {"name": n, "species": "", "visual_anchor": ""}
        cast.append({"id": re.sub(r"\W+", "_", n.lower()).strip("_") or "c", "name": n,
                     "design": toon.design_in_show(c, fmt, series.get("characters")),   # (no two alike in a show)
                     "kind": str(c.get("species") or "").lower(),   # what they are: "बंदर" (monkey) means Chiki
                     # who they are in words, for their walking style (walks.py: a king walks proudly, a thief tiptoes)
                     "about": " ".join(str(c.get(k) or "") for k in ("species", "visual_anchor", "role", "personality", "name"))})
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


# what a bracketed stage direction asks the body to do, by its words (plan 20 parts F and G): "(अपनी पूँछ हिलाते हुए)"
# wags the tail, "(नाक सूंघते हुए)" sniffs, "(ताली बजाते हुए)" claps. Walking directions are done by blocking.py.
DIR_GESTURES = [
    ("wag", re.compile(r"पूँछ|पूंछ|पूछ हिला|\bwag", re.I)),
    ("sniff", re.compile(r"सूंघ|सूँघ|sniff", re.I)),
    ("clap", re.compile(r"ताली बजा|clap", re.I)),
    ("laugh", re.compile(r"हँस|हंस|ठहाका|laugh|giggl|chuckl", re.I)),
    ("dance", re.compile(r"नाच|झूम|dance|dancing", re.I)),
    ("tremble", re.compile(r"काँप|कांप|थरथर|डर से|tremb|shiver|shak(?:es|ing) with fear", re.I)),
    ("scratch", re.compile(r"खुजा|सिर खुज|scratch", re.I)),
    ("bow", re.compile(r"झुककर|सिर झुका|प्रणाम|\bbows?\b|bowing", re.I)),
    ("bounce", re.compile(r"उछल|कूद|फुदक|hop|jump", re.I)),
    ("think", re.compile(r"सोचते|सोचकर|ठोड़ी|think|ponder", re.I)),
    ("wave", re.compile(r"हाथ हिला|wav(?:e|es|ing)", re.I)),
    ("look_around", re.compile(r"इधर-उधर देख|चारों ओर देख|इधर उधर देख|looks? around|glanc", re.I)),
    ("point", re.compile(r"इशारा|उंगली|ऊँगली|point", re.I)),
    ("nod", re.compile(r"सिर हिला|हामी|\bnods?\b|nodding", re.I)),
]


def _direction_gesture(text: str) -> str | None:
    """The gesture a line's bracketed direction asks for, if any."""
    d = blocking.directions(text)
    if not d:
        return None
    return next((g for g, rx in DIR_GESTURES if rx.search(d)), None)


POINTING = re.compile(r"देखो|देख|वह|वो|यह|ये|उधर|इधर|वहाँ|यहाँ|\blook\b|\bthere\b|\bthis\b|\bthat\b", re.I)
GREET = re.compile(r"hello|hi\b|hey|bye|goodbye|welcome|namaste|नमस्ते|नमस्कार|हेलो|हाय|अलविदा|टाटा|स्वागत", re.I)
QUESTION = re.compile(r"\?|क्या |कैसे|क्यों|कौन|कहाँ|कब ")
EMPHASIS = re.compile(r"!|wow|yay|hurray|amazing|वाह|अरे|हुर्रे|शाबाश|ज़बरदस्त|कमाल", re.I)


# ---------------------------------------------------------------- narration brought to life (plan 20 part M2)
# what a narrator line says someone does, by its words: "राजू दौड़कर नदी की ओर गया" → Raju runs; "मीरा ने आम तोड़ा" →
# Meera reaches up and picks it; "सब खुश हो गए" → smiles and a small happy move. First match wins.
NARR_ACTS = [
    ("run", re.compile(r"दौड़|भाग(?:ा|े|ी|कर|ते)|\bran\b|\bruns?\b|running|rushed|hurried", re.I)),
    ("dance", re.compile(r"नाच|झूम|danc", re.I)),
    ("jump", re.compile(r"कूद|उछल|jump|leap", re.I)),
    ("climb", re.compile(r"चढ़|चढ|climb", re.I)),
    ("reach_up", re.compile(r"तोड़|तोड|pluck|picked (?:a|the) \w+ from", re.I)),
    ("reach_down", re.compile(r"उठा(?:या|ई|ए|कर)|picked up|lifted", re.I)),
    ("give", re.compile(r"दिया|(?<!\S)दी(?!\S)|दिए|थमा|\bgave\b|handed", re.I)),
    ("eat", re.compile(r"(?<!\S)खा(?:या|ई|ए|ने|कर|ते)|\bate\b|eating", re.I)),
    ("throw", re.compile(r"फेंक|throw|threw", re.I)),
    ("kick", re.compile(r"किक|लात|\bkick", re.I)),
    ("push", re.compile(r"धक्का|धकेल|\bpush", re.I)),
    ("sit", re.compile(r"बैठ|\bsat\b|sits? down", re.I)),
    ("sleep", re.compile(r"सो (?:गया|गई|गए)|नींद|fell asleep|slept", re.I)),
    ("read", re.compile(r"पढ़|पढ|\bread(?:s|ing)?\b", re.I)),
    ("sing", re.compile(r"(?<!\S)गा(?:ना|या|ने|ते)|\bsang\b|sing", re.I)),
    ("pray", re.compile(r"प्रार्थना|पूजा|pray", re.I)),
    ("hide", re.compile(r"छिप|छुप|\bhid(?:e|es|ing)?\b", re.I)),
    ("look_around", re.compile(r"ढूँढ|ढूंढ|खोज|तलाश|search|look(?:ed|s)? (?:for|around)", re.I)),
    ("think", re.compile(r"सोच|\bthought\b|wonder", re.I)),
    ("laugh", re.compile(r"हँस|हंस|laugh", re.I)),
    ("clap", re.compile(r"ताली|clap", re.I)),
    ("wave", re.compile(r"हाथ हिला|\bwav", re.I)),
    ("tremble", re.compile(r"काँप|कांप|थरथर|trembl|shiver", re.I)),
    ("walk", re.compile(r"(?<!\S)चल(?:ा|े|ी|कर|ते)(?!\S)|(?:की ओर|तक) (?:गया|गई|गए)|पहुँच|पहुंच|\bwalk|\bwent\b|reached|headed", re.I)),
]
NARR_FEEL = [   # how they feel, said by the narrator: shown on the face (and a small move for happy)
    ("sad", re.compile(r"उदास|दुखी|(?<!\S)रो(?:या|ई|ने|ते|कर)|\bsad\b|\bcried\b|upset", re.I)),
    ("happy", re.compile(r"खुश|प्रसन्न|मज़ा|मजा|happy|glad|delighted|joy", re.I)),
    ("scared", re.compile(r"(?<!\S)डर|घबरा|scared|afraid|frightened", re.I)),
    ("surprised", re.compile(r"हैरान|चौंक|अचरज|surprised|amazed|astonished", re.I)),
    ("angry", re.compile(r"गुस्स|नाराज़|नाराज|angry|cross\b", re.I)),
]
EVERYONE = re.compile(r"(?:^|\s)(?:सब|सभी|सबने|सारे|दोनों|तीनों|चारों|दोस्तों|उन्होंने|वे|everyone|everybody|they|all)(?:\s|$|[,.!।])", re.I)
# summary narration, many things over a long time: a short montage of moving views (plan 20 part M2)
MONTAGE = re.compile(r"दिन भर|सारा दिन|हर जगह|कई दिन|घंटों|बहुत देर|चारों ओर|all day|everywhere|for hours|for days|"
                     r"searched and searched|again and again|बार-बार|बार बार", re.I)


def _narrated_acting(lines: list, words: list, cast: list, total: float, actions: list, emotions: list) -> None:
    """Under each narrator line, what it says is acted by who it names, at the words (plan 20 part M2): a narrated run
    is a run, a narrated sad face is a sad face. Marks the line with who to film ("narr_who") and whether it is a
    summary that becomes a montage ("montage")."""
    for l in lines:
        if l["who"] or not cast:
            continue
        text = l["text"]
        here = [w for w in words if l["s"] - 0.02 <= w["s"] <= l["e"] + 0.02]
        named, at = [], {}
        for w in here:
            c = _who_is_named(w["w"], cast, None)
            if c and c["id"] not in named:
                named.append(c["id"]); at[c["id"]] = w["s"]
        # who does the action: the first one named ("Chiki ran up to Balu": Chiki runs, Balu is where she runs to),
        # else everyone when "सब", "they" are said
        doers = named[:1]
        everyone = bool(EVERYONE.search(" " + text + " "))
        if everyone:
            named += [c["id"] for c in cast if c["id"] not in named]
            doers = doers or list(named)
        if MONTAGE.search(text):
            l["montage"] = True
        if not named:
            continue
        act = next((a for a, rx in NARR_ACTS if rx.search(text)), None)
        when = next((w["s"] for w in here if act and any(rx.search(w["w"]) for a, rx in NARR_ACTS if a == act)), None)
        feel = next((f for f, rx in NARR_FEEL if rx.search(text)), None)
        if act or feel:   # something to see them do or feel: the camera goes to them (else it shows the place)
            l["narr_who"] = (doers or named)[0]
        for j, cid in enumerate(named[:4]):
            # (the script's own acting for this line wins: someone it already moves here is left to it)
            scripted = any(m.get("who") == cid for m in l.get("moves") or [])
            act_here = act if cid in doers and not scripted else None
            if act_here is None and not feel:
                continue
            c = next(x for x in cast if x["id"] == cid)
            t0 = round(min(max(l["s"], when if when is not None else at.get(cid, l["s"]) + 0.2) + j * 0.25,
                           max(l["s"], l["e"] - 0.6)), 2)
            t1 = round(min(total, max(t0 + 1.2, l["e"] + 0.3), t0 + 3.0), 2)
            if act_here in ("run", "walk"):
                _narrated_walk(c, t0, act_here, total, [(o["x"], o["z"]) for o in cast if o is not c])
            elif act_here:
                actions.append({"who": cid, "type": act_here, "t0": t0, "t1": t1, "narrated": True})
            if feel:
                emotions.append({"who": cid, "t0": l["s"] + 0.2, "t1": min(total, l["e"] + 1.0), "emo": feel})
                if feel == "happy" and not act_here:   # a smile and a small happy move, not a jump
                    actions.append({"who": cid, "type": ["clap", "bounce", "wave"][j % 3], "t0": t0,
                                    "t1": round(min(total, t0 + 1.0), 2), "narrated": True})
                if feel == "scared" and not act_here:
                    actions.append({"who": cid, "type": "tremble", "t0": t0, "t1": t1, "narrated": True})


def _narrated_walk(c: dict, t0: float, how: str, total: float, others: list = ()) -> None:
    """A narrated walk or run: a few steps away across the place from where they stand then, when nothing later in the
    scene moves them (a move must not jump over a later one). Still arriving at the words: they go as soon as they
    arrive, if that is soon (within 1.5 seconds)."""
    walk = c.setdefault("walk", [])
    now = [w for w in walk if w["t0"] <= t0 < w["t1"] + 0.1]
    if now and now[-1]["t1"] + 0.15 - t0 <= 1.5:
        t0 = now[-1]["t1"] + 0.15
    if any(w["t1"] > t0 - 0.1 for w in walk):
        return
    done = [w for w in walk if w["t1"] <= t0]
    x, z = (done[-1]["pts"][-1] if done else (c["x"], c["z"]))
    step = 4.0 if how == "run" else 2.6

    def clear(side):   # how far the path keeps from everyone else (never through someone)
        to_ = (max(-7.0, min(7.0, x + side * step)), z - 0.8)
        return min((min(((x + (to_[0] - x) * k / 8 - ox) ** 2 + (z + (to_[1] - z) * k / 8 - oz) ** 2) ** 0.5
                        for k in range(9)) for ox, oz in others), default=9.0) + abs(to_[0] - x) * 0.1
    side = max((-1, 1), key=clear)
    to = (round(max(-7.0, min(7.0, x + side * step)), 2), round(z - 0.8, 2))
    d = round(max(0.8, ((to[0] - x) ** 2 + (to[1] - z) ** 2) ** 0.5 / (blocking.SPEED * (2.0 if how == "run" else 1.0))), 2)
    if t0 + d > total - 0.2:
        return
    walk.append({"t0": round(t0, 2), "t1": round(t0 + d, 2), "pts": [[x, z], list(to)], "kind": "move",
                 **({"run": True} if how == "run" else {})})


def build_spec(sc: dict, series: dict, fmt: dict, lang: str, spans: list, words: list, total: float, idx: int,
               aspect: str, seed_key: str = "", size: tuple[int, int] = (1920, 1080), fps: int = 30) -> dict:
    seed = _h(seed_key, idx)
    cast = _cast_for(sc, series, fmt)
    world = pick_world(sc, fmt, series, seed)
    ids = {c["name"].lower(): c["id"] for c in cast}
    lines = []
    for ln, sp in zip(sc.get("lines", []), spans):
        who = ids.get((ln.get("speaker") or "").strip().lower()) or ids.get(_canon_name(ln.get("speaker"), series).lower())             or ids.get(next(iter(_joint(ln.get("speaker"), series)), "").lower())   # said together: the first says it
        lines.append({"who": who, "s": float(sp[0]), "e": float(sp[1]), "emotion": str(ln.get("emotion") or "").lower(),
                      "text": ln.get("text", "")})
    # who stands where (plan 21 part 1, depth staging): a layout per scene, in turn through the episode and shifted per
    # episode, never the one the scene before had; whoever speaks most stands in front
    show_key0, _, ep_no0 = str(seed_key).rpartition(":")
    turn = (int(hashlib.md5((show_key0 or ep_no0).encode("utf-8")).hexdigest(), 16) % 97
            + (int(ep_no0) * 2 if ep_no0.isdigit() else 0) + idx)
    said: dict = {}
    for l in lines:
        if l["who"]:
            said[l["who"]] = said.get(l["who"], 0.0) + l["e"] - l["s"]
    lead = max(said, key=said.get) if said else None
    before = (sc.get("_after") or {}).get("layout") if isinstance(sc.get("_after"), dict) else None
    layout = blocking.layout_for(cast, str(world.get("preset") or ""), turn, before)
    blocking.arrange(cast, str(world.get("preset") or ""), seed, layout, lead)
    spoken = [{"w": w["w"], "s": w["s"], "e": w["e"],
               "who": next((l["who"] for l in lines if l["s"] - 0.02 <= w["s"] <= l["e"] + 0.02), None)} for w in words]
    spoken = [w for w in spoken if w["who"]]

    # the script's own acting (studio/anim3d/acting.py): where everyone starts, and the moves it asks for
    act = _acting.plan(sc, cast, lines, words, total)
    _acting.place_start(cast, act["setup"]["start"])
    # the scene before was in this same place (plan 20 part L): whoever was there stands in the same order, left to
    # right, as they were at its end (unless this scene's acting says where they start), and they are already there
    carry = sc.get("_after") if isinstance(sc.get("_after"), dict) else {}
    same_place = bool(carry) and (str(world.get("place") or "").strip().lower() == str(carry.get("place") or "").strip().lower()
                                  or (bool(world.get("location_id")) and world.get("location_id") == carry.get("location_id")))
    spots = carry.get("spots") or {} if same_place else {}
    known = [c for c in cast if c["id"] in spots]
    if len(known) >= 2 and not act["setup"].get("start"):
        slots = sorted(((c["x"], c["z"], c.get("yaw", 0)) for c in known), key=lambda q: q[0])
        for c, (x, z, yaw) in zip(sorted(known, key=lambda c: float(spots[c["id"]][0])), slots):
            c["x"], c["z"], c["yaw"] = x, z, yaw
    for i, mv in act["moves"].items():
        lines[i]["moves"] = mv
    # the things in the place, before anyone walks: so "walks to the tree", "picks the banana", "opens the door"
    # can walk them to where the thing really stands (Stage 5: director._with_things)
    _acted_things_into_setup(act, cast, world)
    placed = _place_things(sc, act, cast, total, series, _props.lexicon(series), world)
    with_things = _with_things_moves(act, cast, lines, placed[0], world)

    # who walks in (from where the set allows), who arrives later, who steps or paces while talking, who leaves
    # how this scene opens (plan 20 part C): from the episode and the scene's number, so two scenes in a row never
    # open alike and episodes do not repeat one pattern
    show_key, _, ep_no = str(seed_key).rpartition(":")   # "series:episode": the next episode starts two steps on
    ep_turn = (int(hashlib.md5((show_key or ep_no).encode("utf-8")).hexdigest(), 16) % 97
               + (int(ep_no) * 2 if ep_no.isdigit() else 0))
    staging = blocking.STAGINGS[(ep_turn + idx) % len(blocking.STAGINGS)] if len(cast) else None
    if known and len(known) >= max(1, round(len(cast) * 0.6)):   # most of them were just here: nobody walks in again
        staging = "busy"
    elif carry and not same_place and len(cast):
        # the scene before was somewhere else: they arrive here, never just standing in the new place as the picture
        # changes (3 December: the place and the story jumped at every cut and it was hard to follow why)
        if staging not in ("back", "side", "together"):
            staging = ("together", "back", "side")[(ep_turn + idx) % 3]
        for c in cast:   # who works or lives here (the tea-stall owner at his stall) is there already
            c["stays"] = bool(STAYS_RX.search(str(c.get("about") or "")))
    set_things = [(float(p["x"]), float(p["z"]), *_footprint(p)) for p in placed[0]
                  if p.get("how") == "set" and "x" in p and "z" in p]
    # nobody stands in a thing: with people further back and further forward (plan 21 part 1), a spot could fall on
    # the place's things (set out behind them, or popping up in front); they stand just clear of it
    pops = [(float(p["x"]), float(p["z"]), *_footprint(p)) for p in placed[0] if p.get("how") == "pop" and "x" in p and "z" in p]
    blocking.clear_of(cast, set_things + pops)
    trails = blocking.plan(cast, lines, total, world, seed, idx, staging, things=set_things + pops)   # (walks go round
    # a thing that pops up too, even before it does: nobody stands where it will appear)
    if trails:
        world = dict(world, paths=trails)
    journey = _journey(sc, lines, words, act, world, cast, total)   # setting off somewhere: down a road together
    if journey:
        world = dict(world, road={"dest": journey["dest"]}, paths=[])
        _clear_road(placed[0], cast)

    actions, emotions = [], []
    bounced: set = set()   # a happy hop once per character per scene, at most one in a scene: not a dance
    # a budget of the small automatic gestures (plan 20 part B): real people do not nod, point and shrug on every line
    used: dict = {}
    def spend(who, kind, most):
        n = used.get((who, kind), 0)
        if n >= most:
            return False
        used[(who, kind)] = n + 1
        return True
    import random as _r
    rnd = _r.Random(seed * 31 + 7)
    if staging == "busy":   # already there and busy with something as the scene opens (plan 20 part C)
        firsts = {}
        for l in lines:
            if l["who"] and l["who"] not in firsts:
                firsts[l["who"]] = l["s"]
        for j, c in enumerate(cast):
            if any(w["kind"] == "in" for w in c.get("walk") or []):
                continue
            busy = ["look_around", "think", "look_around", "clap"][(seed + j) % 4] if j else rnd.choice(["think", "look_around"])
            end = min(firsts.get(c["id"], total), 3.6)
            if end > 1.0:
                actions.append({"who": c["id"], "type": busy, "t0": round(0.2 + 0.3 * j, 2), "t1": round(end - 0.2, 2)})
    for i, l in enumerate(lines):
        who, emo = l["who"], l["emotion"]
        if who and emo:
            emotions.append({"who": who, "t0": l["s"], "t1": l["e"] + 0.25, "emo": emo})
        gest = _direction_gesture(l["text"]) if who else None
        if gest:   # the script's own direction first: done while they speak
            actions.append({"who": who, "type": gest, "t0": round(l["s"], 2),
                            "t1": round(min(l["e"], l["s"] + (2.4 if gest in ("wag", "sniff", "laugh", "tremble", "dance") else 1.4)), 2),
                            "direction": True})
        elif who and GREET.search(l["text"]) and spend(who, "wave", 1):
            actions.append({"who": who, "type": "wave", "t0": l["s"], "t1": min(l["e"], l["s"] + 1.4)})
        elif (who and emo in ("happy", "excited") and EMPHASIS.search(l["text"]) and who not in bounced
              and len(bounced) < 1 and rnd.random() < 0.6):
            bounced.add(who)
            actions.append({"who": who, "type": "bounce", "t0": l["s"], "t1": min(l["e"], l["s"] + 0.9)})
        elif who and QUESTION.search(l["text"]) and rnd.random() < 0.5 and spend(who, "shrug", 1):
            actions.append({"who": who, "type": "shrug", "t0": l["e"] - 0.8, "t1": l["e"]})
        elif who and emo in ("mysterious", "whisper") and spend(who, "look", 1):
            actions.append({"who": who, "type": "look_around", "t0": l["s"], "t1": l["e"]})
        elif who and POINTING.search(l["text"]) and spend("_scene", "point", 2):   # pointing when the words point
            actions.append({"who": who, "type": "point", "t0": l["s"] + 0.3, "t1": min(l["e"], l["s"] + 1.6)})
        # listeners: mostly still and attentive (they look at the speaker and blink, runtime.js); now and then a nod;
        # a real surprise shows on the nearest one only
        me = next((c for c in cast if c["id"] == who), None)
        near = min((c for c in cast if c["id"] != who), key=lambda c: abs(c["x"] - me["x"]), default=None) if me else None
        for other in cast:
            if other["id"] == who:
                continue
            if emo in ("surprised", "scared") and other is near and EMPHASIS.search(l["text"]):
                emotions.append({"who": other["id"], "t0": l["s"] + 0.3, "t1": l["e"] + 0.3, "emo": emo})
            elif emo in ("happy", "excited") and rnd.random() < 0.3 and spend(other["id"], "nod", 2):
                actions.append({"who": other["id"], "type": "nod", "t0": l["s"] + 0.4, "t1": l["s"] + 1.4})
            elif emo == "sad":
                emotions.append({"who": other["id"], "t0": l["s"] + 0.5, "t1": l["e"], "emo": "sad"})
    # while the narrator speaks, who it names does what it says (plan 20 part M2); the others live (breathing, small
    # weight shifts, looking at each other)
    _narrated_acting(lines, words, cast, total, actions, emotions)
    if sc.get("scene_kind") == "montage":   # a montage scene: the narrator's lines are quick moving views of the place
        for l in lines:
            if not l["who"] and not l.get("narr_who"):
                l["montage"] = True
    tail = lines[-1]["e"] if lines else 0
    last_emo = lines[-1]["emotion"] if lines else ""
    if last_emo in ("happy", "excited") and total - tail > 0.4:
        # a small happy ending by whoever spoke last — a different one each time, and sometimes none (plan 20 part B:
        # a jump at the end of every happy scene was the most repeated thing in an episode)
        star = lines[-1]["who"] or (cast[0]["id"] if cast else None)
        end = rnd.choice(["clap", "bounce", "wave", "jump", None, None])
        if star and end:
            actions.append({"who": star, "type": end, "t0": tail + 0.05, "t1": min(total, tail + (1.25 if end == "jump" else 1.0))})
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
    join = sc.get("_join") or {}
    # how this scene takes over from the one before (plan 20 part L): never a fade — from the sky the last scene
    # looked up into, down from the height it rose to, or simply carrying on in the same place
    if join.get("prev") == "time":
        shots.append({"kind": "sky_down", "t0": 0.0, "t1": max(est_end, 2.6)})
    elif join.get("prev") == "place":
        shots.append({"kind": "establish", "t0": 0.0, "t1": max(est_end, 2.6), "move": "descend", "angle": "eye"})
    elif join.get("prev") == "same":
        shots.append({"kind": "wide", "t0": 0.0, "t1": est_end, "move": "drift", "angle": "eye"})
    else:
        shots.append({"kind": "establish", "t0": 0.0, "t1": est_end,
                      **({"move": "arc", "angle": "low", "reveal": True} if staging == "reveal" else {})})
    kinds = ["close", "ots", "two", "close", "two", "ots"]
    for i, l in enumerate(lines):
        t0 = max(0.0, l["s"] - 0.12)
        if t0 < shots[-1]["t0"] + MIN_SHOT:
            # a first line that starts under the opening shot and goes on long after it gets its own shot when the
            # opening ends (it was skipped: a 13 s first line kept the far opening view on screen the whole time)
            if len(shots) == 1 and shots[0].get("t1") and l["e"] - shots[0]["t1"] > 2.0:
                t0 = shots[0]["t1"]
            else:
                continue
        cam = act["camera"].get(i)
        if cam and cam["shot"] != "thing":   # the shot the script asked for (a thing's shot is cut in by _story)
            on = cam.get("on") or l["who"] or (cast[0]["id"] if cast else None)
            other = cam.get("with") or next((c["id"] for c in cast if c["id"] != on), None)
            kind = {"close": "close", "two": "two", "over_shoulder": "ots", "wide": "wide", "high": "high"}[cam["shot"]]
            if kind in ("two", "ots") and not other:
                kind = "close"
            want = kind
            here = SIZE.get(shots[-1]["kind"])
            if here is not None and kind in SIZE and abs(SIZE[kind] - here) >= 2:   # one size step at a time
                kind = ("ots" if other else "medium") if SIZE[kind] > here else "two" if other else "wide"
            shots.append({"kind": kind, "t0": t0, "target": on, "other": other, "asked": True,
                          **({"want": want} if kind != want else {})})
            continue
        if l["who"]:
            # a shot holds 5-8 seconds (plan 20 part A): the next line keeps it unless it has run long enough
            prev = shots[-1]
            held = t0 - prev["t0"]
            if prev["kind"] in SIZE and not prev.get("asked") and held < SHOT_MIN:
                continue
            other = next((c["id"] for c in cast if c["id"] != l["who"]), None)
            shots.append({"kind": _next_size(prev, l, lines, i, other, seed), "t0": t0, "target": l["who"],
                          **({"other": other} if other else {})})
        else:
            # the narrator: the place itself, not people posing. A slow sweep across the set, the camera rising
            # over it, or (outdoors) a look at the place's main view; what the words name cuts in on top (_story)
            narr = sum(1 for s in shots if s["kind"] in NARRATION)
            view = _sets.FOCUS.get(str(world.get("preset") or "")) if str(world.get("preset") or "") not in _sets.INDOOR else None
            kinds_n = ["scenic", "landmark", "high"] if view else ["scenic", "high"]
            if l.get("narr_who") and not l.get("montage"):   # the narrator names someone doing something: follow them doing it (part M2)
                if not (shots[-1].get("narr_who") == l["narr_who"] and t0 - shots[-1]["t0"] < SHOT_MIN):
                    shots.append({"kind": "medium", "t0": t0, "target": l["narr_who"], "narr": True,
                                  "narr_who": l["narr_who"], "move": "follow", "angle": "eye"})
                continue
            if l.get("montage") and l["e"] - t0 >= 2 * 1.6:   # a summary: two to four short moving views
                n = max(2, min(4, int((l["e"] - t0) // 1.6)))
                moves = [("scenic", "drift"), ("high", "arc"), ("wide", "creep"), ("landmark" if view else "scenic", "rise")]
                for m in range(n):
                    k, mv = moves[(m + seed) % len(moves)]
                    shots.append({"kind": k, "t0": t0 + m * (l["e"] - t0) / n, "narr": True, "montage": True,
                                  "move": mv, "angle": "high" if k == "high" else "eye",
                                  **({"at": view} if k == "landmark" else {})})
                continue
            if shots[-1].get("narr") and t0 - shots[-1]["t0"] < SHOT_MIN:
                continue   # the narrator goes on: the same slow view goes on with it
            k = kinds_n[(narr + seed) % len(kinds_n)]
            shots.append({"kind": k, "t0": t0, "narr": True, **({"at": view} if k == "landmark" else {})})
            # a long narration: the place first, then the story's people while the narrator talks (the whole group,
            # one after another, two together), a new shot about every 5 s. One place view held 13 s, line after
            # line, showed the characters as dots for most of a narrated scene (2 December)
            here = [c["id"] for c in cast if (c.get("show") is None or c["show"] <= t0 + 1.0)
                    and (c.get("hide") is None or c["hide"] > l["e"])]
            span = l["e"] - t0
            if here and span >= 9.0:
                n = min(4, int(span // 4.5))
                for m in range(1, n):
                    who = here[(m - 1 + narr + seed) % len(here)]
                    other = next((i for i in here if i != who), None)
                    plan = [("wide", None), ("medium", who), ("two", who) if other else ("medium", who)][(m - 1) % 3]
                    sh = {"kind": plan[0], "t0": t0 + m * span / n, "narr": True}
                    if plan[1]:
                        sh.update({"target": plan[1], "move": "drift"})
                        if plan[0] == "two":
                            sh["other"] = other
                    shots.append(sh)
    # how it hands over to the next scene: rising into the sky when time passes, craning up and away to another
    # place, the camera at rest when the same place carries on, rising away at the end of the episode
    out = {"time": "sky_up", "place": "crane_up", "end": "crane_up"}.get(join.get("next"))
    if out and total - tail > 0.6 and tail - shots[-1]["t0"] >= MIN_SHOT:
        shots.append({"kind": out, "t0": max(tail - 0.4, shots[-1]["t0"] + MIN_SHOT)})
    elif not join and last_emo in ("happy", "excited") and total - tail > 1.0 and tail - shots[-1]["t0"] >= MIN_SHOT:
        shots.append({"kind": "pull", "t0": tail})
    for i, s in enumerate(shots):
        s["t1"] = shots[i + 1]["t0"] if i + 1 < len(shots) else total
        s["t0"], s["t1"] = round(s["t0"], 3), round(s["t1"], 3)
    shots = [s for s in shots if s["t1"] - s["t0"] > 0.05]
    _camera_moves(shots, lines, seed)

    _keep_on_set(shots, cast)
    # what the narration talks about, on screen at the word (studio/anim3d/story.py, web/studio3d/story.js)
    # the show's characters who are not in this scene, in case a line names one (a thought bubble shows them)
    here_names = {c["name"].lower() for c in cast}

    def _here(c: dict) -> bool:
        # (3 December: Danny is in the vault twice, as "Danny" and "डैनी"; with Danny on set, "अरे डैनी!" put the
        # other copy of him in a thought bubble over everyone's heads. Someone here under any spelling is not absent.)
        names = [c.get("name"), c.get("name_hi")]
        return any(n and (str(n).lower() in here_names or any(_same_name(str(n), h["name"]) for h in cast)) for n in names)

    absent = [{"id": re.sub(r"\W+", "_", str(c.get("name", "")).lower()).strip("_") or "x", "name": c["name"],
               "design": toon.design_in_show(c, fmt, series.get("characters"))}
              for c in (series.get("characters") or [])[:12] if c.get("name") and not _here(c)]
    story, shots = _story(sc, cast, lines, spans, words, total, shots, emotions, actions, world, act, series, placed,
                          absent)
    _round_pops(cast, story["props"])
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
    asked = [s for s in shots if s.get("asked") or s["kind"] == "insert"]   # (a thing being shown wins too)
    comings = [w for w in comings if not any(min(w["t1"], a["t1"]) - max(w["t0"], a["t0"]) > 0.4 for a in asked)]
    if comings:   # (a shot the script asked for wins over these)
        shots = _overlay(shots, comings, total)

    shots = _camera_rules(shots, lines, cast, words, total, emotions)   # group shots, reactions, no long still shots
    for k, sh in enumerate(shots):   # an asked shot made a step smaller or bigger: as asked, when what is before it allows
        want = sh.pop("want", None)
        before = SIZE.get(shots[k - 1]["kind"]) if k else None
        if want and (before is None or abs(SIZE[want] - before) <= 1):
            sh["kind"] = want
    ridden = {p["id"] for p in story["props"] if p.get("ridden")}
    if ridden:   # getting into a vehicle and driving off: a wide shot, so we see them climb in and go
        t_in = min(r["t0"] for r in rides if r["prop"] in ridden)
        shots = _overlay(shots, [{"kind": "wide", "t0": round(max(0.0, t_in - 0.2), 2), "t1": total, "ride": True}], total)
    if journey:   # from the journey's start the camera travels with them
        shots = _journey_shots(shots, journey)
    # "a few days later", "next morning": never a fade (plan 20 decision 5) — the camera rises into the sky as the
    # light changes and comes back down to the place
    for e in time_events:
        if e["to"] == "later" and e["t"] + 1.0 < total:
            mid = round(min(total, e["t"] + 1.4), 2)
            shots = _overlay(shots, [{"kind": "sky_up", "t0": round(max(0.0, e["t"] - 0.2), 2), "t1": mid},
                                     {"kind": "sky_down", "t0": mid, "t1": round(min(total, mid + 1.6), 2)}], total)

    shots = _tidy_shots(shots, story, total)   # no flash cuts, no cut to the invisible, no long empty place shots
    shots = _break_long(shots, cast)   # a shot of people held 12 s or more: a new view about every 6 s; a long wide one too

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
    walk_styles = _walk_styles(cast, emotions)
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
                  "walk": c.get("walk") or [], "show": c.get("show"), "hide": c.get("hide"), "night_rim": night,
                  **({"walk_styles": walk_styles[c["id"]]} if walk_styles.get(c["id"]) else {})}
                 for c in cast],
        "lines": [{"who": l["who"], "s": l["s"], "e": l["e"]} for l in lines],
        "words": spoken, "actions": actions, "emotions": emotions, "shots": shots, "story": story,
        # the mouth's shapes from the voice itself (studio/lipsync.py), when Rhubarb is downloaded: [[start, end, shape]]
        "mouth": [list(m) for m in sc.get("_mouth") or [] if isinstance(m, (list, tuple)) and len(m) == 3],
        "staging": staging,   # how the scene opens (plan 20 part C), for the checks
        "layout": layout,     # how the cast stands (plan 21 part 1): the next scene never has the same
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
    # a word that, in this scene, means a thing already set up here: not another thing. "गाड़ी" is a car in the
    # word list, but where the scene has its cart and the acting step heard "गाड़ी" as that cart, no car drives in
    # (2 December: four cars drove into a haunted house while the friends sat in their cart)
    means = {}
    for m0 in sc.get("mentions") or []:
        if isinstance(m0, dict):
            for w0 in str(m0.get("said") or "").split():
                if storyfx._key(w0):
                    means[storyfx._key(w0)] = str(m0.get("what") or "").strip().lower()
    present = {str(t.get("thing") or "").strip().lower() for t in act["setup"].get("things") or [] if isinstance(t, dict)}

    def _means_other(c: dict) -> bool:
        what = means.get(c.get("word") or "")
        if c.get("kind") != "prop" or not what or what not in present:
            return False
        # the same thing by another name ("lamp" / "magic lamp") shares a whole word; "car" and "cart" do not
        return not (set(re.findall(r"[a-z]+", what)) & set(re.findall(r"[a-z]+", str(c["name"]).lower())))
    cues = [c for c in cues if not _means_other(c)]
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
            # (plan 20 part A: no cut to them any more — a cut at every name made the picture jump; they react where
            # they are, and the camera stays with the scene)
            # (no automatic nod at their name any more — plan 20 part B: nods were the most repeated movement; they
            # turn to whoever is talking, runtime.js)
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
    taken: list[tuple[float, float]] = []    # (x, half its width) of the things put in so far: each gets its own room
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
            extra.append({"kind": "insert", "t0": c["t0"] + 0.15, "t1": min(total, c["t0"] + 2.6), "target": pid0})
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
                                "cart", "scooter", "cow", "zebra")
            out = 1
            if who:   # on the outer side of whoever names it, a little in front: never between the characters
                me = next(x for x in cast if x["id"] == who)
                out = -1 if me["x"] <= cx else 1
                x = (lo if out < 0 else hi) + out * (2.6 if big else 1.7)
            else:
                x = free.pop(0) if free else cx
            half = 1.4 if big else 0.6   # two things named one after the other never stand in one spot (2 December:
            for _ in range(6):           # a cow and a dog Chotu named were drawn inside each other)
                if not any(abs(x - tx) < half + th for tx, th in taken):
                    break
                x += out * (half + 0.7)
            if c.get("place") not in ("tree", "hand") and c["how"] != "bubble":
                taken.append((x, half))
            how, p_t0 = c["how"], t0
            if c.get("place") == "tree":   # hanging on a tree: it was there all along, the words point to it
                how, p_t0 = "hang", 0.0
            elif c.get("place") == "hand" and who:   # held by whoever says it
                how = "hand"
            elif (c["name"] in HOLDABLE and c["how"] == "pop" and not c.get("place") and not c.get("in")
                    and int(c.get("count") or 1) == 1 and _carrier(lines, li, who, c["name"])):
                who = _carrier(lines, li, who, c["name"])   # a small thing shown or carried is in a hand (HOLDABLE)
                others = [i for i in ids if i != who]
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
                extra.append({"kind": "insert", "t0": show_at, "t1": min(total, show_at + (2.8 if how == "fly" else 2.5)),
                              "target": pid})
            looks.append({"t0": t0 + 0.1, "t1": min(t1, t0 + 2.6), "prop": pid, "who": ids})
            # the one who names it points it out (once a scene, and not while holding it): the thing is used, not just
            # shown (plan 20 part D)
            if (who and how != "hand" and not any(x.get("named_thing") for x in actions)
                    and sum(1 for x in actions if x.get("type") == "point") < 2):   # (the scene's two points at most)
                actions.append({"who": who, "type": "point", "t0": round(t0 + 0.15, 2), "t1": round(min(total, t0 + 1.5), 2),
                                "named_thing": pid})
            for o in others[:1] if (int(t0 * 10) % 2 == 0) else []:   # a thing appears: the nearest one, sometimes, is surprised
                emotions.append({"who": o, "t0": t0 + 0.2, "t1": min(t1, t0 + 1.8), "emo": "surprised"})
        else:
            if indoor and (c["name"] in storyfx.SKY_FX or c["name"] in ("rain", "snowfall")):
                continue   # inside a train or a room the rain is heard (studio/sfx.py), not falling through the ceiling
            f = {"name": c["name"], "t0": t0, "t1": t1}
            if "color" in c:
                f["color"] = c["color"]   # blue sparkles, golden fireworks
            if c["name"] == "sparkles":
                f["who"] = who
            if c.get("motion"):
                f["motion"] = c["motion"]   # the sun or moon rises, sets, or is just there
            fx.append(f)
            if c["name"] in ("sun", "moon"):
                _sky_reaction(c, f, t0, total, who, ids, cx, extra, looks, emotions, actions)
                continue
            if c["name"] in storyfx.SKY_FX:
                extra.append({"kind": "sky", "t0": max(0.0, t0 - 0.1), "t1": min(total, t0 + 2.5)})
                # up and towards the camera's side, so the faces show, lifted in wonder
                looks.append({"t0": t0, "t1": min(total, t0 + 3.0), "at": [round(cx, 2), 9.0, 12.0], "who": ids})
                for o in others:
                    emotions.append({"who": o, "t0": t0 + 0.2, "t1": min(total, t0 + 2.2), "emo": "surprised"})
                if who:
                    actions.append({"who": who, "type": "point", "t0": t0, "t1": min(total, t0 + 1.6)})
    _into_containers(props, series)
    _apply_vanish(props, lines, vault)
    return {"props": props, "fx": fx, "looks": script_looks + looks_named + looks}, _overlay(shots, extra, total)


_VANISH_RE = re.compile(r"\b(?:disappear\w*|vanish\w*)\b|गायब|ग़ायब|ओझल", re.I)
_KEEP_FURNITURE = {"table", "bench", "chair", "sofa", "stool", "log", "charpai", "bed", "desk", "tree"}


def _apply_vanish(props: list, lines: list, vault: list | None = None) -> None:
    """When a line says a portable prop disappears/vanishes, end it at that line instead of keeping it all scene."""
    for ln in lines or []:
        txt = str(ln.get("text") or "")
        if not _VANISH_RE.search(txt):
            continue
        t_end = float(ln.get("e") or ln.get("s") or 0)
        if t_end <= 0.5:
            continue
        m = storyfx.thing_named(txt, vault)
        if not m or m[1] != "prop" or m[0] in _KEEP_FURNITURE:
            continue
        for p in props:
            if p.get("name") == m[0] and float(p.get("t1") or 0) > t_end and float(p.get("t0") or 0) + 0.5 < t_end:
                p["t1"] = round(t_end, 3)


def _sky_reaction(c: dict, f: dict, t0: float, total: float, who, ids: list, cx: float, extra: list, looks: list,
                  emotions: list, actions: list) -> None:
    """The sun or moon as the words say (plan 20 part E): rising or setting, it is shown and some look towards the
    horizon (not all, not straight up), feeling what fits — glad for a sunrise, calm for a sunset; simply there
    ("धूप", a plain mention), it stays in the sky with no fuss."""
    motion = f.get("motion") or "stay"
    if motion == "stay":
        return
    extra.append({"kind": "sky", "t0": max(0.0, t0 - 0.1), "t1": min(total, t0 + 2.8)})
    height = 6.0 if motion == "rise" else 3.0   # a rising sun is a little up; a setting one sits on the horizon
    k = int(round(t0 * 10))
    # the one who says it and every second other one look; the rest stay with the scene
    watchers = [i for j, i in enumerate(ids) if i == who or (j + k) % 2 == 0] or ids[:1]
    looks.append({"t0": t0, "t1": min(total, t0 + 3.2), "at": [round(cx + (2.0 if k % 2 else -2.0), 2), height, 14.0],
                  "who": watchers})
    feel = "happy" if motion == "rise" else "calm"
    for o in watchers:
        if o != who:
            emotions.append({"who": o, "t0": t0 + 0.3, "t1": min(total, t0 + 2.6), "emo": feel})
    if who and motion == "rise" and k % 3 != 0:   # now and then the speaker points it out
        actions.append({"who": who, "type": "point", "t0": t0 + 0.2, "t1": min(total, t0 + 1.6)})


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
        from studio.anim3d import story as _story
        in_thing = None
        if where.startswith(("on ", "in ")) and where not in ("on_tree", "on tree", "on the tree"):
            cand = where.split(None, 1)[1].removeprefix("the ").strip()
            m_box = storyfx.thing_named(cand, vault)
            box_name = m_box[0] if m_box and m_box[1] == "prop" else cand
            if box_name in _story.CONTAINERS or box_name == "table":
                in_thing = box_name
        try:
            n = max(1, min(5, int(th.get("count") or 1)))
        except (TypeError, ValueError):
            n = 1
        if name in out and not where.startswith(("at:", "in_hand:")):   # a second group of the same thing: beside the first
            x += 1.3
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
            # several of one thing: each on its own spot of a small cluster (before 2 December the first two stood
            # on the very same spot: five lanterns looked like a pile of two)
            dx, dz = SPREAD[j] if n > 1 else (0.0, 0.0)
            p = {"id": pid, "name": name, "how": how, "t0": 0.0, "t1": total, "who": holder["id"] if holder else None,
                 "x": round(x + dx, 2), "z": round(pz + dz, 2)}
            if in_thing:
                p["in_thing"] = in_thing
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

# ---------------------------------------------------------------- a film-like camera (plan 20, part A)
# how big people are in each kind of shot, wide to close: a cut moves at most one step, so nobody jumps big ↔ small
SIZE = {"wide": 0, "two": 1, "medium": 2, "ots": 2, "close": 3}
SHOT_MIN = 5.0   # a talking shot holds at least this long before the next line may change it (5-8 s a shot)
_STRONG = ("surprised", "scared", "shocked", "angry", "sad", "excited")


def _next_size(prev: dict, l: dict, lines: list, i: int, other, seed: int) -> str:
    """The next talking shot: a strong line may come closer, two people trading quick lines are seen together, and
    the size changes one step at a time from the shot before."""
    import random as _r
    rnd = _r.Random(seed * 7919 + i)
    strong = l["emotion"] in _STRONG or bool(EMPHASIS.search(l["text"]))
    quick = (i + 1 < len(lines) and lines[i + 1]["who"] and lines[i + 1]["who"] != l["who"]
             and lines[i + 1]["s"] - l["e"] < 1.2 and l["e"] - l["s"] < 4.0)
    if quick and other:
        want = ["two", "ots"]
    elif strong:
        want = ["close", "ots"] if other else ["close", "medium"]
    else:
        want = (["ots", "two", "medium", "wide"] if other else ["medium", "wide", "close"])
    here = SIZE.get(prev["kind"], 0 if prev["kind"] in ("establish", "pull") else 1)
    near = [k for k in want if abs(SIZE[k] - here) <= 1 and (k not in ("two", "ots") or other)]
    if not near:   # what the line wants is two steps away: one step towards it now
        step = here + (1 if min(SIZE[k] for k in want) > here else -1)
        near = [k for k, v in SIZE.items() if v == step and (k not in ("two", "ots") or other)] or ["medium"]
    pool = near
    pick = pool[0] if rnd.random() < 0.6 else rnd.choice(pool)
    if pick == prev["kind"] and len(pool) > 1 and rnd.random() < 0.5:   # the same size again: now and then another
        pick = next(k for k in pool if k != prev["kind"])
    return pick


# the camera's move and height in a shot, from what the moment feels like (a real operator's choices, varied)
_MOVES = {
    "calm": [("push", "eye"), ("drift", "eye"), ("hold", "eye"), ("drift", "high")],
    "happy": [("arc", "eye"), ("drift", "eye"), ("push", "low"), ("follow", "eye")],
    "excited": [("arc", "low"), ("push", "low"), ("follow", "eye")],
    "tense": [("push", "low"), ("handheld", "eye"), ("creep", "low")],
    "sad": [("pull", "high"), ("hold", "high"), ("drift", "eye")],
    "wonder": [("rise", "low"), ("arc", "low"), ("push", "eye")],
}
_FEEL = {"surprised": "tense", "scared": "tense", "mysterious": "tense", "whisper": "tense", "angry": "tense",
         "shocked": "tense", "happy": "happy", "excited": "excited", "sad": "sad", "calm": "calm"}


def _camera_moves(shots: list, lines: list, seed: int) -> None:
    """Each shot gets a move (push in, drift, arc, follow, handheld, rise, pull, a still hold) and a height (eye level,
    low, high) from the feeling of what is said in it — never the same move twice in a row."""
    import random as _r
    last = None
    for k, s in enumerate(shots):
        if s.get("move"):
            continue
        said = [l for l in lines if l["s"] < s["t1"] and l["e"] > s["t0"]]
        emo = next((l["emotion"] for l in said if l["emotion"]), "")
        feel = _FEEL.get(emo, "wonder" if s.get("narr") else "calm")
        rnd = _r.Random(seed * 104729 + k)
        options = [m for m in _MOVES[feel] if m[0] != last] or _MOVES[feel]
        move, angle = rnd.choice(options)
        s["move"], s["angle"] = move, angle
        last = move


# ---------------------------------------------------------------- camera rules (plan 14, Stage 4)
GROUP = re.compile(r"^(?:सब|सभी|सबको|सबने|सबका|सबकी|तीनों|दोनों|चारों|पाँचों|दोस्तों|साथियों|everyone|everybody|all|guys|friends)$", re.I)
KEEP = ("insert", "sky", "bubble", "landmark", "scenic", "high", "establish", "pull", "sky_up", "sky_down",
        "crane_up")   # shots the rules never cut into


JOIN_KINDS = {"crane_up", "sky_up", "sky_down"}   # the moves that join scenes: short on purpose
PLACE_ONLY = {"scenic", "landmark", "high"}         # shots of the place alone (the narrator's views)
FLASH = 1.0   # shorter than this, a shot is a flash, never on its own (those measured were 0.25-0.8 s; 1-1.5 s shots
              # are the quick reactions and story cuts timed to a word, and stay)
PLACE_MAX = 5.0                                      # a shot of the place alone, at most


def _tidy_shots(shots: list, story: dict, total: float) -> list:
    """The last look over a scene's shots (2 December, from the first two episodes of a show):
    - no flash cut: a shot under FLASH seconds (not a scene-joining move) goes into the shot before it, or at the
      start the next shot simply starts at 0 (four of six scenes opened with a 0.3 s flash);
    - no cut to something that cannot be seen: an insert on a thing with no look, or one too small to make out
      (a dark, nearly empty frame for 3-6 s);
    - no long empty place shots: a shot of the place alone lasts PLACE_MAX seconds, then the narration goes on over
      the characters (a slow wide shot), instead of 10-15 s of a house front."""
    props = {p.get("id"): p for p in story.get("props") or []}

    def unseen(sh: dict) -> bool:
        if sh.get("kind") != "insert" or sh.get("asked"):
            return False
        p = props.get(sh.get("target"))
        if p is None:
            return False   # (an insert on a place or a person: framed by its own rules)
        if str(p.get("name", "")).startswith("vault:") and not (p.get("recipe") or p.get("model")):
            return True
        size = float(p.get("size") or 0.6) * float(p.get("scale") or 1.0)
        return size < 0.3

    out: list = []
    start = None   # a flash at the very start: the next shot begins at its time
    for sh in sorted((dict(s) for s in shots), key=lambda s: s["t0"]):
        dur = sh["t1"] - sh["t0"]
        if unseen(sh) or (dur < FLASH and sh.get("kind") not in JOIN_KINDS and not sh.get("asked")):
            if out:
                out[-1]["t1"] = max(out[-1]["t1"], sh["t1"])
            elif start is None:
                start = sh["t0"]
            continue
        if start is not None:
            sh["t0"], start = start, None
        if sh.get("kind") in PLACE_ONLY and not sh.get("montage") and dur > PLACE_MAX + 1.0:
            cut = round(sh["t0"] + PLACE_MAX, 2)
            out.append(dict(sh, t1=cut))
            out.append({"kind": "wide", "t0": cut, "t1": sh["t1"], "move": "creep", "angle": "eye", "narr": True})
            continue
        out.append(sh)
    if not out:
        return shots
    out[0]["t0"] = 0.0
    out[-1]["t1"] = max(out[-1]["t1"], total)
    for a, b in zip(out, out[1:]):   # one after another, no gap and no overlap
        a["t1"] = b["t0"]
    return out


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
    for w in words:   # 1. the group, at its word — no longer cut in (plan 20 part A: it jumped wide and back; the
        if True:      #    steadier shots already show the group, and a cut at every "सब" made the picture jump)
            break
        if GROUP.match(storyfx._key(w.get("w", ""))):
            t0 = float(w["s"])
            if t0 > MIN_SHOT and free(t0, min(total, t0 + 2.2)):
                extra.append({"kind": "wide", "t0": t0, "t1": min(total, t0 + 2.2), "group": True})
                groups += 1
    for l in lines:   # 2. a listener's reaction at the end of a surprising line
        if reacts >= 1 or not l["who"] or l["e"] - l["s"] < 3.2:   # one listener's reaction a scene at most
            continue
        if l["emotion"] not in ("surprised", "scared", "shocked"):   # only a real surprise or fright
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


def _no_long_shots(shots: list, longest: float = 11.0, piece: float = 7.0) -> list:
    """A shot of people talking longer than `longest` seconds changes angle every `piece` seconds, one size at a time
    (a close-up goes to over the shoulder, never straight to a wide shot)."""
    turn = {"close": ["close", "ots", "two"], "ots": ["ots", "two", "ots"], "two": ["two", "ots", "two"],
            "wide": ["wide", "two", "wide"], "medium": ["medium", "two", "medium"]}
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


SPREAD = [(0.0, 0.0), (0.6, 0.15), (-0.6, 0.15), (0.3, -0.5), (-0.3, -0.5)]   # where each of several things stands
NEED_HAND = {"hold", "eat", "peel", "throw", "read", "bat"}   # these use the thing in the character's hand
DEFAULT_THING = {"read": "book", "cook": "pot", "bat": "bat", "kick": "ball"}   # the thing when none is named
# vehicles people get into (web/studio3d/story.js draws them with clear glass or open sides, so who sits inside shows)
VEHICLES = {"car", "auto", "bus", "tractor", "cart", "scooter", "bicycle"}
ROAD_AWAY = {"city_street", "highway", "bus_stop", "village"}   # places whose road runs away from the camera
VEHICLE_LEN = {"car": 2.2, "auto": 1.7, "bus": 4.4, "tractor": 1.6, "cart": 2.8, "scooter": 1.2, "bicycle": 1.3}   # as drawn
VEHICLE_BOX = {"cart": (-1.05, 2.6, 0.65)}   # as story.js draws it: from the back to the bullock's nose, half its width
SEAT_THINGS = {"bench": 1.3, "chair": 1.2, "sofa": 1.4, "stool": 1.2, "log": 1.4, "charpai": 1.4}   # thing -> size
RIDE_SCALE = {"boat": 2.8, "car": 2.0, "auto": 1.9, "bus": 2.0, "tractor": 1.9, "cart": 1.9, "scooter": 1.5, "bicycle": 1.45}
def _footprint(p: dict) -> tuple[float, float]:
    """Half the floor a placed thing takes up, (along x, along z), as it is drawn: nobody stands inside it."""
    name = str(p.get("name") or "").removeprefix("vault:")
    sc = float(p.get("scale") or 1)
    if name in VEHICLE_BOX:   # drawn off its middle (the bullock out in front): from its middle, as far as it reaches
        x0, x1, hz = VEHICLE_BOX[name]
        return round(max(-x0, x1) * sc, 2), round(hz * sc, 2)
    if name in VEHICLE_LEN:
        half = VEHICLE_LEN[name] * sc / 2
        return round(half, 2), round(half * 0.45, 2)
    if name in SEAT_THINGS:
        return round(0.6 * sc, 2), round(0.35 * sc, 2)
    half = max(0.15, float(p.get("size") or 0.6) * sc / 2)
    return round(half, 2), round(half, 2)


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
            side = -1 if p["x"] >= c["x"] else 1   # stand beside it, on their own side, clear of it
            fx, fz = _footprint(p)   # (a fixed 0.85 m from its middle put Kallu inside a 4 m cart; 2 December)
            if fx > 1.2:   # a long thing (a cart, a car): in front of it, towards their own end
                to = [round(p["x"] + side * min(fx * 0.5, 0.9), 2), round(min(2.4, p["z"] + fz + 0.75), 2)]
            else:
                to = [round(p["x"] + side * (fx + 0.6), 2), round(min(2.4, max(-3.0, p["z"] + 0.45)), 2)]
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
    ready: dict[str, float] = {}   # when what they picked up is in their hand: what they do with it comes after

    def pose(who, kind, t0, t1):   # ("thing": an action with a thing the script asked for: never left out for a gesture)
        actions.append({"who": who, "type": kind, "t0": round(t0, 2), "t1": round(min(total, max(t0 + 0.4, t1)), 2),
                        "thing": True})

    for th in sorted(items, key=lambda x: x["t"]):
        c = by_id.get(th["who"])
        if not c:
            continue
        a, pid = th["act"], th.get("pid")
        t = _arrive(c, th["t"]) if th.get("walks") else th["t"]
        if a in ("throw", "eat", "peel", "give", "put") and c["id"] in ready:   # (picked up first, then used)
            t = max(t, ready[c["id"]] + 0.15)
        end = max(th.get("end", t + 1.5), t + 1.2)
        p = pos.get(pid)
        if a in ("pick", "hold") and pid:
            if a == "pick":
                pose(c["id"], "reach_up" if p and p.get("how") == "hang" else "reach_down", t, t + 0.9)
            states.setdefault(pid, []).append({"t": round(t + (0.6 if a == "pick" else 0), 2), "how": "hand", "who": c["id"]})
            held[c["id"]] = pid
            ready[c["id"]] = t + (0.6 if a == "pick" else 0)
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
        elif a == "sit" and p and (p.get("name") in SEAT_THINGS or p.get("name") in VEHICLES):   # on the bench (chair,
            # sofa...) or up on the cart's seat: sitting on it (a cart was sat "on the ground" inside it; 2 December)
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
    """The light changing as the narration says: night falls, evening, morning (through the colours of dawn);
    "a few days later" goes up into the sky and back (no fade); "suddenly" jolts the camera. Each at the line that
    says it."""
    out = []
    for l in lines:
        for kind, rx in TIME_WORDS:
            m = rx.search(l.get("text") or "")
            if m and not any(e["to"] == kind for e in out):
                first = m.group(0).split()[0]
                t = next((float(w["s"]) for w in words if l["s"] - 0.05 <= float(w["s"]) <= l["e"] + 0.05
                          and storyfx._key(first) and storyfx._key(first) in storyfx._key(w.get("w", ""))), l["s"])
                out.append({"t": round(t, 2), "to": kind})
                if kind == "day":   # morning comes through dawn: pink and gold first, then the day (plan 20 part I)
                    out[-1]["to"] = "dawn"
                    out.append({"t": round(min(total, t + 2.6), 2), "to": "day"})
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
    if t0 is None and sc.get("scene_kind") == "travel" and lines:   # a travel scene: on the road from its first line
        t0, dest_text = lines[0]["s"] + 0.3, str(sc.get("activity") or "")
    if t0 is None or total - t0 < 2.5:
        return None
    dest = next((k for k, rx in DESTINATIONS if re.search(rx, dest_text + " " + str(sc.get("setting") or ""), re.I)), "mountain")
    walkers = sorted([c for c in cast if (c.get("show") is None or c["show"] <= t0) and (c.get("hide") is None or c["hide"] > t0)],
                     key=lambda c: c["x"])
    if not walkers:
        return None
    dur = total - t0
    # an easy walking pace (JOURNEY_SPEED), down the road, short of the far place at its end (runtime.js journeyRoad).
    # At 28 units in a minute (about 0.5 a second) the legs stepped far faster than they moved and slid (4 December)
    n = len(walkers)
    # side by side by their real width (the round पंखु is far wider than a child), in two rows when more than three:
    # a fixed 1.1 apart put them inside each other (4 December)
    # (the shorter ones a step ahead: seen from ahead, where the faces are, the taller ones show over them; 4 December:
    # the bird's wings covered both children's faces)
    tall = {"critter": 1.5, "animal": 1.2}
    by_h = sorted(walkers, key=lambda c: -tall.get(c["design"].get("type"), 2.1) * float(c["design"].get("scale", 1)))
    rows = [walkers] if n <= 3 else [by_h[: (n + 1) // 2], by_h[(n + 1) // 2:]]
    lane: dict = {}
    for r, row in enumerate(rows):
        row = sorted(row, key=lambda c: c["x"])
        widths = [(2 * blocking._body(c) + 0.55) * (1.4 if r else 1.0) for c in row]   # (the row ahead wider apart: the others seen between them)
        x = -sum(widths) / 2
        for c, w in zip(row, widths):
            lane[c["id"]] = (x + w / 2, r * 1.9 + (0.3 if len(lane) % 2 else 0.0))   # (the second row behind)
            x += w
    # first onto the road, each to their own place in the group, all getting there at the same moment; then down it
    # together at one pace, so the gaps between them stay as they are the whole way
    starts = {}
    for c in walkers:
        last = [w for w in c.get("walk") or [] if w["t0"] < t0]
        starts[c["id"]] = last[-1]["pts"][-1] if last and last[-1]["t1"] <= t0 else [c["x"], c["z"]]
    entry = {cid: (road_x(-2.0 - b) + o, -2.0 - b) for cid, (o, b) in lane.items()}
    te = min(dur * 0.3, max(1.2, max(math.dist(starts[cid], entry[cid]) for cid in lane) / blocking.STEP_SPEED))
    t_road = t0 + te
    dist = min(60.0, JOURNEY_SPEED * (total + 0.5 - t_road))   # (the far place stands at -105, as wide as 26 around)
    for c in walkers:
        start, (ex, ez) = starts[c["id"]], entry[c["id"]]
        c["walk"] = [w for w in c.get("walk") or [] if w["t1"] <= t0]   # what they did before; nothing after
        c["hide"] = None
        off, back = lane[c["id"]]
        c["walk"].append({"t0": round(t0, 2), "t1": round(t_road, 2), "kind": "move",
                          "pts": [[round(start[0], 2), round(start[1], 2)], [round(ex, 2), round(ez, 2)]]})
        pts = [[round(ex, 2), round(ez, 2)]]
        for k in range(1, 9):
            z = ez - dist * k / 8
            pts.append([round(road_x(z) + off, 2), round(z, 2)])
        c["walk"].append({"t0": round(t_road, 2), "t1": round(total + 0.5, 2), "pts": pts, "kind": "move", "road": True})
    return {"t0": round(t0, 2), "t1": round(total, 2), "dest": dest}


JOURNEY_SPEED = 1.5   # set units a second on a road walk: a stroll (an easy walk is blocking.SPEED, 2.6)


def _round_pops(cast: list, props: list) -> None:
    """Things that pop up in front of the cast when named are placed after the walks are planned: a walk that would
    pass through one once it is there goes round it, in the same time."""
    for c in cast:
        for w in c.get("walk") or []:
            if w.get("road"):
                continue
            things = [(float(p["x"]), float(p["z"]), *_footprint(p)) for p in props
                      if p.get("how") == "pop" and p.get("x") is not None and float(p.get("t0") or 0) < w["t1"]
                      and (p.get("t1") is None or float(p["t1"]) > w["t0"])]
            if things and blocking._clash(c, w["pts"], w["t0"], w["t1"], [], things):
                way = blocking._round(c, w["pts"], w["t0"], w["t1"], cast, things, tries=5)
                # in the same time (a little quicker round it), and still clear of everyone: brushing a small thing
                # is better than walking through someone
                if way and not blocking._clash(c, way[0], w["t0"], w["t1"], cast, things):
                    w["pts"] = way[0]


def _clear_road(placed: list, cast: list) -> None:
    """Things standing where the road now runs (a bench, a kite on the grass), or between the cast and the road, are
    moved to the side: the walkers went straight through them (4 December)."""
    span = max((abs(float(c["x"])) + blocking._body(c) for c in cast), default=2.0)   # where the cast stands
    for p in placed:
        if p.get("how") != "set" or "x" not in p or "z" not in p:
            continue
        z, x = float(p["z"]), float(p["x"])
        hx, _ = _footprint(p)
        if -6.0 < z < 3.0 and abs(x) < span + 0.6 + hx:   # on the way from where they stood onto the road
            p["x"] = round((1 if x >= 0 else -1) * (span + 1.0 + hx), 2)
        elif z < 3.0 and abs(x - road_x(z)) < 2.2 + hx:   # on the road further down
            s = 1 if x >= road_x(z) else -1
            p["x"] = round(road_x(z) + s * (2.6 + hx), 2)


def road_x(z: float) -> float:
    """Where the road runs (its middle) at depth z: a gentle curve, the same in runtime.js (roadX)."""
    import math
    return round(2.4 * math.sin(z * 0.055), 3)


def _journey_shots(shots: list, j: dict) -> list:
    """From the journey's start, the camera travels with the cast: mostly beside them and ahead of them (their faces),
    now and then behind them looking down the road at where they are going (a third of the road walk was backs of
    heads; 4 December)."""
    out = [dict(s, t1=min(s["t1"], j["t0"])) for s in shots if s["t0"] < j["t0"]]
    kinds, t, k = ["track_side", "track_lead", "track_dest", "track_side", "track_lead"], j["t0"], 0
    while t < j["t1"] - 0.05:
        t1 = min(j["t1"], t + 3.8)
        out.append({"kind": kinds[k % len(kinds)], "t0": round(t, 2), "t1": round(t1, 2)})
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
        if not e.get("asked"):   # a shot the script asked for keeps at least its first 1.6 s: the automatic one gives way
            for s in shots:
                if s.get("asked") and t0 < s["t0"] + 1.6 and t1 > s["t0"]:
                    if t0 < s["t0"]:
                        t1 = min(t1, s["t0"])
                    else:
                        t0 = min(s["t1"], s["t0"] + 1.6)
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
        if clean and (short < 0.3 or (short < 1.5 and s["kind"] not in ("sky", "insert", "bubble", "landmark")
                                      and not s.get("react"))):   # (a listener's reaction is short on purpose)
            clean[-1]["t1"] = s["t1"]
            continue
        clean.append(dict(s))
    for i in range(len(clean) - 1):
        clean[i]["t1"] = clean[i + 1]["t0"]
    if clean:
        clean[0]["t0"], clean[-1]["t1"] = 0.0, round(total, 3)
    return clean
