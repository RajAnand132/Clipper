"""Series ideas for the New Series dialog: titles, a cast and whole blueprints that fit the chosen video format,
market and language.

The AI writes them when one is set up (studio/ai.py). Without it, ideas are put together from the built-in lists
below, still matched to the format, so the dialog always has something sensible to offer.
"""
from __future__ import annotations

import logging
import random
import re

from studio import ai, formats, recipes, usage

log = logging.getLogger("peakcut.concepts")

MARKETS = {
    "IN": "India (Hindi-speaking families; Indian names, villages, cities, festivals, folk tales and mythology)",
    "US": "United States and global English audience (American names and settings)",
    "JP": "Japan (Japanese names and settings, anime-friendly ideas)",
    "GB": "United Kingdom (British names, countryside, towns and storybook settings)",
}

CONCEPT_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "title": {"type": "STRING"},
            "genre": {"type": "STRING"},
            "category": {"type": "STRING"},
            "target_audience": {"type": "STRING"},
            "logline": {"type": "STRING"},
            "hook": {"type": "STRING"},
            "visual_style": {"type": "STRING"},
            "world": {"type": "STRING"},
            "places": {"type": "ARRAY", "items": {"type": "STRING"}},
            "home_places": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
                "name": {"type": "STRING"}, "kind": {"type": "STRING"}, "kit": {"type": "STRING"}}}},
            "recipe": {"type": "OBJECT", "properties": {"genre": {"type": "STRING"}, "flavour": {"type": "STRING"},
                       "audience": {"type": "STRING"}, "look": {"type": "STRING"}, "telling": {"type": "STRING"}}},
            "character_seed": {
                "type": "ARRAY",
                "items": {
                    "type": "OBJECT",
                    "properties": {
                        "name": {"type": "STRING"},
                        "species": {"type": "STRING"},
                        "visual_anchor": {"type": "STRING"},
                        "personality": {"type": "STRING"},
                    },
                    "required": ["name", "species", "visual_anchor", "personality"],
                },
            },
        },
        "required": ["title", "genre", "logline", "hook", "visual_style", "character_seed"],
    },
}

WANTS = {
    "all": "complete series blueprints",
    "title": "NEW series titles for the series the user described (fit their cast and genre; every title must differ "
             "from the title they already have)",
    "cast": "starting casts for the series the user described (keep their title and genre; every cast must differ "
            "from the cast they already have, with new names)",
}


def suggest(format_id: str, market: str = "IN", lang: str = "en", want: str = "all", title: str = "",
            genre: str = "", cast: str = "", count: int = 4, recipe: dict | None = None,
            seen_worlds: list | None = None) -> dict:
    """Returns {"concepts": [...], "source": "ai" | "builtin"}. Every concept has the same fields as a market
    blueprint, so the dialog can apply any of them the same way, plus its "world" and its "places" (set kits).

    Plan 15: a batch of whole-series ideas spreads over different worlds (no two from one world, at most one in a
    jungle or village), "More ideas" (seen_worlds) brings worlds not shown yet, and a Show Recipe (plan 16) keeps
    every idea inside its genre, world, feeling and audience."""
    fmt = formats.get(format_id)
    market = (market or "IN").strip().upper()
    want = want if want in WANTS else "all"
    count = max(1, min(int(count or 4), 6))
    rec = recipes.clean(recipe, recipes.from_format(fmt["id"])) if isinstance(recipe, dict) else None
    seen = [w for w in (seen_worlds or []) if w in recipes.WORLDS]
    if ai.ready():
        got = _from_ai(fmt, market, lang, want, title, genre, cast, count, rec, seen)
        if got:
            return {"concepts": got, "source": "ai"}
    return {"concepts": _builtin(fmt, market, lang, count, rec, seen), "source": "builtin"}


def _worlds_for(rec: dict | None, seen: list) -> list[str]:
    """The worlds a batch may use, the ones not shown yet first."""
    allowed = [w for w in recipes.WORLDS if w != "mixed"]
    if rec and "mixed" not in rec["worlds"]:
        allowed = list(rec["worlds"])
    fresh = [w for w in allowed if w not in seen]
    return fresh + [w for w in allowed if w in seen]


def _other_series() -> list[str]:
    """The owner's other shows ("Title (genre)"), so a new one doesn't repeat them."""
    try:
        from studio import memory
        return [f"{s.get('title', '')} ({s.get('genre', '')})" for s in memory.list_series()][:30]
    except Exception:  # noqa: BLE001
        return []


def _from_ai(fmt, market, lang, want, title, genre, cast, count, rec=None, seen=None, again=False) -> list:
    looks = "; ".join(l["style"] for l in formats.looks_for(fmt))
    seen = seen or []
    worlds = _worlds_for(rec, seen)
    fixed = bool(rec) and "mixed" not in rec["worlds"]
    # how many ideas one world may have: one when the show travels everywhere; with chosen worlds the batch is spread
    # over them (two worlds and four ideas: two each), so the batch is always full
    cap = -(-count // len(rec["worlds"])) if fixed else 1
    world_list = "\n".join(f"  - {w}: {recipes.WORLDS[w][0]} (places: {', '.join(recipes.WORLDS[w][2])})" for w in worlds)
    others = _other_series()
    variety = ""
    if want == "all":
        variety = (f"""
WORLDS (set "world" to one of these ids; its places are what the 3D studio can build there):
{world_list}
VARIETY RULE: {f"spread the ideas over these worlds, at most {cap} in any one world, and make them clearly different kinds of story (different genres, eras or twists)" if fixed else "no two ideas from the same world, and at most one set in a jungle, forest or village"}. Give exactly {count} ideas.
{"Worlds the user has already been shown (prefer others): " + ", ".join(seen) if seen else ""}
Bold combinations are welcome when they fit the audience: time travel (past + future), robots in ancient temples,
a cricket tournament in 2050, a detective in a future city, a festival in space.
"places": 3-5 ids of places the stories move through, from the places listed (any world's places may be mixed in).
"home_places": the 3-5 places this show keeps coming back to, each with "name" (a short proper name in the show's
language, tied to the characters where it fits, e.g. "Meera's House", "Old Banyan Tree", "Sunday Market"), "kind"
(what kind of place, 2-4 plain words in the same language) and "kit" (one of this idea's "places" ids).""") + f"""
- recipe: the show recipe that suits this idea best, one id each (keep the user's recipe unless the idea really needs
  another): genre ({", ".join(recipes.GENRES)}), flavour ({", ".join(recipes.FLAVOURS)}), audience
  ({", ".join(recipes.AUDIENCES)}), look ({", ".join(recipes.LOOKS)}), telling ({", ".join(recipes.TELLINGS)})."""
    prompt = f"""You develop new YouTube video series.

VIDEO FORMAT: {fmt['name']} ({fmt['category']}). {fmt['description']}
Audience: {fmt['audience']}. Tone: {fmt['story']['tone']}
Example topics for this format: {fmt.get('examples') or 'any that fit the format'}
{recipes.brief(rec) if rec else ''}
MARKET: {MARKETS.get(market, market)}
SERIES LANGUAGE: {lang}
What the user already wrote (may be empty; ignore anything that does not fit the format):
- title: {title or '-'}
- genre: {genre or '-'}
- cast: {cast or '-'}
{("The user's other shows (never repeat their idea, world or title): " + "; ".join(others)) if others else ""}

TASK: Suggest {count} {WANTS[want]}. Each one must clearly belong to the {fmt['name']} format{" and the show recipe" if rec else ""} (a horror
format gets horror series, a documentary format gets documentary series, and so on), and the {count} must be clearly
different from each other. Use original ideas, names and characters only: never existing shows, films, brands or
their characters.{variety}
{recipes.CURRENT_AFFAIRS_RULE}

Fields:
- title: catchy and short, in English (names may be in the market's language, written in Latin letters).
- genre: 2-5 words.
- category: a short label for the kind of idea (e.g. "Haunted village", "Space mystery").
- target_audience: who it is for.
- logline: one or two sentences.
- hook: what keeps viewers coming back every episode.
- visual_style: one comma-separated line describing the look, in the spirit of: {looks}
- character_seed: a real ensemble of 4-6 recurring characters, so episodes can have many voices and stories (never
  just two). Mix roles: the lead, a best friend, a family elder or mentor, a funny sidekick or pet, and where it fits
  a rival or troublemaker. Mix ages, sizes and kinds (people and animals, or creatures), and give each a different
  voice in the story (curious, bossy, shy, wise, silly...).
  "species" is what they are in 2-3 plain English words (e.g. "Old Man", "Little Girl", "Brown Bear", "Ghost",
  "Robot", "Village Priest").
  "visual_anchor" is a proper character design in plain English, 15-30 words, because the 3D characters are built
  from these words: body shape and size (tiny, chubby, tall and thin...), age, skin, fur or feather colour, hair or
  ears, each clothing item with its colour, and one signature item (e.g. "chubby little boy, about 7, brown skin,
  messy black hair, yellow kurta, blue shorts, red sneakers, a toy telescope around his neck"). Every character must
  look clearly different from the others: different main colours, sizes and outlines, never two alike.
  "personality" is one short line.
  For a narrated faceless format, the cast can be the narrator plus 2-3 recurring figures.
"""
    out: list = []
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, CONCEPT_SCHEMA, "Studio: series ideas", f"New series · {fmt['name']}",
                                    timeout=45, temperature=0.9)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict):
                res = res.get("concepts") or res.get("items") or [res]
            out = [_clean(c, fmt, lang, rec) for c in (res or []) if isinstance(c, dict) and c.get("title")]
            if out:
                break
        except Exception as e:  # noqa: BLE001
            log.warning("series ideas from %s failed: %s", m, e)
    if want != "all" or not out:
        return out[:count]
    kept = _varied(out, cap)
    if not again and len(kept) < count:   # too few, or repeats dropped: ask once more for the rest
        used = [c["world"] for c in kept]
        more = _from_ai(fmt, market, lang, want, title, genre, cast, count - len(kept), rec, list(seen) + used,
                        again=True)
        kept += [c for c in _varied(kept + more, cap) if c not in kept]
    if not again and len(kept) < count:   # still short: the built-in ideas for this recipe fill the batch
        have = {c["title"].strip().lower() for c in kept}
        extra = _builtin(fmt, market, lang, count + 3, rec, list(seen) + [c["world"] for c in kept])
        kept = _varied(kept + [c for c in extra if c["title"].strip().lower() not in have], cap)   # same world limit
        if len(kept) < count:   # the chosen worlds have too few ideas of their own: any world fills the rest
            have = {c["title"].strip().lower() for c in kept}
            kept += [c for c in extra if c["title"].strip().lower() not in have][:count - len(kept)]
    return kept[:count]


