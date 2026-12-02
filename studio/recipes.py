"""Show Recipes (roadmap Step 5, plan 16): a show described by 6 clear choices.

    Genre    what the stories are       -> story structure, pitch angles, tone, music theme, genre-deep writing rules
    World    where it happens (1 or more; "mixed" travels everywhere)
                                        -> the pool of places (set kits) the ideas, pitches and scripts use
    Flavour  the feeling                -> comedy style and jokes, music, reactions
    Audience who watches                -> words and sentence length, pace, voice speed, character proportions
    Look     the picture finish         -> real film or toon, colour grade, caption style
    Telling  who tells it               -> narrator, dialogue, or both

Language stays its own setting. A series keeps its recipe in `series["recipe"]`; `formats.resolve()` lays it over
the series' format, so everything downstream (storyteller, production, music, captions, voices) follows it.
A series without a recipe gets one worked out from its format (`from_format`), so old series behave as before
until a recipe is saved for them.

Only choices the engine can really make are offered. A few pairs don't fit (a spooky show for toddlers, a noir look
for toddlers); `options()` lists them so the page greys them out, and `clean()` never keeps one.
"""
from __future__ import annotations

import random

# ---------------------------------------------------------------- the places the 3D studio can build (studio/anim3d/sets.py KITS)
KIT_NAMES = {
    "temple": "Temple", "palace": "Palace / fort", "ruins": "Ancient ruins", "ghat": "River ghat", "bazaar": "Bazaar",
    "city_street": "City street", "highway": "Highway dhaba", "station": "Railway station", "school": "Classroom",
    "hospital": "Hospital", "kitchen": "Kitchen", "bedroom": "Bedroom", "mountain": "Mountain", "desert": "Desert",
    "river": "River", "cave": "Cave", "stadium": "Stadium", "room": "Living room", "village": "Village", "farm": "Farm",
    "beach": "Beach", "snow": "Snow land", "space": "Outer space", "forest_green": "Forest",
    "forest_autumn": "Autumn forest", "train_interior": "Inside a train", "office": "Office", "cafe": "Café",
    "library": "Library", "lab": "Lab", "rooftop": "Rooftop", "playground": "Playground", "garden": "Garden",
    "lake": "Lake", "waterfall": "Waterfall", "jungle": "Jungle", "field": "Field", "haveli": "Haveli courtyard",
    "mela": "Mela / fair", "stage": "Stage", "space_station": "Space station", "planet": "Alien planet",
    "underwater": "Under the sea", "castle": "Castle", "haunted_house": "Haunted house", "graveyard": "Graveyard",
    "bus_stop": "Bus stop", "bus_interior": "Inside a bus", "downtown": "Downtown", "future_city": "Future city",
    "sky_world": "Sky world", "airport": "Airport", "ship_deck": "Ship deck", "market": "Market", "mall": "Mall",
    "castle_town": "Castle town", "pirate_cove": "Pirate cove",
}