def _varied(ideas: list, cap: int = 1) -> list:
    """The variety rule: at most `cap` ideas from one world (one when the show travels everywhere, so no two from
    one world and at most one in a jungle or village), and never the same title twice."""
    out, per, titles = [], {}, set()
    for c in ideas:
        t = c["title"].strip().lower()
        if t in titles or per.get(c["world"], 0) >= cap:
            continue
        out.append(c)
        per[c["world"]] = per.get(c["world"], 0) + 1
        titles.add(t)
    return out


def _home_places(raw, places: list) -> list[dict]:
    """An idea's named home places (the New Show form's Initial Places box): the AI's, cleaned, each on a set kit the
    studio builds; without them, the idea's own set kits by their plain names."""
    out, seen = [], set()
    for x in raw if isinstance(raw, list) else []:
        if not isinstance(x, dict):
            continue
        name = " ".join(re.sub(r"[(),;\n]+", " ", str(x.get("name") or "")).split())[:60]
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        kit = str(x.get("kit") or "").strip()
        kit = kit if kit in recipes.KIT_NAMES else (places[len(out) % len(places)] if places else "village")
        kind = " ".join(re.sub(r"[(),;\n]+", " ", str(x.get("kind") or "")).split())[:40] or recipes.KIT_NAMES[kit].lower()
        out.append({"name": name, "kind": kind, "kit": kit})
    return out[:5] or [{"name": recipes.KIT_NAMES[k], "kind": recipes.KIT_NAMES[k].lower(), "kit": k} for k in places[:5]]


def _clean(c: dict, fmt: dict, lang: str, rec: dict | None = None) -> dict:
    cast = []
    for ch in (c.get("character_seed") or [])[:6]:
        if not isinstance(ch, dict) or not str(ch.get("name") or "").strip():
            continue
        cast.append({"name": str(ch["name"]).strip()[:40], "species": str(ch.get("species") or "Character").strip()[:40],
                     "visual_anchor": str(ch.get("visual_anchor") or "").strip()[:300],
                     "personality": str(ch.get("personality") or "").strip()[:160]})
    world = str(c.get("world") or "").strip()
    if world not in recipes.WORLDS or world == "mixed":
        world = (rec["worlds"][0] if rec and "mixed" not in rec["worlds"] else "") or _guess_world(c)
    places = [p for p in (c.get("places") or []) if isinstance(p, str) and p in recipes.KIT_NAMES]
    places = list(dict.fromkeys(places))[:5] or recipes.WORLDS[world][2][:4]
    return {
        "title": str(c.get("title") or "").strip()[:90],
        "genre": str(c.get("genre") or fmt["name"]).strip()[:60],
        "category": str(c.get("category") or fmt["name"]).strip()[:40],
        "target_audience": str(c.get("target_audience") or fmt["audience"]).strip()[:60],
        "logline": str(c.get("logline") or "").strip()[:400],
        "hook": str(c.get("hook") or "").strip()[:240],
        "visual_style": str(c.get("visual_style") or fmt["visual"]["style"]).strip()[:300],
        "default_language": lang,
        "format": fmt["id"],
        "character_seed": cast,
        "world": world,
        "places": places,
        "home_places": _home_places(c.get("home_places"), places),
        # the whole recipe this idea stands for (Use This Blueprint sets the recipe rows from it): the AI's choice,
        # else the user's recipe, with the idea's own world, made to fit
        "recipe": recipes.clean({**(c.get("recipe") if isinstance(c.get("recipe"), dict) else {}), "worlds": [world]},
                                rec or recipes.from_format(fmt["id"])),
    }


_WORLD_WORDS = [("space", ("space", "planet", "galaxy", "astronaut", "rocket")), ("future", ("future", "2050", "robot", "ai ", "cyber", "tech")),
                ("sea", ("sea", "ocean", "pirate", "ship", "island", "beach")), ("spooky", ("haunt", "ghost", "graveyard", "spooky")),
                ("ancient_india", ("temple", "palace", "ancient", "myth", "kingdom of", "raja")),
                ("castle", ("castle", "knight", "dragon")), ("sky_fantasy", ("sky", "cloud", "magic", "fairy")),
                ("school", ("school", "class", "exam")), ("sports", ("cricket", "football", "match", "stadium", "team")),
                ("home", ("family", "home", "kitchen", "house")), ("city", ("city", "mall", "market", "metro", "street")),
                ("travel", ("mountain", "desert", "snow", "road trip", "journey"))]


def _guess_world(c: dict) -> str:
    text = f"{c.get('title', '')} {c.get('genre', '')} {c.get('category', '')} {c.get('logline', '')}".lower()
    for w, words in _WORLD_WORDS:
        if any(x in text for x in words):
            return w
    return "village_jungle"


# ---------------------------------------------------------------- without an AI
# About 30 ideas spread over every world, each with its places and a full cast; names come from the market.
# (world, genres it fits, who it is for: "kids" | "all" | "grown", title, genre words, logline, hook, places, cast)

NAMES = {
    "IN": ["Aarav", "Meera", "Kabir", "Anaya", "Raghu", "Tara", "Vikram", "Diya", "Arjun", "Kavya", "Mohan", "Nisha"],
    "US": ["Jake", "Lily", "Marcus", "Emma", "Leo", "Ava", "Noah", "Grace", "Ethan", "Zoe", "Owen", "Maya"],
    "JP": ["Haruto", "Yui", "Ren", "Hina", "Sora", "Aoi", "Kenji", "Mei", "Takumi", "Sakura", "Kaito", "Riku"],
    "GB": ["Oliver", "Isla", "Harry", "Poppy", "Alfie", "Freya", "George", "Ivy", "Archie", "Rosie", "Theo", "Maisie"],
}
# (each list goes boy, girl, boy, girl…: a girl or a woman in a cast gets a girl's name)
_FEMALE = re.compile(r"girl|woman|mother|mom|mum|grandma|granny|grandmother|sister|queen|lady|princess|aunt|daughter|"
                     r"wife", re.I)


def _names_for(cast: list, market: str) -> list[str]:
    """A name for each character of a cast, a girl's name for a girl or woman, none used twice."""
    pool = list(NAMES.get(market, NAMES["US"]))
    boys, girls = pool[0::2], pool[1::2]
    random.shuffle(boys)
    random.shuffle(girls)
    out = []
    for sp, look in cast:
        her = bool(_FEMALE.search(f"{sp} {look.split(',')[0]}"))
        mine, other = (girls, boys) if her else (boys, girls)
        out.append((mine or other).pop(0))
    return out

_KID = "little boy about 7, brown skin, messy black hair, yellow shirt, blue shorts, orange cap, red sneakers"
_GIRL = "little girl about 8, two black ponytails, pink dress, purple sneakers, a small backpack"
_GRANNY = "plump grandma, grey bun, round glasses, green saree, a cloth bag over her shoulder"
_ROBOT = "round blue robot, short metal legs, orange antenna, glowing yellow eyes, a screen on its chest"
_DOG = "small brown puppy, floppy black ears, red collar with a bell, wagging curly tail"