# ---------------------------------------------------------------- 1. Genre
# id: (label, emoji, structure beats, pitch angles, music theme (studio/soundtrack.py THEMES), tone, deep rules)
GENRES = {
    "adventure": ("Adventure", "🧭", ["Hook", "A goal appears", "Setting out", "Obstacles", "The big moment", "Home, changed"],
                  ["adventure", "journey", "new_character"], "kids",
                  "A clear goal, a journey with obstacles, brave choices.", ""),
    "comedy": ("Comedy", "😂", ["Funny hook", "A silly problem", "A plan that goes wrong", "It gets worse (funnier)", "The unexpected fix", "Last laugh"],
               ["comedy", "misunderstanding", "new_character"], "comedy",
               "Jokes on every page: set-ups and pay-offs, running gags, reactions.", ""),
    "mystery": ("Mystery & Detective", "🕵️", ["A strange event", "The first clue", "Suspects", "A red herring", "The deduction", "The reveal and a new question"],
                ["mystery", "clue_hunt", "new_suspect"], "thriller",
                "Fair-play clues the viewer can follow, suspects, a satisfying reveal.",
                "DETECTIVE WRITING: real clues (a footprint, a time that doesn't match, a torn ticket), alibis that are "
                "checked, a red herring, sharp deductions said out loud; no 'let's look around' filler."),
    "spooky": ("Spooky", "👻", ["Something is off", "The first scare", "Investigating", "The scariest moment", "The truth", "One last chill"],
               ["spooky_mystery", "haunted_place", "creature"], "horror",
               "Suspense, creaks and shadows, a scare that is fun rather than cruel.", ""),
    "horror": ("Horror (grown-ups)", "🩸", ["Cold open", "Unease", "Something is wrong", "Dread builds", "Confrontation", "Final twist"],
               ["haunting", "folk_horror", "survival"], "horror",
               "Slow-burn dread, short sentences, silence before the scare, an unsettling ending.", ""),
    "fantasy": ("Fantasy", "🐉", ["A magical world", "A call to adventure", "Magic and allies", "The dark power", "The final stand", "A new legend"],
                ["quest", "magic_creature", "new_land"], "epic",
                "Magic with rules, wonder, a quest, creatures.", ""),
    "mythology": ("Mythology", "🔱", ["Invocation", "The divine setting", "The challenge", "The test of virtue", "Divine intervention", "The timeless lesson"],
                  ["epic_battle", "divine_lesson", "legend_retold"], "epic",
                  "Grand, reverent, faithful to the legend, a clear moral.", ""),
    "fable": ("Fable", "🦊", ["Meet the animals", "A temptation or problem", "A clever or foolish choice", "The consequence", "The turn", "The moral"],
              ["moral_tale", "clever_trick", "new_character"], "kids",
              "A short animal tale with a clever turn and a clear moral at the end.", ""),
    "scifi": ("Sci-Fi & Future", "🚀", ["Future hook", "Discovery", "Rising stakes", "The twist", "The choice", "Open question"],
              ["future_mystery", "invention", "first_contact"], "scifi",
              "Big ideas, gadgets with rules, the future feels real.",
              "SCI-FI WRITING: the technology has rules and limits that drive the problem; characters solve it with "
              "logic and teamwork; a moral question underneath."),
    "robots": ("Robots & AI", "🤖", ["A robot or AI moment", "A glitch or wish", "Learning", "It goes wrong", "Understanding", "A new friend"],
               ["robot_buddy", "ai_glitch", "invention"], "scifi",
               "Robots and AI helpers, what makes us human, kind lessons about technology.", ""),
    "space": ("Space", "🪐", ["Launch hook", "Into space", "A space problem", "Danger", "Clever rescue", "Back home, looking up"],
              ["space_mission", "alien_friend", "planet_visit"], "scifi",
              "Wonder of space, real facts lightly woven in, missions and rescues.", ""),
    "sports": ("Sports", "🏏", ["The big match ahead", "Practice and rivals", "A setback", "Training montage", "The final over", "Win, lose or learn"],
               ["big_match", "underdog", "rival_team"], "epic",
               "Team spirit, rivals, pressure, last-ball finishes.",
               "SPORTS WRITING: real tactics (field placings, a yorker or googly, passing lanes), the scoreboard "
               "pressure said out loud, dressing-room debates, commentary lines, a rivalry with history."),
    "school": ("School Life", "🏫", ["Morning at school", "A school problem", "Friends and rivals", "Things go wrong", "Working it out", "Lesson learned"],
               ["school_day", "class_project", "new_student"], "kids",
               "Classrooms, friendships, exams and projects, small everyday stakes.", ""),
    "festival": ("Festival", "🪔", ["Festival is coming", "Getting ready", "A problem spoils it", "Everyone helps", "The celebration", "Warm ending"],
                 ["festival_prep", "lost_tradition", "family_gathering"], "kids",
                 "Colour, food, family, traditions explained simply.", ""),
    "travel": ("Travel", "🗺️", ["Where next?", "The journey", "A new place", "A local problem", "Making friends", "On to the next"],
               ["journey", "new_place", "local_friend"], "kids",
               "Every episode somewhere new: sights, food, people, getting there.", ""),
    "bedtime": ("Bedtime", "🌙", ["Gentle opening", "A small wish", "A quiet journey", "A kind discovery", "Coming home", "Goodnight"],
                ["gentle_journey", "friendship", "nature_wonder"], "bedtime",
                "Calm, slow, kind, soothing repeated phrases, ends with sleep.", ""),
    "facts": ("Facts & Explainer", "💡", ["Surprising question", "Simple answer", "How it works", "A cool example", "Myth vs fact", "Recap"],
              ["how_it_works", "myth_buster", "top_facts"], "doc",
              "One clear question answered simply and correctly, with examples.", ""),
    "news": ("Kids News", "📰", ["Today's big story", "What happened", "Why it matters", "A kid's question", "What we can do", "Sign-off"],
             ["this_week", "explained", "kids_ask"], "doc",
             "A real recent event explained simply and calmly for children.", ""),
    "history": ("History", "🏛️", ["A moment in the past", "The people", "The challenge", "The turning point", "What changed", "Why it matters today"],
                ["turning_point", "lost_civilisation", "untold_hero"], "doc",
                "Real history, vivid scenes, dates and facts right.", ""),
    "drama": ("Drama", "🎭", ["Ordinary world", "Inciting incident", "Complications", "Lowest point", "A brave choice", "Heartfelt ending"],
              ["family_conflict", "secret", "second_chance"], "drama",
              "Real feelings, conflict between people, subtext, a change by the end.",
              "DRAMA WRITING: subtext (people don't say exactly what they feel), each character a clear want, "
              "a moral dilemma, sharp distinct voices."),
    "motivation": ("Motivation", "🔥", ["Hard truth hook", "The struggle", "A story", "The lesson", "What to do today", "Final line"],
                   ["discipline", "comeback_story", "life_lesson"], "motivation",
                   "Direct, short powerful sentences, a story and one action to take.", ""),
}

# ---------------------------------------------------------------- 2. World (several allowed)
WORLDS = {
    "village_jungle": ("Village & Jungle", "🌳", ["village", "farm", "jungle", "forest_green", "river", "field", "lake", "waterfall", "mela"]),
    "city": ("Today's City", "🏙️", ["city_street", "downtown", "market", "mall", "cafe", "bus_stop", "station", "rooftop", "hospital", "office", "train_interior", "bus_interior"]),
    "future": ("Futuristic City", "🛸", ["future_city", "lab", "space_station", "airport", "rooftop", "mall"]),
    "space": ("Space", "🪐", ["space", "space_station", "planet"]),
    "sea": ("Sea & Pirates", "🏴‍☠️", ["beach", "ship_deck", "pirate_cove", "underwater", "river"]),
    "sky_fantasy": ("Sky & Fantasy", "☁️", ["sky_world", "castle", "castle_town", "forest_autumn", "cave", "waterfall"]),
    "ancient_india": ("Ancient India", "🛕", ["temple", "palace", "ruins", "ghat", "haveli", "bazaar", "village"]),
    "castle": ("Castle Kingdom", "🏰", ["castle", "castle_town", "forest_green", "cave", "mountain"]),
    "school": ("School", "🏫", ["school", "playground", "library", "lab", "stage"]),
    "home": ("Home & Family", "🏡", ["room", "kitchen", "bedroom", "garden", "haveli"]),
    "spooky": ("Spooky Places", "🏚️", ["haunted_house", "graveyard", "forest_autumn", "cave", "ruins"]),
    "sports": ("Sports Grounds", "🏟️", ["stadium", "playground", "field"]),
    "travel": ("Wild Places", "🏔️", ["mountain", "desert", "snow", "highway", "river", "waterfall", "beach"]),
    "mixed": ("Mixed (travels everywhere)", "🌍", []),   # every kit
}