BUILTIN = [
    ("village_jungle", ["adventure", "fable", "comedy"], "kids", "{a} and {b}'s Forest Club", "Animal Friendship Adventures",
     "Two forest friends solve a small problem in every episode with kindness and teamwork.",
     "Each episode ends with a mysterious gift left at their tree house.", ["forest_green", "river", "village", "waterfall"],
     [("Bear Cub", "chubby brown bear cub, round belly, red knitted scarf, green backpack"),
      ("Bunny", "small white bunny, long pink-lined ears, blue bow tie, yellow rain boots"),
      ("Old Owl", "tall grey owl, big round glasses, purple waistcoat, holding a small lantern"),
      ("Squirrel", "tiny orange squirrel, fluffy striped tail, green cap worn backwards, red sneakers")]),
    ("village_jungle", ["comedy", "adventure"], "kids", "Little {a}'s Big Farm", "Farm Comedy",
     "A curious child and a cheeky goat turn ordinary farm chores into big adventures.",
     "The farm's old windmill hides a new surprise every week.", ["farm", "village", "field", "mela"],
     [("Little Boy", _KID), ("Goat", "small white goat, short curved horns, green collar with a brass bell"),
      ("Grandpa", "thin old farmer, white moustache, white kurta, brown waistcoat, red turban, wooden stick"),
      ("Hen", "plump red hen, yellow beak, tiny blue apron, a straw hat")]),
    ("home", ["robots", "comedy"], "kids", "{a} the Robot Helper", "Robot Friendship",
     "A clumsy helper robot learns about feelings from the family that built it.",
     "Each episode it unlocks a new silly gadget.", ["room", "kitchen", "garden", "bedroom"],
     [("Robot", _ROBOT), ("Little Girl", _GIRL),
      ("Mother", "young mother, long braid, green saree, round glasses, holding a tablet"), ("Puppy", _DOG)]),
    ("future", ["scifi", "adventure"], "kids", "Metro City 2050", "Future City Adventures",
     "Two kids and their hover-scooter explore a city of flying cars, robot shops and sky parks.",
     "Every episode one of the city's machines goes delightfully wrong.", ["future_city", "airport", "mall", "lab"],
     [("Little Girl", _GIRL), ("Little Boy", _KID),
      ("Shop Robot", "tall thin silver robot, big round head screen with a smiley face, red bow tie, roller wheels"),
      ("Grandpa", "small old man, white beard, purple jacket, goggles on his forehead, a walking stick that glows")]),
    ("future", ["robots", "comedy", "facts"], "all", "Robo-{a}: The AI Who Wanted to Be Human", "AI & Robots",
     "A brand-new AI helper tries one human thing every episode: laughing, cooking, losing at cricket.",
     "Each try teaches the family something about themselves.", ["future_city", "lab", "room", "playground"],
     [("Robot", _ROBOT), ("Inventor Girl", "girl about 11, short black hair, yellow lab coat, big goggles, a wrench in her pocket"),
      ("Father", "tall father, thin moustache, blue shirt with rolled sleeves, a coffee mug always in hand"),
      ("Drone Pet", "tiny round drone, four green propellers, two big cartoon eyes, beeps like a puppy")]),
    ("space", ["space", "adventure"], "kids", "{a} in Space Camp", "Space Adventure",
     "A small-town kid wins a place at a space camp on the moon and makes friends from every planet.",
     "Every episode a new planet sends a message only {a} can read.", ["space_station", "planet", "space"],
     [("Little Boy", _KID), ("Alien Friend", "small round green alien, three eyes, pink antenna, silver boots"),
      ("Commander", "tall woman, white space suit with an orange stripe, short grey hair, a calm smile"),
      ("Robo-Dog", "small white robot dog, blue light-up ears, a wagging antenna tail")]),
    ("space", ["scifi", "mystery"], "grown", "Station {a}", "Sci-Fi Mystery",
     "The crew of a quiet space station receive signals from a ship that vanished 50 years ago.",
     "Each signal reveals a little more of the missing crew's last day.", ["space_station", "planet", "lab"],
     [("Captain", "woman about 40, white space suit with a red stripe, tight black bun, a scar on her chin"),
      ("Engineer", "broad man, grey overalls, tool belt, bushy red beard, cap worn backwards"),
      ("Robot", "tall silver robot, one blue eye, long thin arms, scratched chest plate"),
      ("Rookie", "young man about 22, blue jumpsuit, messy brown hair, a tablet always in his hand")]),
    ("sea", ["adventure", "comedy"], "kids", "Captain {a} and the Ocean Cleaners", "Sea Adventure",
     "A small ship's crew of kids and animals clean the sea and find a new treasure every episode.",
     "Their map changes when the tide comes in.", ["ship_deck", "beach", "underwater", "pirate_cove"],
     [("Little Girl", _GIRL), ("Turtle", "big green sea turtle, wise eyes, a tiny captain's hat, a barnacle on its shell"),
      ("Parrot", "bright red and blue parrot, yellow beak, an eye patch it wears for fun"),
      ("Old Sailor", "round old sailor, white beard, blue striped shirt, red scarf, wooden leg")]),
    ("sea", ["adventure", "mystery"], "all", "The Pirates of {place} Cove", "Pirate Mystery",
     "Two cousins inherit a leaky pirate ship and a riddle that leads from island to island.",
     "Every island answers one riddle and asks a new one.", ["pirate_cove", "ship_deck", "beach", "cave"],
     [("Older Cousin", "girl about 12, red bandana, white shirt, brown vest, a compass on a string"),
      ("Younger Cousin", "boy about 9, round glasses, oversized pirate hat, striped shorts"),
      ("Monkey", "small brown monkey, gold earring, tiny blue vest, always holding a banana"),
      ("Rival Pirate", "tall thin pirate, curly black moustache, purple coat, a hook made of a spoon")]),
    ("sky_fantasy", ["fantasy", "adventure"], "all", "{a} of the Sky Islands", "Fantasy Adventure",
     "A young pilot races between floating islands to find their missing mentor.",
     "Every island holds one piece of a broken map.", ["sky_world", "castle_town", "waterfall", "cave"],
     [("Young Pilot", "teenage boy, orange flight jacket, brass goggles, brown boots, a scarf that flies behind him"),
      ("Fox Spirit", "small white fox spirit, blue flame tail, golden eyes, floats a little above the ground"),
      ("Cloud Queen", "tall woman, flowing white and silver gown, crown of clouds, calm voice"),
      ("Mechanic", "short stocky girl, green overalls, grease on her nose, a giant wrench")]),
    ("ancient_india", ["mythology", "history"], "all", "Secrets of {place}", "Ancient India Adventure",
     "Each episode uncovers one forgotten story from an ancient temple, fort or ghat.",
     "Every episode ends on an unanswered question for the next.", ["temple", "palace", "ghat", "ruins"],
     [("Narrator", "middle-aged man, brown jacket, round glasses, a leather satchel full of maps"),
      ("Historian", "woman about 35, green saree, notebook and pencil, short curly hair"),
      ("Little Boy", _KID), ("Temple Elephant", "gentle grey elephant, painted forehead, golden bells on its anklets")]),
    ("ancient_india", ["adventure", "fable"], "kids", "{a} and the Talking Statue", "Time-Travel Comedy",
     "A school trip to an old fort wakes a stone statue who wants to see the modern world.",
     "Every episode the statue learns one modern thing and teaches one old one.", ["palace", "bazaar", "haveli", "city_street"],
     [("Little Girl", _GIRL), ("Statue", "tall grey stone guard statue, curled moustache, stone turban, a spear"),
      ("Teacher", "thin teacher, white kurta, spectacles on a chain, a whistle around his neck"), ("Puppy", _DOG)]),
    ("castle", ["fantasy", "comedy"], "kids", "The Littlest Knight", "Castle Comedy",
     "The smallest knight in the kingdom solves big problems with brains instead of a sword.",
     "A friendly dragon keeps leaving clues on the castle walls.", ["castle", "castle_town", "forest_green", "cave"],
     [("Little Knight", "small girl about 8, shiny silver armour too big for her, red plume, wooden sword"),
      ("Dragon", "chubby green dragon, tiny wings, orange belly, sneezes sparkles"),
      ("King", "round jolly king, curly white beard, red robe with fur trim, crown always crooked"),
      ("Wizard", "tall thin wizard, blue starry robe, long grey beard, glasses on the tip of his nose")]),
    ("school", ["school", "comedy"], "kids", "Class 4B", "School Comedy",
     "One classroom, five best friends and a new problem every school day.",
     "The class pet hamster seems to know every secret.", ["school", "playground", "library", "stage"],
     [("Class Monitor", "girl about 9, neat two braids, blue school uniform, a badge, a clipboard"),
      ("Joker", "boy about 9, untidy hair, uniform shirt untucked, one sock up one down"),
      ("Teacher", "young teacher, yellow saree, big round earrings, chalk on her fingers"),
      ("Hamster", "tiny golden hamster, chubby cheeks, a tiny red bow")]),
    ("school", ["mystery", "school"], "kids", "Mystery at {place} School", "School Detective",
     "Two young detectives crack small mysteries at school: the missing trophy, the midnight bell.",
     "Each solved case leaves a note signed by 'The Owl'.", ["school", "library", "lab", "playground"],
     [("Detective Girl", "girl about 10, short hair, round glasses, brown detective cap, a magnifying glass"),
      ("Detective Boy", "tall boy about 10, green hoodie, notebook in his pocket, braces on his teeth"),
      ("Watchman", "old watchman, grey moustache, khaki uniform, a big bunch of keys"),
      ("Principal", "tall principal, grey suit, thick eyebrows, a very loud whistle")]),
    ("city", ["mystery", "comedy"], "kids", "Mystery at the Mall", "City Mystery",
     "Every weekend at the big mall, the kids find a new little mystery between the shops.",
     "The mall's lost-and-found box always holds the next clue.", ["mall", "market", "cafe", "city_street"],
     [("Little Girl", _GIRL), ("Little Boy", _KID),
      ("Security Guard", "big friendly guard, blue uniform, walkie-talkie, a moustache like a broom"),
      ("Shopkeeper", "small old lady, pink cardigan, cat-eye glasses, sells toys and secrets")]),
    ("city", ["drama", "comedy"], "grown", "The {place} Diaries", "Family Drama",
     "Three siblings return to their grandmother's city flat and find letters she never sent.",
     "Every episode opens one new letter.", ["room", "city_street", "rooftop", "cafe"],
     [("Older Sister", "young woman about 30, yellow kurta, short hair, a camera around her neck"),
      ("Brother", "young man about 27, blue shirt, beard, always on his phone"),
      ("Grandma", _GRANNY), ("Neighbour", "old man, white vest, towel on his shoulder, a radio always playing")]),
    ("city", ["news", "facts"], "kids", "Chhotu News", "Kids News",
     "A kid reporter and a robot camera explain one real event a week in simple words.",
     "Viewers' questions decide the next story.", ["city_street", "school", "stadium", "lab"],
     [("Kid Reporter", "girl about 11, red jacket, microphone, a press card on a blue string"),
      ("Robot Camera", "small floating robot with a big camera lens for a face, blinking red light"),
      ("Expert Uncle", "kind uncle, grey sweater vest, glasses, explains things with his hands"),
      ("Little Brother", "boy about 6, superhero cape, always asks 'but why?'")]),
    ("home", ["comedy", "festival"], "all", "The {a} Family Festival", "Festival Comedy",
     "Every festival the big joint family plans the perfect celebration, and every time something goes funny.",
     "Grandma's secret recipe is never quite revealed.", ["haveli", "kitchen", "mela", "bazaar"],
     [("Grandma", _GRANNY), ("Father", "round father, white kurta, big moustache, laughs loudly"),
      ("Little Girl", _GIRL), ("Cat", "fat orange cat, white paws, always sleeping on the best cushion")]),
    ("home", ["bedtime", "fable"], "kids", "Goodnight, {a}", "Bedtime Stories",
     "Every night a child and a sleepy moon tell a gentle story about something seen that day.",
     "The moon always keeps one small secret until tomorrow.", ["bedroom", "garden", "lake"],
     [("Little Girl", _GIRL), ("Moon", "round smiling moon, soft yellow glow, sleepy half-closed eyes, a nightcap"),
      ("Teddy", "small brown teddy bear, one button eye, blue patch on its knee"),
      ("Owl", "tiny grey owl, big golden eyes, a striped scarf")]),
    ("sports", ["sports", "comedy"], "all", "Gully Cricket Stars", "Sports Comedy",
     "A street cricket team of misfits dreams of the big city tournament.",
     "Every match they win, their rival team gets a new trick.", ["stadium", "playground", "city_street", "field"],
     [("Captain", "boy about 11, white cricket shirt, number 7, red sweatband, a taped-up bat"),
      ("Spinner", "small girl about 10, pigtails, oversized cap, spins the ball like magic"),
      ("Coach", "old retired cricketer, white beard, blazer, a stopwatch and a strict whistle"),
      ("Dog", "scruffy white dog, black patch over one eye, fields better than anyone")]),
    ("sports", ["sports", "drama"], "grown", "The Final Over", "Sports Drama",
     "A small-town team fights its way through a national tournament, one match per episode.",
     "Every match costs them something: a player, a secret, a friendship.", ["stadium", "field", "room", "bus_interior"],
     [("Captain", "young man about 24, team jersey number 10, sharp jaw, a knee brace"),
      ("Fast Bowler", "tall young woman, braid, team cap, intense eyes"),
      ("Coach", "grey-haired coach, tracksuit, clipboard, a scar on his forearm"),
      ("Rival", "smug young man, gold chain, rival team's black jersey")]),
    ("spooky", ["spooky", "mystery"], "kids", "The Friendly Ghosts of {place}", "Spooky Comedy",
     "A brave kid moves into an old house and finds three ghosts who are more scared than scary.",
     "Every episode one ghost remembers something about the house's lost treasure.", ["haunted_house", "graveyard", "garden", "room"],
     [("Little Boy", _KID), ("Ghost Lady", "tall see-through ghost lady, old-fashioned blue dress, a pearl necklace"),
      ("Ghost Cat", "small see-through grey cat, glowing green eyes"),
      ("Neighbour Girl", "girl about 9, black hoodie, torch in hand, not scared of anything")]),
    ("spooky", ["horror"], "grown", "The Last House in {place}", "Haunted Village Horror",
     "A family moves into an empty house at the edge of a village that nobody will talk about.",
     "Every night the clock stops at 3:13 and something new is out of place.", ["haunted_house", "village", "graveyard", "forest_autumn"],
     [("Young Woman", "young woman about 28, grey sweater, dark hair in a loose bun, tired eyes"),
      ("Old Man", "thin old man, white beard, brown shawl, round glasses, a lantern"),
      ("Child", "girl about 7, white frock, holds an old doll"),
      ("Ghost", "pale see-through figure, long white cloth, face never quite seen")]),
    ("spooky", ["horror", "mystery"], "grown", "Night Shift at {place} Station", "Supernatural Mystery",
     "A night guard at a lonely railway station keeps meeting passengers who don't exist.",
     "The logbook writes one new line by itself every episode.", ["station", "train_interior", "graveyard", "village"],
     [("Night Guard", "middle-aged man, dark blue uniform, cap, a torch and a thermos"),
      ("Ghost Child", "pale ghost child, white dress, wet hair"),
      ("Tea Seller", "old tea seller, brown sweater, a kettle that is always hot"),
      ("Station Master", "stiff man, black coat, pocket watch, never smiles")]),
    ("travel", ["travel", "adventure"], "all", "Road Trip with {a}", "Travel Adventure",
     "A family and their old van travel to a new place every episode: mountains, deserts, snow.",
     "Grandpa's old diary says where to go next.", ["highway", "mountain", "desert", "snow"],
     [("Little Girl", _GIRL), ("Father", "tall father, round glasses, checked shirt, a map that never folds right"),
      ("Grandpa", "small old man, white beard, woollen cap, the diary in his pocket"), ("Puppy", _DOG)]),
    ("travel", ["facts", "travel"], "kids", "How Things Work with {a}", "Science Explainer",
     "A curious host and a robot sidekick explain one everyday thing per episode, on location.",
     "Viewers' questions decide the next episode.", ["lab", "station", "airport", "farm"],
     [("Host", "young woman, blue shirt, sneakers, a pencil behind her ear"), ("Robot", _ROBOT),
      ("Little Boy", _KID), ("Professor", "old professor, wild white hair, white coat, many pens in his pocket")]),
    ("village_jungle", ["fable"], "kids", "Panchatantra Pals", "Animal Fables",
     "Clever animals of the jungle teach one short moral each episode.",
     "The wise old tortoise always knows the ending before it happens.", ["jungle", "river", "forest_green", "lake"],
     [("Monkey", "cheeky brown monkey, long tail, red cap, always holding a fruit"),
      ("Crocodile", "big green crocodile, toothy grin, tiny blue necktie"),
      ("Tortoise", "old wise tortoise, wrinkled face, round spectacles, a walking stick"),
      ("Rabbit", "small white rabbit, big feet, very fast, an orange scarf")]),
    ("future", ["sports", "scifi"], "all", "Cricket League 2050", "Future Sports",
     "Human and robot players share one team in the first mixed cricket league of the future.",
     "Every match a new robot rule changes the game.", ["stadium", "future_city", "lab"],
     [("Captain", "girl about 14, silver team jersey, holographic armband, determined eyes"),
      ("Robot Batter", "tall blue robot, cricket helmet, arms that click into a bat"),
      ("Coach", "old coach, white beard, old-style blazer, refuses to trust robots"),
      ("Rival", "smug boy about 14, red jersey, gold shoes")]),
    ("ancient_india", ["scifi", "adventure"], "all", "The Time-Travel Tiffin Box", "Time Travel Comedy",
     "A lunch box that sends whoever opens it to a different century, right at lunchtime.",
     "They must always get back before the bell rings.", ["palace", "temple", "future_city", "school"],
     [("Little Boy", _KID), ("Little Girl", _GIRL),
      ("Emperor", "round jolly emperor, pearl necklace, orange turban, loves school lunch"),
      ("Robot From 3000", "small gold robot, big head, short legs, speaks in old-fashioned words")]),
]
# (keep the old name for anything that still reads it)
IDEAS = {"Kids & Family": BUILTIN}
PLACES = {"IN": ["Rampur", "Shivgarh", "Neelpur", "Chandanvan"], "US": ["Maple Hollow", "Cedar Falls", "Ridgewood"],
          "JP": ["Kirigaoka", "Hoshimura", "Aonuma"], "GB": ["Ashbury", "Mistle Down", "Wrenford"]}