# ---------------------------------------------------------------- 3. Flavour
FLAVOURS = {
    "funny": ("Funny", "😄", "comedy",
              "FUNNY: banter, misunderstandings, pranks, riddles and physical comedy (slapstick: slips, bumps, chases, "
              "double-takes, the characters can act all of these). Every scene has at least one real laugh; reactions "
              "after jokes."),
    "heartwarming": ("Heartwarming", "💛", "",
                     "HEARTWARMING: kindness, friendship and family; a small emotional moment in every episode."),
    "exciting": ("Exciting", "⚡", "epic",
                 "EXCITING: momentum, chases, countdowns, cliff-hangers between scenes."),
    "spooky": ("Spooky", "🕯️", "horror",
               "SPOOKY: shadows, creaks, whispers and suspense; a scare, then relief."),
    "calm": ("Calm", "🍃", "bedtime",
             "CALM: gentle pace, soft voices, no shouting, quiet wonder."),
    "inspiring": ("Inspiring", "🌟", "epic",
                  "INSPIRING: someone tries, fails, tries again and grows; an uplifting ending."),
}

# ---------------------------------------------------------------- 4. Audience
# id: (label, emoji, audience text, words rule, scene seconds, voice rate)
AUDIENCES = {
    "toddlers": ("Toddlers (2–4)", "🍼", "toddlers 2-4",
                 "WORDS: very short sentences (3-6 words), simple everyday words, repetition, sounds and counting; "
                 "nothing scary; characters are round and cute.", 25, "-8%"),
    "kids": ("Kids (4–8)", "🧒", "kids 4-8",
             "WORDS: short simple sentences, a few new words explained, clear feelings, gentle stakes.", 35, "+0%"),
    "big_kids": ("Big Kids (8–12)", "🎒", "kids 8-12",
                 "WORDS: lively natural dialogue, jokes and wordplay, real stakes and twists.", 40, "+4%"),
    "family": ("Family (all ages)", "👨‍👩‍👧", "families, all ages",
               "WORDS: natural dialogue every age enjoys; humour on two levels.", 45, "+0%"),
    "teens": ("Teens", "🎧", "teens 13-17",
              "WORDS: sharp, quick, natural teen dialogue; real stakes; never childish phrasing.", 45, "+4%"),
    "adults": ("Grown-ups", "🧑", "adults",
               "WORDS: mature, precise dialogue with subtext; never kids-cartoon phrasing.", 45, "+0%"),
}

# ---------------------------------------------------------------- 5. Look
# id: (label, emoji, 3D finish ("real" film or "toon"), colour grade (ffmpeg, studio/formats.py), captions, best with)
LOOKS = {
    "real_film": ("Real Film", "🎬", "real", "eq=contrast=1.08:saturation=0.92,colorbalance=rs=0.03:bs=-0.03:rh=-0.02:bh=0.04,vignette=angle=PI/5",
                  "b-clean", ["adventure", "drama", "fantasy", "sports", "history"]),
    "bright_toon": ("Bright Toon", "🎨", "toon", "eq=saturation=1.18:contrast=1.04", "b-bounce",
                    ["comedy", "fable", "school", "festival", "toddlers", "kids"]),
    "storybook": ("Warm Storybook", "📖", "toon", "eq=saturation=1.05:gamma=1.03,colorbalance=rm=0.05:bm=-0.04", "b-clean",
                  ["fable", "bedtime", "mythology", "festival"]),
    "dreamy": ("Dreamy", "🌙", "real", "eq=saturation=0.95:brightness=0.02:gamma=1.04,gblur=sigma=0.6,vignette=angle=PI/5",
               "b-minimal", ["bedtime", "fantasy"]),
    "spooky_dark": ("Spooky Dark", "🌑", "real", "eq=contrast=1.18:saturation=0.45:brightness=-0.05:gamma=0.92,"
                    "colorbalance=rs=-0.06:gs=-0.02:bs=0.07:rm=-0.04:bm=0.05,vignette=angle=PI/3.6,noise=alls=14:allf=t+u",
                    "b-hormozi", ["spooky", "horror", "mystery"]),
    "noir": ("Noir B&W", "🎩", "real", "hue=s=0,eq=contrast=1.35:brightness=-0.03,vignette=angle=PI/3.5,noise=alls=12:allf=t+u",
             "b-minimal", ["mystery", "horror", "drama"]),
    "vintage": ("Vintage", "📼", "real", "curves=preset=vintage,eq=saturation=0.8,vignette=angle=PI/4,noise=alls=8:allf=t+u",
                "b-clean", ["history", "drama", "mythology"]),
    "scifi_glow": ("Sci-Fi Glow", "💠", "real", "eq=contrast=1.1:saturation=1.1,colorbalance=bs=0.08:rs=-0.03:bh=0.05:rh=0.04",
                   "b-hype", ["scifi", "robots", "space"]),
    "pop": ("Pop", "🍭", "toon", "eq=saturation=1.25:contrast=1.06:gamma=1.02,unsharp=5:5:0.6", "b-hype",
            ["comedy", "sports", "news", "big_kids", "teens"]),
}

# ---------------------------------------------------------------- 6. Telling
TELLINGS = {
    "dialogue": ("Dialogue", "💬", "dialogue"),
    "narrated": ("Narrated", "🎙️", "narrated"),
    "mixed": ("Narrator + Dialogue", "📣", "mixed"),
}

# pairs that don't fit: (field, value) -> [(other field, value), ...]; the page greys these out
NOT_FOR = {
    ("audience", "toddlers"): [("genre", "spooky"), ("genre", "horror"), ("genre", "mystery"), ("genre", "drama"),
                               ("genre", "motivation"), ("genre", "news"), ("flavour", "spooky"), ("look", "noir"),
                               ("look", "spooky_dark"), ("look", "vintage")],
    ("audience", "kids"): [("genre", "horror"), ("genre", "motivation")],
    ("audience", "big_kids"): [("genre", "horror")],
    ("genre", "bedtime"): [("flavour", "spooky"), ("flavour", "exciting"), ("look", "noir"), ("look", "spooky_dark")],
}

DEFAULT = {"genre": "adventure", "worlds": ["mixed"], "flavour": "funny", "audience": "kids", "look": "bright_toon",
           "telling": "mixed"}