_GROWN = {"adults", "teens"}


def _builtin(fmt: dict, market: str, lang: str, count: int, rec: dict | None = None, seen: list | None = None) -> list:
    """Built-in ideas for the recipe (or the format's own recipe): the best fits first, each from a different world,
    worlds not shown yet first, a random pick among equals."""
    r = rec or recipes.from_format(fmt["id"])
    grown = r["audience"] in _GROWN
    worlds_ok = None if "mixed" in r["worlds"] else set(r["worlds"])
    seen = set(seen or [])

    def score(idea):
        world, genres, who = idea[0], idea[1], idea[2]
        if (who == "grown" and r["audience"] in ("toddlers", "kids")) or (who == "kids" and grown):
            return -1
        return (3 if r["genre"] in genres else 0) + (4 if worlds_ok and world in worlds_ok else 0) \
            + (3.5 if world not in seen else 0) + random.random()   # More ideas: new worlds first

    ranked = sorted((i for i in BUILTIN if score(i) >= 0), key=score, reverse=True)
    names = list(NAMES.get(market, NAMES["US"]))
    one_world = bool(worlds_ok) and len(worlds_ok) == 1
    out, used = [], set()
    for idea in ranked + [i for i in BUILTIN if i not in ranked]:
        world, _g, _w, title, genre, logline, hook, places, cast = idea
        if not one_world and world in used and len(used) < len(recipes.WORLDS) - 1:
            continue
        named = _names_for(cast, market)
        a, b = named[0], named[1]
        place = random.choice(PLACES.get(market, PLACES["US"]))
        seed = [{"name": named[j], "species": sp, "visual_anchor": look, "personality": ""}
                for j, (sp, look) in enumerate(cast)]
        out.append({
            "title": title.format(a=a, b=b, place=place), "genre": genre, "category": recipes.label("worlds", world),
            "target_audience": recipes.AUDIENCES[r["audience"]][2], "logline": logline.format(a=a, b=b, place=place),
            "hook": hook.format(a=a, b=b, place=place),
            "visual_style": fmt["visual"]["style"], "default_language": lang, "format": fmt["id"],
            "character_seed": seed, "world": world, "places": list(places), "home_places": _home_places(None, list(places)),
            # its recipe: the user's, with the idea's world and (when the user's genre is not one it fits) its genre
            "recipe": recipes.clean({**r, "worlds": [world],
                                     "genre": r["genre"] if r["genre"] in _g else next((g for g in _g if g in recipes.GENRES), r["genre"])}, r),
        })
        used.add(world)
        if len(out) >= count:
            break
    return out


# ---------------------------------------------------------------- a new character for an existing series
CHARACTER_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "name": {"type": "STRING"},
            "species": {"type": "STRING"},
            "gender": {"type": "STRING"},
            "age": {"type": "STRING"},
            "visual_anchor": {"type": "STRING"},
            "personality": {"type": "STRING"},
            "role": {"type": "STRING"},
        },
        "required": ["name", "species", "visual_anchor", "personality"],
    },
}