# every format as a recipe (the formats become presets: studio/formats.py)
FORMAT_RECIPE = {
    "kids_3d": ("adventure", ["mixed"], "funny", "kids", "bright_toon", "mixed"),
    "pixar_family": ("adventure", ["mixed"], "heartwarming", "family", "real_film", "mixed"),
    "village_heroes": ("adventure", ["village_jungle"], "funny", "kids", "bright_toon", "dialogue"),
    "cartoon_2d": ("comedy", ["mixed"], "funny", "kids", "pop", "dialogue"),
    "bedtime": ("bedtime", ["village_jungle", "home"], "calm", "kids", "storybook", "narrated"),
    "anime": ("fantasy", ["sky_fantasy"], "exciting", "teens", "pop", "dialogue"),
    "pixel": ("adventure", ["mixed"], "funny", "big_kids", "pop", "dialogue"),
    "claymation": ("comedy", ["home", "village_jungle"], "funny", "family", "storybook", "dialogue"),
    "horror": ("horror", ["spooky", "village_jungle"], "spooky", "adults", "spooky_dark", "mixed"),
    "scary_narration": ("horror", ["spooky"], "spooky", "adults", "spooky_dark", "narrated"),
    "thriller": ("mystery", ["city"], "exciting", "adults", "spooky_dark", "mixed"),
    "noir": ("mystery", ["city"], "spooky", "family", "noir", "narrated"),
    "history_doc": ("history", ["ancient_india", "castle"], "inspiring", "family", "vintage", "narrated"),
    "true_crime": ("mystery", ["city"], "spooky", "adults", "noir", "narrated"),
    "explainer": ("facts", ["mixed"], "funny", "big_kids", "bright_toon", "narrated"),
    "mythology": ("mythology", ["ancient_india"], "inspiring", "family", "storybook", "mixed"),
    "scifi": ("scifi", ["future", "space"], "exciting", "teens", "scifi_glow", "mixed"),
    "fantasy": ("fantasy", ["sky_fantasy", "castle"], "exciting", "family", "real_film", "mixed"),
    "sports_drama": ("sports", ["sports", "city"], "inspiring", "family", "real_film", "dialogue"),
    "photoreal_drama": ("drama", ["city", "home"], "heartwarming", "adults", "real_film", "dialogue"),
    "comedy": ("comedy", ["city", "home"], "funny", "family", "pop", "dialogue"),
    "motivational": ("motivation", ["city", "travel"], "inspiring", "adults", "real_film", "narrated"),
    "ai_tech": ("robots", ["future", "city"], "funny", "big_kids", "scifi_glow", "mixed"),
    "kids_news": ("news", ["city", "school"], "heartwarming", "big_kids", "pop", "mixed"),
    "future_city": ("scifi", ["future"], "funny", "kids", "bright_toon", "dialogue"),
}


def _pairs(r: dict):
    yield ("genre", r.get("genre"))
    yield ("flavour", r.get("flavour"))
    yield ("audience", r.get("audience"))
    yield ("look", r.get("look"))
    for w in r.get("worlds") or []:
        yield ("worlds", w)


def clashes(r: dict) -> list[str]:
    """The choices in this recipe that don't fit together, in plain words."""
    have = set(_pairs(r))
    out = []
    for key, bad in NOT_FOR.items():
        if key in have:
            for b in bad:
                if b in have:
                    out.append(f"{label(*b)} is not offered with {label(*key)}")
    return out


def label(field: str, value: str) -> str:
    table = {"genre": GENRES, "worlds": WORLDS, "flavour": FLAVOURS, "audience": AUDIENCES, "look": LOOKS,
             "telling": TELLINGS}.get(field, {})
    v = table.get(value)
    return v[0] if v else str(value)


def clean(r: dict | None, base: dict | None = None) -> dict:
    """A complete, valid recipe: unknown values fall back to `base` (or the default); a choice that clashes with the
    audience is replaced by the base's (or the first that fits)."""
    base = dict(base or DEFAULT)
    r = dict(r or {})
    out = {
        "genre": r.get("genre") if r.get("genre") in GENRES else base["genre"],
        "flavour": r.get("flavour") if r.get("flavour") in FLAVOURS else base["flavour"],
        "audience": r.get("audience") if r.get("audience") in AUDIENCES else base["audience"],
        "look": r.get("look") if r.get("look") in LOOKS else base["look"],
        "telling": r.get("telling") if r.get("telling") in TELLINGS else base["telling"],
    }
    worlds = [w for w in (r.get("worlds") or []) if w in WORLDS][:4] if isinstance(r.get("worlds"), list) else []
    out["worlds"] = worlds or list(base["worlds"])
    if "mixed" in out["worlds"]:
        out["worlds"] = ["mixed"]
    # the audience wins: whatever it can't have is swapped for something that fits
    for key, bad in NOT_FOR.items():
        if key[0] == "audience" and out["audience"] == key[1] or key[0] == "genre" and out["genre"] == key[1]:
            for field, value in bad:
                if field in ("genre", "flavour", "look") and out[field] == value and (field, out[field]) != key:
                    out[field] = _first_fitting(field, out, base)
    return out


def _first_fitting(field: str, r: dict, base: dict) -> str:
    table = {"genre": GENRES, "flavour": FLAVOURS, "look": LOOKS}[field]
    for v in [base.get(field)] + list(table):
        trial = dict(r, **{field: v})
        if v in table and not clashes(trial):
            return v
    return next(iter(table))


def from_format(fmt_or_id) -> dict:
    """The recipe a format stands for (every format is a preset)."""
    fid = fmt_or_id if isinstance(fmt_or_id, str) else (fmt_or_id or {}).get("id", "")
    from studio import formats as _formats
    fid = _formats.OLD_IDS.get(fid, fid)   # (a format's old id: its new one)
    t = FORMAT_RECIPE.get(fid)
    if not t:
        return dict(DEFAULT)
    g, w, f, a, lk, tl = t
    return {"genre": g, "worlds": list(w), "flavour": f, "audience": a, "look": lk, "telling": tl}


def of_series(series: dict | None) -> dict:
    """The series' own recipe, or the one its format stands for."""
    series = series or {}
    base = from_format(series.get("format") or "")
    if isinstance(series.get("recipe"), dict):
        return clean(series["recipe"], base)
    if series.get("look") == "toon" and LOOKS[base["look"]][2] != "toon":
        base["look"] = "bright_toon"
    elif series.get("look") == "real" and LOOKS[base["look"]][2] != "real":
        base["look"] = "real_film"
    return base


def surprise(seed: int | None = None) -> dict:
    """A random recipe that fits together."""
    rnd = random.Random(seed)
    for _ in range(200):
        r = {"genre": rnd.choice(list(GENRES)), "flavour": rnd.choice(list(FLAVOURS)),
             "audience": rnd.choice(list(AUDIENCES)), "telling": rnd.choice(list(TELLINGS)),
             "worlds": rnd.sample([w for w in WORLDS if w != "mixed"], rnd.choice([1, 1, 2]))}
        best = [k for k, v in LOOKS.items() if r["genre"] in v[5] or r["audience"] in v[5]]
        r["look"] = rnd.choice(best or list(LOOKS))
        if not clashes(r):
            return r
    return dict(DEFAULT)


def place_pool(r: dict) -> list[str]:
    """The set kits this recipe's world(s) use; "mixed" is every kit."""
    worlds = r.get("worlds") or ["mixed"]
    if "mixed" in worlds:
        return list(KIT_NAMES)
    out: list[str] = []
    for w in worlds:
        for k in WORLDS.get(w, ("", "", []))[2]:
            if k not in out:
                out.append(k)
    return out or list(KIT_NAMES)


def theme(r: dict) -> str:
    """The music theme (studio/soundtrack.py THEMES): a strong flavour wins over the genre."""
    fl = FLAVOURS[r["flavour"]][2]
    if fl in ("comedy", "horror", "bedtime"):
        return fl
    return GENRES[r["genre"]][4] or fl or "kids"


BASE_MUSIC = {"kids": "playful", "comedy": "quirky", "bedtime": "lullaby", "horror": "horror", "thriller": "tension",
              "noir": "jazz_noir", "epic": "epic", "scifi": "synth", "retro": "chiptune", "doc": "calm",
              "drama": "emotional", "motivation": "emotional"}


def apply(fmt: dict, r: dict) -> dict:
    """Lay a recipe over a resolved format (in place; returned for convenience)."""
    g, fl, au, lk, tl = GENRES[r["genre"]], FLAVOURS[r["flavour"]], AUDIENCES[r["audience"]], LOOKS[r["look"]], TELLINGS[r["telling"]]
    fmt["recipe"] = dict(r)
    st = fmt["story"]
    if FORMAT_RECIPE.get(fmt.get("id", ""), ("",))[0] != r["genre"]:
        # another genre than the format's own: its beats and angles; the format's tone no longer fits (brief() has the rules)
        st["structure"] = list(g[2])
        st["pitch_types"] = list(g[3])
        st["tone"] = ""
    # (the format's own genre: its hand-written tone, beats and angles stay, the recipe's rules are added by brief())
    st["narration"] = tl[2]
    st["scene_sec"] = au[4]
    fmt["audience"] = au[2]
    fmt["render_style"] = "toon" if lk[2] == "toon" else "cinematic"
    fmt["grade"] = lk[3]
    fmt["captions"]["template"] = lk[4]
    th = theme(r)
    fmt["sound"]["theme"] = th
    fmt["sound"]["music"] = BASE_MUSIC.get(th, fmt["sound"].get("music", "calm"))
    fmt["voice"]["rate"] = au[5]
    return fmt