def suggest_characters(series: dict, hint: str = "", episode: str = "", count: int = 3) -> dict:
    """New characters that fit this series: its format, its cast (no look-alikes, no repeated names), the story so
    far and the episode being written. Each comes with a real voice for its age, size and gender.
    Returns {"characters": [...], "source": "ai" | "builtin"}."""
    from studio import tts
    fmt = formats.resolve(series)
    lang = (series.get("default_language") or "en").lower()
    cast = series.get("characters", []) or []
    count = max(1, min(int(count or 3), 5))
    out, source = [], "builtin"
    if ai.ready():
        out = _characters_from_ai(series, fmt, lang, cast, hint, episode, count)
        source = "ai" if out else source
    if not out:
        out = _builtin_characters(fmt, series, cast, count)
    # a voice in the series' language that suits each one and differs from the voices already taken
    used = [{"voice_id": c.get("voice_id"), "voice_rate": c.get("voice_rate", "+0%"),
             "voice_pitch": c.get("voice_pitch", "+0Hz")} for c in cast]
    used.append({"voice_id": formats.narrator_voice(fmt, lang), "voice_rate": "+0%", "voice_pitch": "+0Hz"})
    attach_designs(out, fmt)   # each idea comes with its 3D design (the AI designer), shown when it is saved
    for c in out:
        who = " ".join(str(c.get(k, "")) for k in ("name", "species", "gender", "age", "visual_anchor"))
        if str(c.get("gender", "")).lower().startswith("f"):
            who += " woman female"
        v = tts.cast_voice(lang, who, used)
        c.update(v)
        used.append(v)
    return {"characters": out, "source": source}


def _characters_from_ai(series, fmt, lang, cast, hint, episode, count) -> list:
    eps = series.get("episodes", []) or []
    story = "\n".join(f"- Episode {e.get('episode_num')}: {e.get('title', '')}: {str(e.get('summary', ''))[:200]}"
                      for e in eps[-3:]) or "- No episodes yet."
    hook = eps[-1].get("unresolved_hook", "") if eps else ""
    have = "\n".join(f"- {c.get('name')} ({c.get('species', '')}): {str(c.get('personality', ''))[:100]}"
                     for c in cast) or "- Nobody yet."
    prompt = f"""You create characters for an ongoing animated YouTube series.

SERIES: {series.get('title', '')}. Genre: {series.get('genre', '')}.
FORMAT: {fmt['name']} ({fmt['category']}): {fmt['description']} Audience: {fmt['audience']}. Tone: {fmt['story']['tone']}
{recipes.brief(recipes.of_series(series))}
(Design characters for this audience: rounder, cuter and bigger-eyed for toddlers and young kids; taller and more
grown-up for teens and grown-ups.)
LANGUAGE OF THE SHOW: {lang}
CHARACTERS ALREADY IN THE SHOW (do not repeat their names, species or looks):
{have}
STORY SO FAR:
{story}
{f"OPEN CLIFFHANGER: {hook}" if hook else ""}
{f"THE EPISODE BEING WRITTEN NOW: {episode[:600]}" if episode else ""}
WHAT THE USER WANTS (may be empty): {hint[:800] or '-'}

TASK: Suggest {count} different new characters who would make the next episodes better: each brings something the
cast lacks (a rival, a mentor, a funny sidekick, a mystery, a villain for a scary format...). Original names and
characters only, never from existing shows or films. Names fit the show's language and market.

Fields:
- name: short and memorable.
- species: what they are, 1-3 plain English words ("Old Man", "Little Girl", "Parrot", "Robot", "Ghost").
- gender: male or female. age: child, teen, adult or old.
- visual_anchor: a proper character design in plain English, 15-30 words: body shape and size, age, skin, fur or
  feather colour, hair or ears, each clothing item with its colour, and one signature item ("small round green
  parrot, bright red beak, yellow knitted scarf, tiny round glasses, a pencil tucked behind one wing"). The 3D
  character is built from these words, so it must look clearly different from the characters already in the show.
- personality: one short line. role: one line on how they fit the story now.
"""
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, CHARACTER_SCHEMA, "Studio: character ideas", series.get("title", ""),
                                    timeout=45, temperature=0.9)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict):
                res = res.get("characters") or [res]
            names = {str(c.get("name", "")).strip().lower() for c in cast}
            out = []
            for c in res or []:
                if not isinstance(c, dict) or not str(c.get("name", "")).strip():
                    continue
                if str(c["name"]).strip().lower() in names:
                    continue
                role = str(c.get("role") or "").strip()
                pers = str(c.get("personality") or "").strip()
                out.append({"name": str(c["name"]).strip()[:40], "species": str(c.get("species") or "Character").strip()[:40],
                            "gender": str(c.get("gender") or "").strip().lower()[:10],
                            "age": str(c.get("age") or "").strip().lower()[:10],
                            "visual_anchor": str(c.get("visual_anchor") or "").strip()[:300],
                            "personality": (pers + (f" Role: {role}" if role else ""))[:240]})
            if out:
                return out[:count]
        except Exception as e:  # noqa: BLE001
            log.warning("character ideas from %s failed: %s", m, e)
    return []


def _builtin_characters(fmt: dict, series: dict, cast: list, count: int) -> list:
    market = "IN" if (series.get("default_language") or "").lower() == "hi" else "US"
    taken = {str(c.get("name", "")).lower() for c in cast}
    pool = [n for n in NAMES.get(market, NAMES["US"]) if n.lower() not in taken]
    random.shuffle(pool)
    kinds = [x for idea in IDEAS.get(fmt["category"], IDEAS["Kids & Family"]) for x in idea[4]]
    random.shuffle(kinds)
    out = []
    for i, (species, look) in enumerate(kinds[:count]):
        out.append({"name": pool[i % len(pool)] if pool else f"Friend {i + 1}", "species": species, "gender": "",
                    "age": "", "visual_anchor": look, "personality": "New to the story"})
    return out


# ---------------------------------------------------------------- the AI character designer (any kind of character)
DESIGN_PROPS = {
    "body": {"type": "STRING"}, "gender": {"type": "STRING"}, "age": {"type": "STRING"}, "height": {"type": "NUMBER"},
    "skin": {"type": "STRING"}, "hair": {"type": "STRING"}, "hairStyle": {"type": "STRING"}, "top": {"type": "STRING"},
    "bottom": {"type": "STRING"}, "shoes": {"type": "STRING"}, "dress": {"type": "BOOLEAN"}, "hat": {"type": "STRING"},
    "glasses": {"type": "BOOLEAN"}, "fur": {"type": "STRING"}, "belly": {"type": "STRING"}, "ears": {"type": "STRING"},
    "snout": {"type": "STRING"}, "tail": {"type": "STRING"}, "pattern": {"type": "STRING"}, "patternColor": {"type": "STRING"},
    "mane": {"type": "STRING"}, "arms": {"type": "BOOLEAN"}, "legs": {"type": "BOOLEAN"}, "eyes": {"type": "STRING"},
    "eyeColor": {"type": "STRING"}, "pose": {"type": "STRING"}, "effect": {"type": "STRING"}, "glowColor": {"type": "STRING"},
    "hold": {"type": "STRING"},
    "parts": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "part": {"type": "STRING"}, "color": {"type": "STRING"}, "color2": {"type": "STRING"}}}},
}
DESIGN_ITEM = {"type": "OBJECT", "properties": {"name": {"type": "STRING"}, **DESIGN_PROPS},
               "required": ["name", "body", "parts", "hold", "pose", "effect", "eyes"]}


def design_rules() -> str:
    """How to write a design, for any prompt that asks the AI for one."""
    from studio.anim3d import characters as ch
    cat = ch.catalog()
    e = ch.ENUMS
    return f"""3D DESIGN RULES (the 3D character is built only from these; anything can be made by combining them):
- body: human | animal | robot | blob. Animals stand on two legs like cartoon animals. A creature with no legs
  (snake, fish) sets legs=false; with no arms, arms=false. A ghost or a slime is a blob.
- human: gender m|f, age child|adult|old, height 0.6-1.3, skin, hair (colours), hairStyle {'|'.join(e['hairStyle'])},
  top, bottom, shoes (colours), dress true for a skirt or frock, hat {'|'.join(x for x in e['hat'] if x)}, glasses.
- animal: fur, belly (colours), ears {'|'.join(e['ears'])}, snout {'|'.join(e['snout'])},
  tail {'|'.join(e['tail'])}, pattern {'|'.join(e['pattern'])} with patternColor, mane (a colour, for a lion or horse).
- robot: top = body colour, bottom = light colour. blob: top = body colour.
- eyes normal|big|glowing (+ eyeColor). pose: normal|zombie|hunched|proud|float|hands_on_hips.
  effect: none|ghostly|glowing|shadowy (+ glowColor).
- parts (up to 8 worn pieces or features, each with optional color/color2): {', '.join(cat['parts'])}.
- hold (one thing in the hand, or empty): {', '.join(cat['hold'])}.
- Fill EVERY field that applies to the body you chose (a human: gender, age, height, skin, hair, hairStyle, top,
  bottom, shoes; an animal: fur, belly, ears, snout, tail, pattern; a blob: top), list 2-6 parts, and set hold, pose
  and effect (use "" or none when nothing fits). Think about what makes this character recognisable at a glance.
- A thing that comes alive (a ball, a mango, a cloud, a teapot) is a blob in its colours, with parts for details.
- Keep EXACTLY every colour and item the description names ("orange cap, blue shirt" stays an orange cap and a blue
  shirt); vary only what it does not say.
- Colours as #rrggbb. Make every character easy to tell apart and true to the description (a cricketer gets
  cricket_helmet, leg_pads, gloves and hold=bat; a zombie gets green skin, rags, pose zombie; a king gets a crown
  hat, cape and necklace; a mermaid gets fish_tail).
"""