def brief(r: dict) -> str:
    """The recipe as rules for the AI writers (ideas, pitches, scripts, characters, places)."""
    g = GENRES[r["genre"]]
    pool = place_pool(r)
    worlds = ", ".join(label("worlds", w) for w in r.get("worlds") or ["mixed"])
    lines = [f"SHOW RECIPE: {g[1]} {g[0]} · world: {worlds} · {label('flavour', r['flavour'])} · "
             f"for {label('audience', r['audience'])} · {label('look', r['look'])} look · told as "
             f"{label('telling', r['telling'])}.",
             f"GENRE: {g[5]}", FLAVOURS[r["flavour"]][3], AUDIENCES[r["audience"]][3]]
    if g[6]:
        lines.append(g[6])
    if r["genre"] == "news":
        lines.append(CURRENT_AFFAIRS_RULE)
    if "mixed" in (r.get("worlds") or []):
        lines.append("PLACES: the show travels; each episode may visit 3-5 of any places the 3D studio builds.")
    else:
        lines.append("PLACES OF THIS SHOW'S WORLD (pick 3-5 per episode, mostly from these): "
                     + ", ".join(KIT_NAMES[k] for k in pool) + ". Now and then one episode may visit somewhere new.")
    if r["audience"] in ("teens", "adults"):
        lines.append("Write for this audience: sharp, specific dialogue with conflict and subtext; no generic "
                     "\"let's find out!\" filler.")
    return "\n".join(lines)


CURRENT_AFFAIRS_RULE = ("CURRENT AFFAIRS (kid-safe): stories may be inspired by real recent things (AI tools, space "
                        "missions, clean-up drives, big sports events, new inventions, festivals) told simply and "
                        "correctly for children. Never politics, wars, crime, tragedies, disasters with victims, "
                        "religion-sensitive topics, brands, or real politicians and celebrities by name.")


def options() -> dict:
    """Everything the page needs to draw the recipe choices."""
    def rows(table, extra=None):
        return [{"id": k, "label": v[0], "emoji": v[1], **(extra(k, v) if extra else {})} for k, v in table.items()]
    not_for = [{"if": list(k), "not": [list(b) for b in bad]} for k, bad in NOT_FOR.items()]
    return {
        "genre": rows(GENRES, lambda k, v: {"about": v[5]}),
        "worlds": rows(WORLDS, lambda k, v: {"places": [KIT_NAMES[x] for x in v[2]]}),
        "flavour": rows(FLAVOURS),
        "audience": rows(AUDIENCES),
        "look": rows(LOOKS, lambda k, v: {"finish": v[2], "best_with": [label("genre", b) if b in GENRES else
                                                                       label("audience", b) for b in v[5]]}),
        "telling": rows(TELLINGS),
        "not_for": not_for,
        "default": dict(DEFAULT),
        "formats": {k: from_format(k) for k in FORMAT_RECIPE},
        "kits": KIT_NAMES,
    }


def summary(r: dict) -> str:
    """One short line, e.g. "Mystery & Detective · Today's City · Funny · Kids (4–8)"."""
    return " · ".join([label("genre", r["genre"]), ", ".join(label("worlds", w) for w in r["worlds"]),
                       label("flavour", r["flavour"]), label("audience", r["audience"])])