def design_toons(chars: list[dict], fmt: dict | None = None, avoid: list | None = None) -> list[dict]:
    """The AI designer: a 3D design for each character from its name, species and look. [] when no AI answers;
    the word rules in studio/anim3d/characters.py then design them."""
    if not chars or not ai.ready():
        return []
    from studio.anim3d import characters as ch
    import json as _json
    who = "\n".join(f"- {c.get('name', '')}: {c.get('species', '')}. Look: {c.get('visual_anchor', '')}"
                    + (f"\n  Their previous design was {_json.dumps(avoid[i])[:600]}: make a clearly DIFFERENT take "
                       f"(other colours, hair, pieces or held item) that still fits the look above."
                       if avoid and i < len(avoid) and avoid[i] else "")
                    for i, c in enumerate(chars))
    style = f"Format: {fmt['name']} ({fmt['category']}), audience {fmt['audience']}." if fmt else ""
    prompt = f"""You design cartoon 3D characters for an animated show. {style}
Design each of these characters (keep the order and the names):
{who}

{design_rules()}"""
    schema = {"type": "ARRAY", "items": DESIGN_ITEM}
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, schema, "Studio: character design",
                                    ", ".join(str(c.get("name", "")) for c in chars)[:120],
                                    timeout=60, temperature=0.9 if avoid else 0.4)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict):
                res = res.get("characters") or res.get("designs") or [res]
            if isinstance(res, list) and res:
                by_name = {str(x.get("name", "")).strip().lower(): x for x in res if isinstance(x, dict)}
                out = []
                for i, c in enumerate(chars):
                    d = by_name.get(str(c.get("name", "")).strip().lower()) or (res[i] if i < len(res) and isinstance(res[i], dict) else {})
                    out.append(ch.clean_toon(d))
                return out
        except Exception as e:  # noqa: BLE001
            log.warning("character design from %s failed: %s", m, e)
    return []


def attach_designs(chars: list[dict], fmt: dict | None = None, avoid: list | None = None) -> None:
    """Give every character without a design one from the AI designer (in one call). Leaves them as they are when
    no AI answers. avoid: their previous designs, for a different take."""
    todo = [c for c in chars if isinstance(c, dict) and not c.get("toon") and c.get("name")]
    if not todo:
        return
    for c, d in zip(todo, design_toons(todo, fmt, avoid)):
        if d:
            c["toon"] = d


# ---------------------------------------------------------------- titles for a made episode
def suggest_episode_titles(series: dict, ep: dict, summary: str = "", current: str = "", count: int = 5) -> dict:
    """Titles for an episode from what actually happens in it (its synopsis and lines), in the show's language.
    Returns {"titles": [...], "source": "ai" | "builtin"}."""
    fmt = formats.resolve(series)
    lang = (series.get("default_language") or "en").lower()
    summary = (summary or ep.get("summary") or "").strip()
    lines = []
    for sc in (ep.get("script") or [])[:8]:
        for ln in (sc.get("lines") or [])[:2]:
            if ln.get("text"):
                lines.append(f"{ln.get('speaker', '')}: {ln['text']}")
    who = ", ".join(ep.get("featured_characters") or [c.get("name", "") for c in series.get("characters", [])[:3]])
    current = (current or ep.get("title") or "").strip()
    if ai.ready():
        script_note = " (Devanagari)" if lang == "hi" else ""
        prompt = f"""Suggest {count} titles for one episode of the YouTube series "{series.get('title', '')}".
Format: {fmt['name']} ({fmt['category']}), audience {fmt['audience']}. Tone: {fmt['story']['tone']}
Language of the show: {lang} (write the titles in this language and its usual script{script_note}).
Characters: {who or '-'}
What happens in the episode: {summary[:900] or '-'}
Some lines: {' | '.join(lines)[:900] or '-'}
Current title (every suggestion must be different from it): {current or '-'}

Titles: short (2-7 words), catchy, true to this episode's story and the format's mood, each in a different style
(a question, a name + the event, a mystery, a promise of what happens...). No episode numbers, no quotes, no emojis.
"""
        schema = {"type": "OBJECT", "properties": {"titles": {"type": "ARRAY", "items": {"type": "STRING"}}},
                  "required": ["titles"]}
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, schema, "Studio: episode titles", series.get("title", ""),
                                        timeout=30, temperature=0.9)
                res = raw[0] if isinstance(raw, tuple) else raw
                titles = res.get("titles") if isinstance(res, dict) else res
                out = []
                for t in titles or []:
                    t = str(t).strip().strip('"\u201c\u201d\'').strip()[:100]
                    if t and t.lower() != current.lower() and t not in out:
                        out.append(t)
                if out:
                    return {"titles": out[:count], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("episode titles from %s failed: %s", m, e)
    # without an AI: titles built from this episode's own characters and places
    lead = (ep.get("featured_characters") or [c.get("name") for c in series.get("characters", [])] or ["Our Friends"])[0]
    place = next((str(sc.get("setting") or "").split(",")[0].strip() for sc in ep.get("script") or [] if sc.get("setting")), "")
    ideas = [f"{lead} and the {place.title()} Secret" if place else f"{lead}'s Secret",
             f"A Day in {place.title()}" if place else f"{lead}'s Big Day",
             f"What {lead} Found", f"{lead} to the Rescue", f"The {place.title()} Mystery" if place else f"{lead}'s Surprise"]
    return {"titles": [t for t in ideas if t.lower() != current.lower()][:count], "source": "builtin"}


# ---------------------------------------------------------------- a whole series from the creator's own brief
BRIEF_SCHEMA = {"type": "OBJECT", "properties": {
    "format": {"type": "STRING"}, "title": {"type": "STRING"}, "genre": {"type": "STRING"},
    "language": {"type": "STRING"}, "visual_style": {"type": "STRING"}, "logline": {"type": "STRING"},
    "characters": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "name": {"type": "STRING"}, "species": {"type": "STRING"}, "visual_anchor": {"type": "STRING"},
        "personality": {"type": "STRING"}}, "required": ["name", "species", "visual_anchor", "personality"]}},
    "first_episode": {"type": "OBJECT", "properties": {"title": {"type": "STRING"}, "premise": {"type": "STRING"}}},
    "later_episodes": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "title": {"type": "STRING"}, "premise": {"type": "STRING"}}}},
    "places": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
        "name": {"type": "STRING"}, "kind": {"type": "STRING"}, "kit": {"type": "STRING"}, "about": {"type": "STRING"}}}},
    "recipe": {"type": "OBJECT", "properties": {"genre": {"type": "STRING"}, "worlds": {"type": "ARRAY", "items": {"type": "STRING"}},
               "flavour": {"type": "STRING"}, "audience": {"type": "STRING"}, "look": {"type": "STRING"}, "telling": {"type": "STRING"}}}},
    "required": ["format", "title", "genre", "language", "visual_style", "characters", "first_episode", "places"]}


def _brief_places(raw, pool: list) -> list[dict]:
    """The places read from the creator's own idea, cleaned like an idea's home places, each keeping its one-line
    "about". An idea that gave none gets none (the Initial Places box is left for the creator or Suggest places)."""
    if not isinstance(raw, list) or not any(isinstance(x, dict) and str(x.get("name") or "").strip() for x in raw):
        return []
    abouts: dict[str, str] = {}
    for x in raw:
        if isinstance(x, dict):   # named the way _home_places cleans names; the first description of a place is kept
            key = " ".join(re.sub(r"[(),;\n]+", " ", str(x.get("name") or "")).split())[:60].lower()
            abouts.setdefault(key, " ".join(str(x.get("about") or "").split())[:200])
    out = _home_places(raw, pool)
    for p in out:
        if abouts.get(p["name"].lower()):
            p["about"] = abouts[p["name"].lower()]
    return out


def series_from_brief(text: str, market: str = "IN") -> dict:
    """Read anything the creator pastes (a story, a list of characters, a concept, in any language) and set up the
    series from it: the best format, title, genre, language, look, every character and Episode 1's story."""
    text = (text or "").strip()
    if not text:
        return {"error": "Paste an idea, a story or characters first"}
    if not ai.ready():
        return {"error": "Set up an AI service in Settings to build a series from your own idea"}
    fl = formats.list_formats()
    menu = "\n".join(f"- {f['id']}: {f['name']} ({f['category']}): {f['description']}" for f in fl)
    prompt = f"""A creator pasted the idea below for a new animated YouTube series. Set the series up from it.

THEIR IDEA:
{text[:9000]}

Choose "format" from these ids (the closest fit):
{menu}

Fields:
- title: the series title (keep theirs if they gave one; in their language).
- genre: 2-5 words. language: the language code of their idea (hi, en, ...). logline: one sentence.
- visual_style: one comma-separated line describing the look of the series.
- characters: EVERY character they describe (keep their names and roles), up to 12. species = what they are in 2-3
  plain English words ("Cricket Captain", "Fast Bowler", "Old Woman", "Bear"). visual_anchor = their look in plain
  English, 8-16 words, colours tied to clothes or kit ("young man, blue India cricket kit, white helmet, holding a
  bat"); the 3D character is built from these words. personality = one line in their language.
- first_episode: title and premise: Episode 1's story, as complete as their idea gives it, in their language.
- later_episodes: the ideas their text gives for the next episodes (Episode 2, 3...), in order, each a title and
  premise in their language, as complete as their text gives them; [] when it gives none. Never invent them.
- places: the show's home places (where the characters live, meet, work, play), up to 5. EVERY location their idea
  names, with their names; if it names none, 3-4 that fit the idea. name = a short proper name in their language
  ("Meera's House", "Old Banyan Tree"). kind = what kind of place, 2-4 plain words in their language. kit = the 3D
  set it is built on, one of: {", ".join(recipes.KIT_NAMES)}. about = one short sentence: what stands there.
- recipe: the show's recipe read from their idea, one id each (worlds: 1-4 ids, or ["mixed"] if it travels everywhere):
  genre: {", ".join(recipes.GENRES)}
  worlds: {", ".join(recipes.WORLDS)}
  flavour: {", ".join(recipes.FLAVOURS)}
  audience: {", ".join(recipes.AUDIENCES)}
  look: {", ".join(recipes.LOOKS)}
  telling: {", ".join(recipes.TELLINGS)}
Market: {MARKETS.get(market, market)}.
"""
    last = None
    # (usage.studio_call asks again once when an answer comes back broken or too slow; this answer is capped lower
    # than the usual cap, as a full one is about 4,000 tokens, so a stuck one stops in seconds)
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, BRIEF_SCHEMA, "Studio: series from your idea", text[:60].replace("\n", " "),
                                    timeout=120, temperature=0.4, max_out=12000)
            r = raw[0] if isinstance(raw, tuple) else raw
            if not isinstance(r, dict) or not r.get("title"):
                continue
            fid = str(r.get("format") or "")
            if fid not in formats.FORMATS:
                fid = formats.guess(str(r.get("genre", "")), str(r.get("visual_style", "")))
            lang = str(r.get("language") or "en").lower()[:5]
            chars = []
            for c in r.get("characters") or []:
                if isinstance(c, dict) and str(c.get("name", "")).strip():
                    chars.append({k: str(c.get(k) or "").strip()[:240] for k in ("name", "species", "visual_anchor", "personality")})
            ep = r.get("first_episode") or {}
            rec = recipes.clean(r.get("recipe") if isinstance(r.get("recipe"), dict) else None, recipes.from_format(fid))
            return {"format": fid, "title": str(r["title"]).strip()[:90], "genre": str(r.get("genre") or "").strip()[:60],
                    "language": lang, "visual_style": str(r.get("visual_style") or formats.get(fid)["visual"]["style"]).strip()[:300],
                    "logline": str(r.get("logline") or "").strip()[:300], "characters": chars[:12],
                    "first_episode": {"title": str(ep.get("title") or "").strip()[:100],
                                      "premise": str(ep.get("premise") or "").strip()[:6000]},
                    # the plan's next episodes (Episode 2, 3...), kept with the show at Create (planned_episodes)
                    "later_episodes": [{"title": str(x.get("title") or "").strip()[:100],
                                        "premise": str(x.get("premise") or "").strip()[:3000]}
                                       for x in (r.get("later_episodes") or []) if isinstance(x, dict)
                                       and (str(x.get("premise") or "").strip() or str(x.get("title") or "").strip())][:20],
                    # the recipe the idea reads as (made to fit; what the AI left out comes from the format)
                    "recipe": rec,
                    # the places the idea names (the New Show form's Initial Places box), each on a set kit
                    "places": _brief_places(r.get("places"), recipes.place_pool(rec))}
        except Exception as e:  # noqa: BLE001
            last = e
            log.warning("series from brief with %s failed: %s", m, e)
    if last is not None and "free tier is not available" in str(last):
        return {"error": "Google says the Gemini free tier is not available for this key's project: set up billing at "
                         "aistudio.google.com/billing, or use another AI service on the AI page."}
    return {"error": ai.explain(last) if last is not None else "The AI could not read this idea right now; try again in a minute"}


# ---------------------------------------------------------------- the prompt to copy into another AI (New Show form)
MARKET_SHORT = {"IN": "India", "US": "the United States and a global English audience", "JP": "Japan",
                "GB": "the United Kingdom"}


def brief_prompt(market: str = "IN", lang: str = "") -> dict:
    """The ready-made prompt the creator copies into another AI (ChatGPT, Gemini...) to get a whole series written,
    whose answer is pasted into "Start from your own idea": Hindi for India, English for the other markets.
    The text is kept in a file anyone can edit: data/prompts/series_brief.<lang>.txt when it exists, else the one that
    comes with PeakCut (studio/prompt_templates/). {{FORMATS}}, {{GENRES}}... are filled with PeakCut's own choice
    names, so the answer picks them exactly. Returns {"lang", "text", "file"}."""
    from pathlib import Path
    from studio import config
    # India: Hindi unless English is asked for (both buttons are shown); every other market: English
    lang = lang if lang in ("hi", "en") else ("hi" if market == "IN" else "en")
    own = config.DATA_DIR / "prompts" / f"series_brief.{lang}.txt"
    shipped = Path(__file__).parent / "prompt_templates" / f"series_brief.{lang}.txt"
    src = own if own.is_file() else shipped
    try:
        text = src.read_text(encoding="utf-8")
    except OSError:
        text = (Path(__file__).parent / "prompt_templates" / "series_brief.en.txt").read_text(encoding="utf-8")
    fill = {"MARKET": "भारत" if lang == "hi" else MARKET_SHORT.get(market, market or "India"),
            "FORMATS": ", ".join(f["id"] for f in formats.list_formats()),
            "GENRES": ", ".join(recipes.GENRES), "WORLDS": ", ".join(w for w in recipes.WORLDS if w != "mixed"),
            "FLAVOURS": ", ".join(recipes.FLAVOURS), "AUDIENCES": ", ".join(recipes.AUDIENCES),
            "LOOKS": ", ".join(recipes.LOOKS), "TELLINGS": ", ".join(recipes.TELLINGS)}
    for k, v in fill.items():
        text = text.replace("{{" + k + "}}", v)
    return {"lang": lang, "text": text.strip() + "\n", "file": "your own (data folder)" if src == own else "PeakCut's"}


# ---------------------------------------------------------------- the show's starting places (New Show form)
START_PLACES_SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "name": {"type": "STRING"}, "kind": {"type": "STRING"}, "kit": {"type": "STRING"}, "about": {"type": "STRING"}},
    "required": ["name", "kind", "kit"]}}


def suggest_start_places(format_id: str = "", market: str = "IN", lang: str = "en", title: str = "", genre: str = "",
                         cast: str = "", recipe: dict | None = None, have: list | None = None, count: int = 4) -> dict:
    """The places a new show keeps coming back to, before the show exists: the "Initial Places" box of the New Show
    form, written like the cast ("Name (what kind of place)"). They fit the recipe's World, the cast and the market.
    Returns {"places": [{"name", "kind", "kit", "about"}], "source": "ai" | "builtin"}."""
    fid = format_id if format_id in formats.FORMATS else ""
    rec = recipes.clean(recipe if isinstance(recipe, dict) else None, recipes.from_format(fid))
    pool = recipes.place_pool(rec)
    have_low = {str(h).strip().lower() for h in (have or []) if str(h).strip()}
    count = max(2, min(int(count or 4), 6))
    lang = (lang or "en").lower()
    if ai.ready():
        fmt = formats.get(fid or None)
        prompt = f"""A new animated YouTube series is being planned. Suggest the {count} places it keeps coming back to
(its home places: where the characters live, meet, work, play or have adventures).
Series title: {title[:120] or '-'}. Format: {fmt['name']} ({fmt['category']}). Genre: {genre[:120] or '-'}.
Characters: {cast[:500] or '-'}
Market: {MARKETS.get(market, market)}.
{recipes.brief(rec)}
Places it already has (do not repeat): {', '.join(sorted(have_low)) or 'none'}

For each place:
- name: a short, memorable proper name, in {'Hindi (Devanagari)' if lang == 'hi' else 'the show language: ' + lang}
  (e.g. "Meera's House", "Old Banyan Tree", "Sunday Market"). Tie places to the characters where it fits.
- kind: what kind of place it is, 2-4 plain words in the same language (e.g. "village home", "jungle clearing").
- kit: the 3D set it is built on, one of: {', '.join(pool)}.
- about: one short sentence: what stands there and how it feels.
Make the places clearly different from each other."""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, START_PLACES_SCHEMA, "Studio: starting places", title[:60] or "new show",
                                        timeout=40, temperature=0.8)
                res = raw[0] if isinstance(raw, tuple) else raw
                if isinstance(res, dict):
                    res = res.get("places") or [res]
                out, seen = [], set(have_low)
                for x in res or []:
                    if not isinstance(x, dict):
                        continue
                    name = " ".join(re.sub(r"[(),;\n]+", " ", str(x.get("name") or "")).split())[:60]
                    if not name or name.lower() in seen:
                        continue
                    seen.add(name.lower())
                    kit = str(x.get("kit") or "").strip()
                    kit = kit if kit in recipes.KIT_NAMES else (pool[0] if pool else "village")
                    kind = " ".join(re.sub(r"[(),;\n]+", " ", str(x.get("kind") or "")).split())[:40] or recipes.KIT_NAMES[kit]
                    out.append({"name": name, "kind": kind, "kit": kit, "about": str(x.get("about") or "").strip()[:200]})
                if out:
                    return {"places": out[:count], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("starting places from %s failed: %s", m, e)
    # no AI: the recipe World's own set kits, ones not in the box yet
    kits = [k for k in pool if recipes.KIT_NAMES[k].lower() not in have_low]
    random.shuffle(kits)
    return {"places": [{"name": recipes.KIT_NAMES[k], "kind": recipes.KIT_NAMES[k].lower(), "kit": k, "about": ""}
                       for k in (kits or pool)[:count]], "source": "builtin"}


LOCATION_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "name": {"type": "STRING"},
            "kit": {"type": "STRING"},
            "era": {"type": "STRING"},
            "culture": {"type": "STRING"},
            "landmarks": {"type": "ARRAY", "items": {"type": "STRING"}},
            "description": {"type": "STRING"},
        },
        "required": ["name", "kit", "era", "culture"],
    },
}


def suggest_locations(series: dict, hint: str = "", count: int = 3, lang_override: str = "") -> dict:
    """Suggest 3D set locations for this series (from a user description or the series theme).
    Returns {"locations": [...], "source": "ai" | "builtin"}."""
    from studio.anim3d import sets as _sets
    fmt = formats.resolve(series)
    lang = (lang_override or series.get("default_language") or "en").lower()
    have = [str(l.get("name") or "") for l in (series.get("locations") or [])]
    kits_str = ", ".join(_sets.KITS)
    count = max(1, min(int(count or 3), 5))
    if ai.ready():
        prompt = f"""You design 3D recurring locations (sets) for the animated series "{series.get('title', '')}" ({fmt['name']}, {fmt['category']}).
Language: {lang}. Existing locations (do not repeat): {', '.join(have) or 'none'}.
{recipes.brief(recipes.of_series(series))}
Series idea: {str(series.get('brief') or '')[:600] or '-'}
Recent episodes: {'; '.join(f"{e.get('title', '')}: {str(e.get('summary', ''))[:120]}" for e in (series.get('episodes') or [])[-3:]) or 'none yet'}
User description / request: {hint[:400] or 'suggest fitting places for this series'}

TASK: Return {count} distinct location ideas.
- name: short memorable place name (e.g. "Dadi's Haveli", "Misty Temple Courtyard", "Jungle Waterfall").
- kit: MUST be one of: {kits_str}.
- era: one of ancient | modern | future.
- culture: one of indian | western | japanese.
- landmarks: 1-3 concrete visual landmarks seen there.
- description: 1 short sentence describing the atmosphere and props."""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, LOCATION_SCHEMA, "Studio: location ideas",
                                        series.get("title", ""), timeout=40, temperature=0.8)
                res = raw[0] if isinstance(raw, tuple) else raw
                if isinstance(res, dict):
                    res = res.get("locations") or [res]
                out = []
                for x in res or []:
                    if not isinstance(x, dict) or not str(x.get("name") or "").strip():
                        continue
                    kit = str(x.get("kit") or "").strip()
                    if kit not in _sets.KITS:
                        kit = _sets.scene_set({"setting": f"{x.get('name')} {hint}"}, fmt, series, 1).get("preset", "village")
                    era = str(x.get("era") or "modern").lower()
                    era = era if era in ("ancient", "modern", "future") else "modern"
                    cul = str(x.get("culture") or ("indian" if lang == "hi" else "western")).lower()
                    cul = cul if cul in ("indian", "western", "japanese") else "indian"
                    out.append({
                        "name": str(x["name"]).strip()[:80],
                        "kit": kit, "era": era, "culture": cul,
                        "landmarks": [str(k)[:40] for k in (x.get("landmarks") or [])[:3]],
                        "description": str(x.get("description") or "").strip()[:200],
                    })
                if out:
                    return {"locations": out[:count], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("location suggest failed with %s: %s", m, e)

    # Built-in fallback using sets.scene_set keyword rules
    base = hint.strip() or (series.get("genre") or "village")
    guess = _sets.scene_set({"setting": base}, fmt, series, 1)
    kit = guess.get("preset") or "village"
    cul = guess.get("culture") or ("indian" if lang == "hi" else "western")
    era = guess.get("era") or "modern"
    alts = [k for k in ("village", "jungle", "temple", "haveli", "bazaar", "river", "waterfall", "mela") if k != kit]
    out = [{"name": (hint.strip()[:45] if hint.strip() else kit.replace("_", " ").title()),
            "kit": kit, "era": era, "culture": cul, "landmarks": [], "description": f"3D {kit.replace('_', ' ')} set"}]
    for k in alts[: max(0, count - 1)]:
        out.append({"name": k.replace("_", " ").title(), "kit": k, "era": era, "culture": cul,
                    "landmarks": [], "description": f"3D {k.replace('_', ' ')} set"})
    return {"locations": out[:count], "source": "builtin"}


SCENE_PROMPT_SCHEMA = {
    "type": "ARRAY",
    "items": {
        "type": "OBJECT",
        "properties": {
            "label": {"type": "STRING"},
            "setting": {"type": "STRING"},
            "kit": {"type": "STRING"},
            "time": {"type": "STRING"},
            "weather": {"type": "STRING"},
            "visual_prompt": {"type": "STRING"},
        },
        "required": ["label", "visual_prompt"],
    },
}


def suggest_scene_prompts(series: dict, scene: dict, hint: str = "", count: int = 3) -> dict:
    """Generate 3 visual prompt + set suggestions for an episode scene before writing/rendering it."""
    from studio.anim3d import sets as _sets
    fmt = formats.resolve(series)
    chars = ", ".join(f"{c.get('name')} ({c.get('visual_anchor', '')[:60]})" for c in (series.get("characters") or [])[:6])
    cur_set = scene.get("setting") or ""
    cur_dlg = str(scene.get("dialogue") or "")[:400]
    kits_str = ", ".join(_sets.KITS)
    count = max(1, min(int(count or 3), 4))
    if ai.ready():
        prompt = f"""You are the Visual Director for "{series.get('title', '')}" ({fmt['name']}).
Style DNA: {fmt['visual']['style']}
Cast: {chars or 'episode characters'}
Current scene setting: {cur_set or '-'}
Current dialogue: {cur_dlg or '-'}
User scene description / idea: {hint[:500] or 'enhance this scene visually'}

TASK: Suggest {count} vivid, ready-to-render 3D scene prompt options.
Each option has:
- label: short 2-4 word tag (e.g. "Moonlit Chase", "Sunny Market Reveal").
- setting: concise scene setting text.
- kit: one of {kits_str}.
- time: one of dawn | morning | noon | afternoon | sunset | dusk | night | midnight.
- weather: one of clear | cloudy | rain | storm | fog | mist.
- visual_prompt: rich English 3D prompt (20-40 words) naming characters, actions, concrete props/colors, lighting, and camera framing."""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, SCENE_PROMPT_SCHEMA, "Studio: scene prompt ideas",
                                        series.get("title", ""), timeout=40, temperature=0.85)
                res = raw[0] if isinstance(raw, tuple) else raw
                if isinstance(res, dict):
                    res = res.get("prompts") or [res]
                out = []
                for x in res or []:
                    if not isinstance(x, dict) or not str(x.get("visual_prompt") or "").strip():
                        continue
                    kit = str(x.get("kit") or "").strip()
                    if kit not in _sets.KITS:
                        kit = ""
                    out.append({
                        "label": str(x.get("label") or "Option").strip()[:40],
                        "setting": str(x.get("setting") or cur_set).strip()[:100],
                        "kit": kit,
                        "time": str(x.get("time") or "").strip().lower(),
                        "weather": str(x.get("weather") or "").strip().lower(),
                        "visual_prompt": str(x["visual_prompt"]).strip()[:500],
                    })
                if out:
                    return {"prompts": out[:count], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("scene prompt suggest failed with %s: %s", m, e)

    desc = hint.strip() or cur_set or "Characters exploring together"
    guess = _sets.scene_set({"setting": desc}, fmt, series, 1)
    kit = guess.get("preset") or "village"
    style = fmt["visual"]["style"]
    return {
        "prompts": [
            {"label": "Wide Action Shot", "setting": desc[:80], "kit": kit, "time": "morning", "weather": "clear",
             "visual_prompt": f"{style}, wide establishing shot of {desc}, characters moving with expressive gestures, bright clear lighting"},
            {"label": "Dramatic Close-Up", "setting": desc[:80], "kit": kit, "time": "sunset", "weather": "clear",
             "visual_prompt": f"{style}, dramatic medium close-up of {desc}, warm golden rim light, vivid props and reactions"},
            {"label": "Atmospheric Night", "setting": desc[:80], "kit": kit, "time": "night", "weather": "mist",
             "visual_prompt": f"{style}, cinematic night shot of {desc}, glowing lanterns and moonlight, rich depth of field"},
        ][:count],
        "source": "builtin",
    }


_CHAR_DNA_SCHEMA = {
    "type": "OBJECT",
    "properties": {"visual_anchor": {"type": "STRING"}},
    "required": ["visual_anchor"],
}


def suggest_character_dna(series: dict, char: dict, hint: str = "") -> dict:
    """Generate or enhance a 3D Visual Anchor (DNA) description for an existing character."""
    fmt = formats.resolve(series)
    name = char.get("name", "Character")
    species = char.get("species", "Character")
    pers = char.get("personality", "")
    cur = char.get("visual_anchor", "")
    if ai.ready():
        prompt = f"""You write concise 3D character design descriptions for "{series.get('title', '')}" ({fmt['name']}).
Character: {name} ({species}). Personality: {pers or '-'}.
Current description: {cur or '-'}
User hint / request: {hint[:300] or 'make a vivid, distinct, memorable 3D cartoon design'}

Write ONE plain English visual_anchor (15-28 words) specifying:
body size/shape, age, skin/fur/feather color, hair or ears, clothing items with colors, and one signature accessory or held item."""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, _CHAR_DNA_SCHEMA, "Studio: character DNA", name, timeout=30, temperature=0.85)
                res = raw[0] if isinstance(raw, tuple) else raw
                txt = str(res.get("visual_anchor") if isinstance(res, dict) else res).strip().strip('"').strip("'")
                if txt and len(txt.split()) >= 5:
                    return {"visual_anchor": txt[:300], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("character DNA suggest failed with %s: %s", m, e)
    base = hint.strip() or cur or f"cute 3d {species.lower()}, bright colorful outfit, friendly smile"
    return {"visual_anchor": f"{base}, expressive eyes, signature scarf, vibrant colors"[:300], "source": "builtin"}


_LOC_DESC_SCHEMA = {
    "type": "OBJECT",
    "properties": {"description": {"type": "STRING"}},
    "required": ["description"],
}


def suggest_location_description(series: dict, name: str = "", kit: str = "", era: str = "",
                                 culture: str = "", hint: str = "", lang_override: str = "") -> dict:
    """Generate a fresh 3D Set Description combining the location's title, set kit, era, culture and user hint."""
    fmt = formats.resolve(series)
    lang = (lang_override or series.get("default_language") or "en").lower()
    if ai.ready():
        prompt = f"""You describe 3D sets for the animated series "{series.get('title', '')}" ({fmt['name']}).
Language: {lang}.
Location Title: {name or '-'}
Set Type: {kit or 'auto'}
Era: {era or 'modern'}
Culture: {culture or 'indian'}
Current / user note: {hint[:300] or '-'}

Write a FRESH, vivid 1-2 sentence 3D set description in {lang} that combines the Location Title, Set Type ({kit}), Era ({era}), and Culture ({culture}), naming visible architecture, props, and lighting. Make it distinct from the current note."""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, _LOC_DESC_SCHEMA, "Studio: location description",
                                        name or kit or "Location", timeout=30, temperature=0.9)
                res = raw[0] if isinstance(raw, tuple) else raw
                txt = str(res.get("description") if isinstance(res, dict) else res).strip().strip('"').strip("'")
                if txt and len(txt.split()) >= 4:
                    return {"description": txt[:400], "source": "ai"}
            except Exception as e:  # noqa: BLE001
                log.warning("location description suggest failed with %s: %s", m, e)
    parts = [p for p in (era, culture, (kit or "set").replace("_", " "), name) if p]
    return {"description": f"3D {' '.join(parts)} with atmospheric lighting and props."[:400], "source": "builtin"}
