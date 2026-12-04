"""Roadmap Step 5: Show Recipes (plan 16) and ideas of every kind (plan 15), plus the leftovers fitted in.

    python tests/test_recipes.py

Offline: the AI is replaced by stand-ins that answer what a real one might, so no key is used. No browser."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
data = Path(tempfile.mkdtemp(prefix="peakcut-recipes-"))
os.environ["PEAKCUT_DATA"] = str(data)
os.environ["PEAKCUT_ACCOUNTS"] = "0"   # the Studio pages as the one owner (tests/run.py turns sign-in on for the others)
os.environ["PEAKCUT_AI_PROVIDER"] = "none"
os.environ["PEAKCUT_AI_KEY"] = ""

from studio import ai, concepts, formats, memory, recipes, soundtrack, storyteller  # noqa: E402
from studio.anim3d import director, props as vault, story  # noqa: E402


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


# ---------------------------------------------------------------- the recipe: 6 choices, only ones that fit
opts = recipes.options()
check("the 6 choices are offered", all(len(opts[k]) >= 3 for k in ("genre", "worlds", "flavour", "audience", "look", "telling")))
check("every format stands for a recipe (formats are presets)", all(k in opts["formats"] for k in formats.FORMATS))
check("every world's places are places the 3D studio builds",
      all(k in recipes.KIT_NAMES for w in recipes.WORLDS.values() for k in w[2]))
from studio.anim3d import sets as _sets  # noqa: E402
check("the places list is the studio's own set kits", set(recipes.KIT_NAMES) == set(_sets.KITS))
r = recipes.clean({"genre": "horror", "worlds": ["spooky"], "flavour": "spooky", "audience": "toddlers", "look": "noir",
                   "telling": "narrated"})
check("a scary choice for toddlers is swapped for one that fits",
      r["audience"] == "toddlers" and r["genre"] != "horror" and r["flavour"] != "spooky" and r["look"] != "noir"
      and not recipes.clashes(r))
check("the pairs that don't fit are named in plain words",
      recipes.clashes({**recipes.DEFAULT, "audience": "toddlers", "genre": "spooky"}) == ["Spooky is not offered with Toddlers (2–4)"])
check("Mixed travels everywhere and stands alone", recipes.clean({"worlds": ["city", "mixed"]})["worlds"] == ["mixed"])
check("Surprise me always fits together", all(not recipes.clashes(recipes.surprise(i)) for i in range(40)))

# ---------------------------------------------------------------- the recipe drives the engine
plain = formats.resolve({"format": "kids_3d"})
check("a show without a recipe is made exactly as before", "recipe" not in plain and plain["grade"] == formats.get("kids_3d")["grade"])
fm = formats.resolve({"format": "kids_3d", "recipe": {"genre": "mystery", "worlds": ["city"], "flavour": "spooky",
                                                      "audience": "big_kids", "look": "noir", "telling": "narrated"}})
check("the Look sets the finish, the grade and the captions",
      fm["render_style"] == "cinematic" and fm["grade"] == recipes.LOOKS["noir"][3] and fm["captions"]["template"] == "b-minimal")
check("Telling and Audience set the voice mode and the pace",
      fm["story"]["narration"] == "narrated" and fm["story"]["scene_sec"] == 40 and fm["audience"] == "kids 8-12")
check("another genre brings its own story beats and pitch angles",
      fm["story"]["structure"][1] == "The first clue" and fm["story"]["pitch_types"][0] == "mystery")
check("the music follows the flavour (spooky) over the genre", soundtrack.theme_for(fm)["name"] == "horror")
brief = formats.story_brief(fm)
check("the script writer gets the recipe: genre rules, the world's places and the words for the audience",
      "SHOW RECIPE" in brief and "DETECTIVE WRITING" in brief and "City street" in brief and "WORDS:" in brief)
own = formats.resolve({"format": "horror", "recipe": recipes.from_format("horror")})
check("a show in its format's own genre keeps the format's hand-written tone",
      "No gore" in formats.story_brief(own))
news = formats.story_brief(formats.resolve({"format": "kids_news", "recipe": recipes.from_format("kids_news")}))
check("Kids News keeps out politics, wars, crime and tragedies", "Never politics, wars, crime, tragedies" in news)
toon = formats.resolve({"format": "horror", "recipe": {**recipes.from_format("horror"), "look": "bright_toon"}})
check("a toon Look gives the toon finish", toon["render_style"] == "toon")

# ---------------------------------------------------------------- formats: honest names, three new ones, examples for all
names = [f["name"] for f in formats.FORMATS.values()]
check("no format promises a 2D, pixel or photo look the 3D studio can't make",
      not any(w in n for n in names for w in ("2D", "Pixel Art", "Stop-Motion", "Photoreal")))
check("three new 3D formats", all(k in formats.FORMATS for k in ("ai_tech", "kids_news", "future_city")))
check("every format has example topics", all(f.get("examples") for f in formats.FORMATS.values()))

# ---------------------------------------------------------------- series ideas from many worlds (no AI)
kids = formats.get("kids_3d")
batch = concepts._builtin(kids, "IN", "hi", 4)
check("built-in ideas: four, each from a different world, each with places the studio builds",
      len(batch) == 4 and len({i["world"] for i in batch}) == 4
      and all(i["places"] and all(p in recipes.KIT_NAMES for p in i["places"]) for i in batch))
check("about 30 built-in ideas over all the worlds",
      len(concepts.BUILTIN) >= 28 and {b[0] for b in concepts.BUILTIN} >= set(recipes.WORLDS) - {"mixed"})
again = concepts._builtin(kids, "IN", "hi", 4, None, [i["world"] for i in batch])
check("More ideas brings worlds not shown yet", not ({i["world"] for i in again} & {i["world"] for i in batch}))
fut = concepts._builtin(kids, "IN", "hi", 3, recipes.clean({"genre": "scifi", "worlds": ["future"], "audience": "kids"}))
check("a chosen world keeps the ideas in it", sum(i["world"] == "future" for i in fut) >= 2)
grown = concepts._builtin(formats.get("horror"), "IN", "en", 4)
check("grown-up shows never get toddler ideas, and the scary ones come first",
      grown[0]["world"] == "spooky" and all(i["title"] != "Goodnight, Meera" for i in grown))

# ---------------------------------------------------------------- series ideas with the AI: the variety rule is checked
def fake_ideas(*worlds):
    return [{"title": f"Idea {w} {k}", "genre": "x", "logline": "y", "hook": "z", "visual_style": "v", "world": w,
             "places": ["future_city", "made_up_place", "lab"],
             "character_seed": [{"name": f"N{k}{j}", "species": "Kid", "visual_anchor": "a kid", "personality": ""} for j in range(4)]}
            for k, w in enumerate(worlds)]


seen = {"prompts": []}
answers = [fake_ideas("village_jungle", "village_jungle", "future", "future"), fake_ideas("space", "sea")]


def ai_answer(m, prompt, *a, **k):
    seen["prompts"].append(prompt)
    return answers.pop(0) if answers else []


with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(concepts.usage, "studio_call", side_effect=ai_answer):
    memory.create_series("Old Jungle Show", genre="Jungle Fables")
    got = concepts.suggest("kids_3d", "IN", "hi", count=4, recipe=recipes.DEFAULT, seen_worlds=["home"])["concepts"]
p0 = seen["prompts"][0]
check("the AI is told the variety rule, the worlds with their places, the recipe and the user's other shows",
      "recipe: the show recipe that suits this idea best" in p0 and "VARIETY RULE" in p0 and "future_city" in p0 and "SHOW RECIPE" in p0 and "Old Jungle Show" in p0
      and "already been shown" in p0)
check("repeats are dropped and asked for once more: four ideas from four worlds",
      [i["world"] for i in got] == ["village_jungle", "future", "space", "sea"] and len(seen["prompts"]) == 2)
check("only places the studio builds are kept", all("made_up_place" not in i["places"] for i in got))
check("every idea carries its whole recipe, with its own world (Use This Blueprint sets the recipe rows from it)",
      all(i["recipe"]["worlds"] == [i["world"]] and not recipes.clashes(i["recipe"]) for i in got + batch)
      and all(set(i["recipe"]) == {"genre", "worlds", "flavour", "audience", "look", "telling"} for i in got))
answers = [[dict(fake_ideas("space")[0], recipe={"genre": "space", "flavour": "exciting", "audience": "teens", "look": "scifi_glow", "telling": "dialogue"})]]
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]),         patch.object(concepts.usage, "studio_call", side_effect=ai_answer):
    one = concepts.suggest("kids_3d", "IN", "hi", count=1, recipe=recipes.DEFAULT)["concepts"][0]
check("the AI's recipe for an idea is kept (genre, flavour, audience, look, telling)",
      one["recipe"] == {"genre": "space", "flavour": "exciting", "audience": "teens", "look": "scifi_glow",
                        "telling": "dialogue", "worlds": ["space"]})
answers = [fake_ideas("future", "future", "future"), fake_ideas("future")]
seen["prompts"] = []
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]),         patch.object(concepts.usage, "studio_call", side_effect=ai_answer):
    two = concepts.suggest("kids_3d", "IN", "hi", count=4, recipe={**recipes.DEFAULT, "worlds": ["future", "space"]})["concepts"]
check("with two worlds chosen the batch is still full (two per world allowed), topped up when the AI falls short",
      len(two) == 4 and sum(i["world"] == "future" for i in two) <= 2 and "at most 2 in any one world" in seen["prompts"][0])
brief_answer = {"format": "kids_3d", "title": "Gully Kings", "genre": "cricket", "language": "hi", "visual_style": "v",
                "characters": [{"name": "Raju", "species": "Boy", "visual_anchor": "a boy", "personality": "p"}],
                "first_episode": {"title": "t", "premise": "p"},
                "recipe": {"genre": "sports", "worlds": ["sports", "city"], "flavour": "funny", "audience": "big_kids",
                           "look": "pop", "telling": "dialogue"}}
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]),         patch.object(concepts.usage, "studio_call", side_effect=lambda *a, **k: brief_answer):
    fb = concepts.series_from_brief("गली क्रिकेट की कहानी…")
check("Build series from your idea also reads the recipe from it",
      fb["recipe"]["genre"] == "sports" and fb["recipe"]["worlds"] == ["sports", "city"] and fb["recipe"]["look"] == "pop")

# ---------------------------------------------------------------- next-episode pitches travel; the story so far is kept
s = memory.create_series("Pitch Show", format="kids_3d", characters=[{"name": "Meera", "species": "Kid"}])
memory.update_series(s["id"], {"recipe": {**recipes.DEFAULT, "worlds": ["village_jungle"]}})
memory.register_location(s["id"], {"name": "Village", "kit": "village"})
memory.add_episode(s["id"], {"episode_num": 1, "title": "One", "summary": "s", "unresolved_hook": "the map was torn",
                             "status": "completed",
                             "story_threads": {"open_threads": ["who tore the map?"], "rivalries": ["Meera vs Kalu"],
                                               "standings": "Meera's team 2, Kalu's team 1"}})
seen = {}


def pitch_answer(m, prompt, *a, **k):
    seen["p"] = prompt
    return [{"id": "", "type": "adventure", "title": "A", "logline": "l", "hook": "h", "featured_characters": ["Meera"],
             "places": ["river", "nowhere"]}, {"id": "", "type": "x", "title": "B", "logline": "l", "hook": "h",
                                                "featured_characters": ["Meera"], "places": ["space"]}]


with patch.object(ai, "models", return_value=["m"]), patch.object(storyteller.usage, "studio_call", side_effect=pitch_answer):
    pitches = storyteller.pitch_next_episodes(s["id"])
p = seen["p"]
check("one pitch takes the cast somewhere new, outside their world (and not where they've been)",
      '"journey_to_a_new_place"' in p and "SOMEWHERE NEW" in p and "village," not in p.split("SOMEWHERE NEW")[1].split("\n")[0])
check("the first pitch picks up the last ending", "pays it off" in p)
check("the story so far reaches the writer: open threads, rivalries, standings",
      "who tore the map?" in p and "Meera vs Kalu" in p and "Meera's team 2" in p)
check("each pitch keeps only places the studio builds", pitches[0]["places"] == ["river"])
with patch.object(ai, "models", return_value=["m"]), patch.object(storyteller.usage, "studio_call", side_effect=pitch_answer):
    storyteller.pitch_next_episodes(s["id"], 3, 15)
check("a short episode's pitches are planned for it: 3 scenes of 15 seconds, one moment per scene",
      "3 scenes of about 15 seconds" in seen["p"] and '"outline": 3 moments, one per scene' in seen["p"])
with patch.object(ai, "models", return_value=["m"]), patch.object(storyteller.usage, "studio_call", side_effect=pitch_answer):
    storyteller.pitch_next_episodes(s["id"])
p = seen["p"]
check("each pitch is asked for as a complete story plan: the whole story, who does what, a scene-by-scene outline",
      "COMPLETE STORY PLAN" in p and '"outline": 6-8 moments' in p and '"roles"' in p and "3-5 characters" in p
      and all(k in storyteller.PITCH_SCHEMA["items"]["properties"] for k in ("story", "roles", "outline")))
seen_script = {}


def script_answer(m, prompt, *a, **k):
    seen_script.setdefault("p", prompt)
    raise RuntimeError("stop here")


rich = {"title": "The Lost Robot", "logline": "A robot goes missing.", "hook": "h",
        "story": "Meera finds the lab empty. The robot left a trail of bolts.",
        "roles": [{"name": "Meera", "role": "follows the trail"}],
        "outline": [{"place": "lab", "who": ["Meera"], "what": "She finds the empty lab."},
                    {"place": "future_city", "who": ["Meera", "Raju"], "what": "They follow the bolts across the city."}]}
with patch.object(ai, "models", return_value=["m"]), patch.object(storyteller.usage, "studio_call", side_effect=script_answer):
    try:
        storyteller.generate_episode_script(s["id"], rich, target_scenes=4, scene_duration=20)
    except Exception:  # noqa: BLE001
        pass
sp = seen_script.get("p", "")
check("the script writer gets the pitch's whole story, who does what and the outline to follow, in order",
      "The whole story: Meera finds the lab empty" in sp and "Meera: follows the trail" in sp
      and "STORY OUTLINE" in sp and "2. [future_city] Meera, Raju: They follow the bolts" in sp)
check("the angles rotate from episode to episode, always with a journey",
      storyteller.pitch_angles(["a", "b"], 1)[0] == "a" and storyteller.pitch_angles(["a", "b"], 2)[0] == "b"
      and all(storyteller.pitch_angles(["a"], n)[2] == "journey_to_a_new_place" for n in range(1, 6)))
with patch.object(ai, "models", return_value=[]), patch.object(ai, "ready", return_value=False), \
        patch.object(storyteller.usage, "studio_call", side_effect=RuntimeError("off")):
    offline = storyteller.pitch_next_episodes(s["id"])
with patch.object(ai, "models", return_value=["m"]), patch.object(ai, "ready", return_value=True), \
        patch.object(storyteller.usage, "studio_call", side_effect=TimeoutError("The read operation timed out")):
    slow = storyteller.pitch_next_episodes(s["id"])
check("an AI that is set up but too slow gives no made-up ideas, and says why (press again)",
      slow == [] and "took too long" in storyteller.last_pitch_error and "Press again" in storyteller.last_pitch_error)
asked = []


def too_slow(m, *a, **kw):
    asked.append((m, kw.get("timeout")))
    raise TimeoutError("The read operation timed out")


with patch.object(ai, "models", return_value=["a", "b"]), patch.object(ai, "ready", return_value=True), \
        patch.object(storyteller.usage, "studio_call", side_effect=too_slow):
    long_ep = storyteller.generate_episode_script(s["id"], "a long journey", target_scenes=12, scene_duration=60)
check("a long script gets 5 minutes; a model that ran out of time is not asked again; the message suggests fewer scenes",
      asked == [("a", 300), ("b", 300)] and "took too long" in long_ep.get("error", "") and "fewer scenes" in long_ep["error"])
check("the ideas get 90 seconds (three whole story plans are a long answer)",
      'Studio: episode ideas", ctx.get("title", ""), timeout=90' in Path("studio/storyteller.py").read_text(encoding="utf-8"))
check("the built-in pitches (no AI) also go to different places, the last one somewhere new",
      len(offline) == 3 and all(x.get("places") for x in offline)
      and not set(offline[2]["places"]) & set(recipes.place_pool(recipes.of_series(memory.get_series(s["id"])))))
check("the script asks for the story threads after each episode", "story_threads" in storyteller.SCRIPT_SCHEMA["properties"])
junk = {"do": [{"who": "KaranidlyNameIsPlaceholderButIUseRealNameSoonAndItsKaranButWait", "act": ""},
               {"who": "Mansi", "act": "walk to", "target": "Karan"}, {"who": "Nobody", "act": "wave"},
               {"who": "Karan", "act": "I think he should look around because it is dark"}],
        "react": [{"who": "Mansi", "face": "scared", "to": "Karan"}]}
check("the AI's acting is checked: run-on text and unknown characters are dropped, good entries kept and tidied",
      storyteller._clean_acting_line(junk, ["Karan", "Mansi"]) ==
      {"do": [{"who": "Mansi", "act": "walk_to", "target": "Karan"}], "react": [{"who": "Mansi", "face": "scared", "to": "Karan"}]}
      and storyteller._clean_setup({"start": [{"who": "KaranXYZ", "where": "left"}]}, ["Karan"])["start"] == [{"who": "Karan", "where": "left"}])
memory.update_series(s["id"], {"continuity": "standalone"})
with patch.object(ai, "models", return_value=["m"]), patch.object(storyteller.usage, "studio_call", side_effect=pitch_answer):
    storyteller.pitch_next_episodes(s["id"])
check("Standalone episodes: no continuing of hooks or threads, the writer is told each stands alone",
      "stand alone" in seen["p"] and "pays it off" not in seen["p"] and "who tore the map?" not in seen["p"])

# ---------------------------------------------------------------- things in or on containers
check("'आम टोकरी में', 'on the table', 'in my bag' are read as containers",
      story.container_in("सेब टोकरी में रखे हैं", "apple") == "basket" and story.container_in("The key is on the table", "key") == "table"
      and story.container_in("a ball in my bag", "ball") == "bag" and story.container_in("बक्से के अंदर खज़ाना", "treasure") == "box"
      and story.container_in("Read the book", "book") == "")
fmt = formats.get("kids_3d")
series = {"default_language": "en", "characters": [{"name": "Meera", "species": "Kid"}, {"name": "Raju", "species": "Kid"},
                                                   {"name": "Golu", "species": "Bear"}]}


def spec_for(text, who="Meera", chars=("Meera", "Golu")):
    ws = text.split()
    words = [{"w": w, "s": round(0.6 + k * 0.4, 2), "e": round(0.95 + k * 0.4, 2)} for k, w in enumerate(ws)]
    sc = {"setting": "garden", "set": {"kit": "garden"}, "characters": list(chars), "lines": [{"speaker": who, "text": text}]}
    return director.build_spec(sc, series, fmt, "en", [(0.6, 0.6 + len(ws) * 0.4)], words, 7.0, 1, "16:9", "t",
                               size=(320, 180), fps=12)


# ---------------------------------------------------------------- the narrator opens, everyone due to walk in later
nar = "The lights of the space station glow softly while the station hums all around in the quiet night"
l2, l3 = "Where are my shoes now", "They are floating over there"
words = []
t = 0.4
spans = []
for text in (nar, l2, l3):
    s0 = t
    for w in text.split():
        words.append({"w": w, "s": round(t, 2), "e": round(t + 0.35, 2)}); t += 0.4
    spans.append((s0, t)); t += 0.3
sc_open = {"setting": "garden", "set": {"kit": "garden"}, "characters": ["Meera", "Golu"], "lines": [
    {"speaker": "Narrator", "text": nar}, {"speaker": "Meera", "text": l2, "do": [{"who": "Meera", "act": "walk_in"}]},
    {"speaker": "Golu", "text": l3, "do": [{"who": "Golu", "act": "walk_in"}]}]}
sp_open = director.build_spec(sc_open, series, fmt, "en", spans, words, t + 1, 3, "16:9", "open", size=(320, 180), fps=12)
starts = sorted(min([w["t0"] for w in c.get("walk") or [] if w["kind"] == "in"] or [99]) for c in sp_open["cast"])
check("the narrator opening a scene that everyone walks into later: the first of them walks in during the narration",
      starts[0] < 1.0 and starts[1] > 5.0)

# ---------------------------------------------------------------- every line in the show's language
from studio import lang_guard  # noqa: E402
check("a line in English in a Hindi show is found; Hindi lines, names and short Hinglish are not",
      lang_guard.wrong("Space Station Metro City 2050 glows with floating lights", "hi")
      and not lang_guard.wrong("(हंसते हुए) अरे मेरे लाल जूते!", "hi") and not lang_guard.wrong("Raju!", "hi")
      and not lang_guard.wrong("OK chalo", "hi") and lang_guard.wrong("यह मेरा घर है", "en") and not lang_guard.wrong("Hello friends", "en"))
mixed = {"title": "T", "scenes": [{"dialogue": "x", "lines": [{"speaker": "Narrator", "text": "The lights glow softly in the station."},
                                                             {"speaker": "Raghu", "text": "अरे मेरे जूते!"}]}]}
asked = {}
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]),         patch.object(lang_guard.usage, "studio_call", side_effect=lambda m, p, *a, **k: asked.setdefault("p", p) and [{"n": 0, "text": "स्टेशन की रोशनी धीरे-धीरे चमकती है।"}]):
    r = lang_guard.fix(mixed, "hi", "Metro City")
check("the English line is rewritten in Hindi in one request; the Hindi line is left alone; the dialogue text follows",
      r == {"found": 1, "fixed": 1} and mixed["scenes"][0]["lines"][0]["text"].startswith("स्टेशन")
      and mixed["scenes"][0]["lines"][1]["text"] == "अरे मेरे जूते!" and "Hindi" in asked["p"]
      and mixed["scenes"][0]["dialogue"].startswith("Narrator: स्टेशन"))
calls_lg = []
with patch.object(ai, "ready", return_value=True), patch.object(lang_guard.usage, "studio_call", side_effect=lambda *a, **k: calls_lg.append(1)):
    lang_guard.fix({"scenes": [{"lines": [{"speaker": "Raghu", "text": "अरे!"}]}]}, "hi")
check("a script already all in the show's language costs no AI call", calls_lg == [])

ps = spec_for("Look Golu the apples are in the basket")["story"]["props"]
apple = next(x for x in ps if x["name"] == "apple")
basket = next(x for x in ps if x["name"] == "basket")
check("a thing said to be in a basket sits in it (the basket comes with it)",
      apple["on"] == basket["id"] and apple["on_how"] == "in" and apple["x"] == basket["x"])
ps = spec_for("The key is on the table Golu")["story"]["props"]
check("a key on the table rests on top of it", any(x["name"] == "key" and x.get("on_how") == "on" for x in ps))

# ---------------------------------------------------------------- someone named but not in the scene: a thought bubble
ps = spec_for("I wish Raju was here with us today")["story"]["props"]
dream = [x for x in ps if x.get("figure")]
check("a show character named but not in the scene shows in a thought bubble over the speaker",
      len(dream) == 1 and dream[0]["how"] == "bubble" and dream[0]["who"] == "meera" and dream[0]["figure_name"] == "Raju")
ps = spec_for("Golu come here please")["story"]["props"]
check("someone who IS in the scene is not put in a bubble", not any(x.get("figure") for x in ps))

# ---------------------------------------------------------------- the show's own things (Things page)
sv = {"props": [{"id": "magic-lamp", "name": "magic lamp", "words": ["magic lamp", "चिराग"], "how": "pop",
                 "recipe": [{"shape": "sphere", "size": [0.2], "pos": [0, 0.2, 0], "color": "#d4a017"},
                            {"shape": "cone", "size": [0.1, 0.2], "pos": [0, 0.4, 0], "color": "#d4a017"},
                            {"shape": "torus", "size": [0.1, 0.03], "pos": [0.2, 0.2, 0], "color": "#b8860b"}]}]}
lx = vault.lexicon(sv)
check("a thing with a two-word name is found by its whole name, also inside a longer phrase (not as 'magic' sparkles)",
      story.thing_named("magic lamp", lx)[0] == "vault:magic-lamp" and story.thing_named("a shiny magic lamp", lx)[0] == "vault:magic-lamp")
check("a thing's colours, the most used first", vault.colours(sv["props"][0]) == ["#d4a017", "#b8860b"])

from fastapi.testclient import TestClient  # noqa: E402
from studio import db, server  # noqa: E402
db.init()
BASE = "http://127.0.0.1:8765"
client = TestClient(server.app, base_url=BASE, headers={"Origin": BASE}, client=("127.0.0.1", 5000))
check("the page gets the recipe choices", client.get("/api/studio/recipes").json()["genre"][0]["id"] == "adventure")
check("Surprise me answers with a recipe that fits", not recipes.clashes(client.get("/api/studio/recipes/surprise").json()["recipe"]))
with patch.object(server.visuals, "generate_character_avatar", return_value=None):
    made = client.post("/api/series", json={"title": "Recipe Show", "format": "kids_3d",
                                            "recipe": {**recipes.DEFAULT, "look": "real_film", "audience": "toddlers", "genre": "spooky"},
                                            "places": ["future_city", "lab", "not_a_place"], "characters": []}).json()
check("a new show keeps its recipe (made to fit) and the 3D look that goes with it",
      made["recipe"]["audience"] == "toddlers" and made["recipe"]["genre"] != "spooky" and made["look"] == "real")
check("the chosen idea's places go into the Location Vault", [l["kit"] for l in made.get("locations", [])] == ["future_city", "lab"])
upd = client.put(f"/api/series/{made['id']}", json={"recipe": {**made["recipe"], "look": "bright_toon"}}).json()
check("the Recipe dialog saves a change, and the look follows it", upd["recipe"]["look"] == "bright_toon" and upd["look"] == "toon")
memory.save_prop(made["id"], sv["props"][0])
things = client.get(f"/api/series/{made['id']}/things").json()["things"]
check("the Things page lists the show's things with their colours", things[0]["name"] == "magic lamp" and things[0]["colours"][0] == "#d4a017")
rc = client.post(f"/api/series/{made['id']}/things/magic-lamp/recolour", json={"color": "#2f7fe0", "from": "#d4a017"}).json()
check("recolour changes every part of that colour, and its preview address changes",
      rc["colours"] == ["#2f7fe0", "#b8860b"] and rc["preview"] != things[0]["preview"])
check("a wrong colour is refused", client.post(f"/api/series/{made['id']}/things/magic-lamp/recolour", json={"color": "blue"}).status_code == 400)
check("a thing can be deleted", client.delete(f"/api/series/{made['id']}/things/magic-lamp").json()["ok"]
      and client.get(f"/api/series/{made['id']}/things").json()["things"] == [])

# ---------------------------------------------------------------- pitches kept in a file: sets, switch, edit, delete
from studio import pitch_store, series as series_engine  # noqa: E402
sid2 = made["id"]
calls = {"n": 0}


def three(series_id, scenes=0, sec=0):
    calls["len"] = (scenes, sec)
    calls["n"] += 1
    return [{"id": f"p{k}", "type": "adventure", "title": f"Pitch {calls['n']}.{k}", "logline": "l", "hook": "h",
             "featured_characters": [], "places": ["lab"]} for k in range(3)]


check("opening the tab: no saved sets yet, and no AI call",
      client.get(f"/api/series/{sid2}/pitch-sets?ep=1").json()["sets"] == [] and calls["n"] == 0)
with patch.object(storyteller, "pitch_next_episodes", side_effect=three):
    r1 = client.post(f"/api/series/{sid2}/pitch-sets", json={"ep": 1}).json()
    r2 = client.post(f"/api/series/{sid2}/pitch-sets", json={"ep": 1, "target_scenes": 3, "scene_duration": 15}).json()
saved = client.get(f"/api/series/{sid2}/pitch-sets?ep=1").json()
check("each new set is one AI call and is kept beside the earlier ones (Set 1, Set 2), with the recipe it was made with",
      calls["n"] == 2 and [x["n"] for x in saved["sets"]] == [1, 2] and saved["sets"][1]["id"] == r2["new"]
      and saved["sets"][0]["pitches"][0]["title"] == "Pitch 1.0" and saved["sets"][0]["recipe"]["look"] == "bright_toon")
check("the sets are in the show's own pitches.json", (memory.SERIES_DIR / sid2 / "pitches.json").is_file())
check("a set keeps the episode length it was made for, and the pitch writer is told it",
      saved["sets"][1]["length"] == {"scenes": 3, "sec": 15} and saved["sets"][0]["length"] is None and calls["len"] == (3, 15))
ed = client.put(f"/api/series/{sid2}/pitch-sets/{r1['new']}/1", json={"ep": 1, "title": "My own title", "hook": "A new hook"}).json()
again = client.get(f"/api/series/{sid2}/pitch-sets?ep=1").json()["sets"][0]["pitches"][1]
check("an edited pitch is saved in the file", ed["title"] == "My own title" and again["title"] == "My own title"
      and again["hook"] == "A new hook" and again["edited"])
check("a set can be deleted", client.delete(f"/api/series/{sid2}/pitch-sets/{r2['new']}?ep=1").json()["ok"]
      and [x["n"] for x in client.get(f"/api/series/{sid2}/pitch-sets?ep=1").json()["sets"]] == [1])
# characters brought in while making an episode from a set: deleting the set before it is finished takes them away
with patch.object(storyteller, "pitch_next_episodes", side_effect=three):
    r3 = client.post(f"/api/series/{sid2}/pitch-sets", json={"ep": 1}).json()
for name, af in (("Newbie", {"ep": 7, "set": r3["new"]}),           # episode 7 never finished: goes
                 ("Keeper", {"ep": 8, "set": r3["new"]}),           # episode 8 finished: stays
                 ("Other", {"ep": 7, "set": "another-set"}),        # from another set: stays
                 ("Speaker", {"ep": 7, "set": r3["new"]})):         # speaks in a finished episode: stays
    memory.add_character(sid2, {"name": name, "added_for": af})
memory.add_episode(sid2, {"episode_num": 8, "status": "completed", "script": [{"lines": [{"speaker": "Speaker", "text": "hi"}]}]})
(memory.SERIES_DIR / sid2 / "characters").mkdir(parents=True, exist_ok=True)
(memory.SERIES_DIR / sid2 / "characters" / "newbie.jpg").write_bytes(b"x")
gone = client.delete(f"/api/series/{sid2}/pitch-sets/{r3['new']}?ep=1").json()
left = {c["name"] for c in memory.get_series(sid2)["characters"]}
check("deleting a set takes away the new characters it brought in for an unfinished episode, with their portrait; "
      "anyone in a finished episode, or from another set, stays",
      gone["removed_characters"] == ["Newbie"] and "Newbie" not in left and {"Keeper", "Other", "Speaker"} <= left
      and not (memory.SERIES_DIR / sid2 / "characters" / "newbie.jpg").exists())
memory.delete_episode(sid2, 8)
for name in ("Keeper", "Other", "Speaker"):
    memory.remove_character(sid2, memory._slugify(name))
src_s = Path("studio/series.py").read_text(encoding="utf-8")
check("the characters added while making are marked with the episode and the set they came from",
      src_s.count("added_for=origin") == 2 and '"added_for": origin' in src_s)
with patch.object(storyteller, "generate_episode_script", return_value={"title": "T", "scenes": []}):
    client.post(f"/api/series/{sid2}/script", json={"pitch": again, "ep": 1, "target_scenes": 3,
                                                    "pitch_ref": {"set_id": r1["new"], "idx": 1}})
check("the pitch a script is written from is remembered", pitch_store.get(sid2, 1)["chosen"]["title"] == "My own title")
dr = client.get(f"/api/series/{sid2}/draft").json()["draft"]
check("the script the AI wrote is saved at once (a reload or restart does not lose it)",
      dr and dr["script"]["title"] == "T" and dr["ep"] == 1 and (memory.SERIES_DIR / sid2 / "drafts.json").is_file())
client.put(f"/api/series/{sid2}/draft", json={"script": {"title": "T, edited", "scenes": [{"lines": []}]}, "ep": 1})
check("edits to the script under review are saved", client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["title"] == "T, edited")
# every AI answer of Script Review is kept in draft.json by the server the moment it arrives (it cost an AI call)
from studio import concepts as concepts_  # noqa: E402
one = {"lines": [{"speaker": "Raju", "text": "Look at the kite!"}]}
client.put(f"/api/series/{sid2}/draft", json={"script": {"title": "T, edited", "scenes": [one]}, "ep": 1})
acted = dict(one, setup={"things": [{"thing": "kite"}]}, lines=[{"speaker": "Raju", "text": "Look at the kite!", "do": [{"who": "Raju", "act": "point"}]}],
             mentions=[{"what": "kite", "kind": "thing"}])
with patch.object(storyteller, "write_acting", return_value=acted):
    client.post(f"/api/series/{sid2}/script/acting", json={"scene": one, "idx": 0})
kept = client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["scenes"][0]
check("a scene's acting is in draft.json as soon as the AI writes it (before the page saves anything)",
      kept["setup"]["things"][0]["thing"] == "kite" and kept["lines"][0]["do"][0]["act"] == "point" and kept["_acting"] == "done"
      and kept["mentions"][0]["what"] == "kite")
other = {"lines": [{"speaker": "Raju", "text": "Something else now"}]}
with patch.object(storyteller, "write_acting", return_value=dict(other, setup={"things": [{"thing": "ball"}]})):
    client.post(f"/api/series/{sid2}/script/acting", json={"scene": other, "idx": 0})
check("acting written for lines that were rewritten meanwhile is not put onto the new lines",
      client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["scenes"][0]["setup"]["things"][0]["thing"] == "kite")
with patch.object(storyteller, "generate_single_scene", return_value={"dialogue": "Raju: Hello", "visual_prompt": "v", "setting": "park"}):
    client.post(f"/api/series/{sid2}/generate-scene", json={"title": "T", "scenes": [one], "target_scene_num": 2,
                                                           "draft_how": "add", "draft_idx": 1})
with patch.object(storyteller, "generate_single_scene", return_value={"dialogue": "Raju: Again", "visual_prompt": "v2", "setting": "lake"}):
    client.post(f"/api/series/{sid2}/generate-scene", json={"title": "T", "scenes": [one], "target_scene_num": 1,
                                                           "draft_how": "scene", "draft_idx": 0})
with patch.object(concepts_, "suggest_scene_prompts", return_value={"prompts": [{"label": "Night", "visual_prompt": "p"}]}):
    client.post(f"/api/series/{sid2}/scenes/suggest-prompt", json={"scene": one, "idx": 0})
sc_ = client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["scenes"]
check("a scene the AI writes again, and the prompt ideas it suggests, are in draft.json at once; no scene is added "
      "after the script is written (the old add-a-scene request changes nothing)",
      len(sc_) == 1 and sc_[0]["setting"] == "lake" and sc_[0]["_prompt_ideas"][0]["label"] == "Night")
check("Script Review has no buttons that add a scene after the ending (AI Generate Next Scene, Blank Scene, Add Scene "
      "for a missing character)",
      not any(k in Path("web/index.html").read_text(encoding="utf-8")
              for k in ("ser-ai-add-scene", "ser-add-scene", "ser-ai-add-missing", "Blank Scene"))
      and 'or ✨ AI Write Scene on a scene they could join.' in Path("web/index.html").read_text(encoding="utf-8"))
client.put(f"/api/series/{sid2}/draft", json={"script": {"title": "T, edited", "scenes": [{"lines": []}]}, "ep": 1})
with patch.object(series_engine, "start_episode_production", return_value={"ok": True}):
    client.post(f"/api/series/{sid2}/episodes/1/approve", json={"script": {"title": "T, edited", "scenes": []}})
check("approving the episode clears the saved draft (the episode keeps its own copy)",
      client.get(f"/api/series/{sid2}/draft").json()["draft"] is None)
# every script written is kept beside the others; the pitches show which have scripts; one is approved, the rest stay
from studio import drafts as drafts_  # noqa: E402
with patch.object(storyteller, "generate_episode_script", side_effect=lambda *a, **k: {"title": f"Take {len(drafts_.listing(sid2)) + 1}", "scenes": [{"lines": []}]}):
    w1 = client.post(f"/api/series/{sid2}/script", json={"pitch": again, "ep": 1, "pitch_ref": {"set_id": r1["new"], "idx": 1}}).json()
    w2 = client.post(f"/api/series/{sid2}/script", json={"pitch": again, "ep": 1, "pitch_ref": {"set_id": r1["new"], "idx": 1}}).json()
    w3 = client.post(f"/api/series/{sid2}/script", json={"pitch": "my own idea", "ep": 1}).json()
lst = client.get(f"/api/series/{sid2}/draft").json()
check("writing another script never overwrites one: all three are kept, the newest is open",
      [x["title"] for x in lst["drafts"]] == ["Take 1", "Take 2", "Take 3"] and lst["draft"]["script"]["title"] == "Take 3"
      and w1["_draft_id"] != w2["_draft_id"] and lst["drafts"][0]["source"]["set_id"] == r1["new"]
      and lst["drafts"][0]["source"]["idx"] == 1 and "set_id" not in lst["drafts"][2]["source"]
      and lst["drafts"][0]["source"]["set_n"] == 1)   # (the set's number comes with it: never "Set ?")
check("each script of one suggestion is its own take (Take 1, Take 2); an own idea counts its own takes",
      lst["drafts"][1]["source"]["take"] == lst["drafts"][0]["source"]["take"] + 1 and lst["drafts"][2]["source"]["take"] >= 1)
with patch.object(storyteller, "generate_episode_script", side_effect=lambda *a, **k: {"title": "Take 4", "scenes": [{"lines": []}]}):
    w4 = client.post(f"/api/series/{sid2}/script", json={"pitch": again, "ep": 1, "rewrite_of": w2["_draft_id"],
                                                        "pitch_ref": {"set_id": r1["new"], "idx": 1}}).json()
src4 = next(x for x in drafts_.listing(sid2) if x["id"] == w4["_draft_id"])["source"]
check("Re-write Script makes the next take of the same suggestion, and says which take it rewrote",
      src4["take"] == lst["drafts"][1]["source"]["take"] + 1 and src4["rewrite_of_take"] == lst["drafts"][1]["source"]["take"]
      and src4["set_id"] == r1["new"] and src4["idx"] == 1 and not src4.get("own"))
drafts_.remove(sid2, w4["_draft_id"])
check("a take number is never given twice, even after its script is gone",
      drafts_._read(sid2)["takes"][f"{r1['new']}:1"] == src4["take"])
ps = client.get(f"/api/series/{sid2}/pitch-sets?ep=1").json()["sets"][0]["pitches"]
check("a suggestion shows how many scripts were written from it (its own colour on the page)",
      ps[1].get("scripts") == 2 and not ps[0].get("scripts"))
op = client.post(f"/api/series/{sid2}/draft/open", json={"id": w1["_draft_id"]}).json()
client.put(f"/api/series/{sid2}/draft", json={"script": dict(op["draft"]["script"], title="Take 1, edited"), "id": w1["_draft_id"], "ep": 1})
with patch.object(storyteller, "write_acting", return_value={"lines": [], "setup": {"things": [{"thing": "kite"}]}}):
    client.post(f"/api/series/{sid2}/script/acting", json={"scene": {"lines": []}, "idx": 0, "draft_id": w2["_draft_id"]})
check("another script opens with its own edits; an AI answer goes into the script it was asked for, not the open one",
      client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["title"] == "Take 1, edited"
      and drafts_.get(sid2, w2["_draft_id"])["script"]["scenes"][0]["setup"]["things"][0]["thing"] == "kite"
      and "setup" not in drafts_.get(sid2, w1["_draft_id"])["script"]["scenes"][0])
with patch.object(series_engine, "start_episode_production", return_value={"ok": True}):
    client.post(f"/api/series/{sid2}/episodes/1/approve", json={"script": drafts_.get(sid2, w1["_draft_id"])["script"]})
check("approving one script removes only that one; the others stay kept",
      [x["script"]["title"] for x in drafts_._read(sid2)["items"]][-2:] == ["Take 2", "Take 3"])
pitch_store.choose(sid2, 1, again, r1["new"], 1)   # (episode 1 comes from Set 1 · Option 2)
ep1d = memory.SERIES_DIR / sid2 / "episodes" / "ep_001"
ep1d.mkdir(parents=True, exist_ok=True)
(ep1d / "script.json").write_text("{}", encoding="utf-8")   # (episode 1 is being made from Set 1 · Option 2)
check("once an episode is made from a suggestion, its other takes are no longer shown (kept in the file); other ideas stay",
      [x["title"] for x in drafts_.listing(sid2)] == ["Take 3"]
      and "Take 2" in [x["script"]["title"] for x in drafts_._read(sid2)["items"]])
(ep1d / "script.json").unlink()
d3 = client.delete(f"/api/series/{sid2}/draft?id={w3['_draft_id']}").json()
check("a kept script can be deleted by hand", d3["ok"] and [x["title"] for x in d3["drafts"]] == ["Take 2"])
client.delete(f"/api/series/{sid2}/draft?id={w2['_draft_id']}")
(memory.SERIES_DIR / sid2 / "draft.json").write_text(json.dumps({"ep": 3, "script": {"title": "Old single draft", "scenes": []}}), encoding="utf-8")
check("the single draft of the first version becomes the first kept script (draft.json kept as draft.json.old)",
      [x["title"] for x in drafts_.listing(sid2)] == ["Old single draft"] and (memory.SERIES_DIR / sid2 / "draft.json.old").is_file()
      and not (memory.SERIES_DIR / sid2 / "draft.json").is_file())
drafts_.remove(sid2)
# the acting of a kept script is written on the server: counts per script, 3 tries, retry, and the page never undoes it
import time as _t  # noqa: E402
from studio import acting_jobs  # noqa: E402
acting_jobs.PAUSE = 0.05
two = {"title": "Two scenes", "cast": ["Raju"], "scenes": [
    {"visual_prompt": "v", "lines": [{"speaker": "Raju", "text": "One"}]},
    {"visual_prompt": "", "lines": [{"speaker": "Raju", "text": "Two"}]}]}
kept = drafts_.new(sid2, two, 1)
calls_a = {"n": 0}


def acting_answer(sid_, sc):
    calls_a["n"] += 1
    if sc["lines"][0]["text"] == "Two":
        return {"error": "it took too long"}
    return dict(sc, setup={"things": [{"thing": "ball"}]})


def wait_jobs(did):
    for _ in range(200):
        if not acting_jobs.busy(sid2, did):
            return
        _t.sleep(0.05)


with patch.object(storyteller, "write_acting", side_effect=acting_answer):
    acting_jobs.add(sid2, kept["id"])
    wait_jobs(kept["id"])
h = next(x for x in drafts_.listing(sid2) if x["id"] == kept["id"])["health"]
check("the acting is written on the server: one scene done, one failed after its 3 tries, with the reason, counted on its card",
      h["acting_ok"] == 1 and h["acting_failed"] == 1 and calls_a["n"] == 1 + 3 and "too long" in h["failed_why"]["2"]
      and h["prompts_ok"] == 1 and not h["ready"] and h["todo"]["acting_failed"] == [2] and h["todo"]["no_prompt"] == [2])
page_copy = drafts_.get(sid2, kept["id"])["script"]
page_copy = json.loads(json.dumps(page_copy))
for sc in page_copy["scenes"]:
    for k in ("setup", "_acting", "_act_error"):
        sc.pop(k, None)
page_copy["scenes"][1]["visual_prompt"] = "a night bazaar"
drafts_.save(sid2, page_copy, did=kept["id"])
sv = drafts_.get(sid2, kept["id"])["script"]["scenes"]
check("the page's older copy, saved over it, keeps the acting the server wrote (and the page's own edits)",
      sv[0]["setup"]["things"][0]["thing"] == "ball" and sv[1]["_acting"] == "failed" and sv[1]["visual_prompt"] == "a night bazaar")
with patch.object(storyteller, "write_acting", side_effect=lambda sid_, sc: dict(sc, setup={"things": [{"thing": "kite"}]})):
    client.post(f"/api/series/{sid2}/draft/acting", json={"id": kept["id"]})
    wait_jobs(kept["id"])
st_ = client.get(f"/api/series/{sid2}/draft/state?id={kept['id']}").json()
h2 = next(x for x in st_["drafts"] if x["id"] == kept["id"])["health"]
check("retrying from the card writes the failed scene again; with everything there the script is ready to make",
      h2["acting_ok"] == 2 and h2["acting_failed"] == 0 and h2["ready"] and st_["scenes"][1]["_acting"] == "done")
drafts_.remove(sid2, kept["id"])
pitch_store.choose(sid2, 1, again, r1["new"], 1)   # (as it was before these checks)
check("written but not approved yet: the pitch is not marked in production",
      "making_ep" not in pitch_store.get(sid2, 1)["sets"][0]["pitches"][1])
epdir = memory.SERIES_DIR / sid2 / "episodes" / "ep_001"
epdir.mkdir(parents=True, exist_ok=True)
(epdir / "script.json").write_text("{}", encoding="utf-8")   # approved: production keeps the script in the episode folder
check("approved and being made (or stopped part-way): its pitch shows In production, its set green",
      pitch_store.get(sid2, 1)["sets"][0]["pitches"][1].get("making_ep") == 1
      and "making_ep" not in pitch_store.get(sid2, 1)["sets"][0]["pitches"][0])
kept = series_engine._kept_pitch(sid2, 1)
left = pitch_store.get(sid2, 2)
check("when the episode is made its pitch is kept with it, marked in its set (green), and every set stays for later",
      kept["title"] == "My own title" and [x["n"] for x in left["sets"]] == [1]
      and left["sets"][0]["pitches"][1]["made_ep"] == 1 and "made_ep" not in left["sets"][0]["pitches"][0]
      and pitch_store.get(sid2, 1)["chosen"] is None)
old = memory.SERIES_DIR / sid2 / "pitches.json"
old.write_text(json.dumps({"episodes": {"3": {"sets": [{"id": "a", "n": 1, "pitches": [{"title": "Old"}]}],
                                              "chosen": {"title": "Old"}}}}), encoding="utf-8")
conv = pitch_store.get(sid2, 3)
check("a pitch file from before (sets per episode) is read as the show's sets",
      conv["sets"][0]["pitches"][0]["title"] == "Old" and conv["sets"][0]["for_ep"] == 3 and conv["chosen"]["title"] == "Old")
show = client.put(f"/api/series/{sid2}", json={"title": "Renamed Show", "genre": "Space Comedy", "aspect_ratio": "9:16",
                                               "continuity": "standalone", "default_language": "en"}).json()
check("the show's title, genre words, aspect, continuity and language can be changed after it is made",
      show["title"] == "Renamed Show" and show["genre"] == "Space Comedy" and show["aspect_ratio"] == "9:16"
      and show["continuity"] == "standalone" and show["default_language"] == "en")
page = Path("web/index.html").read_text(encoding="utf-8")
kits_part = page[page.index("const SER_KITS = ["):page.index("].map", page.index("const SER_KITS = ["))]
check("the series page's place picker offers all the studio's places",
      set(re.findall(r'\["([a-z_0-9]+)", "', kits_part)) == set(_sets.KITS))
# the next episode number: an episode being made by hand, or stopped part-way, keeps its number
from studio import episode_queue  # noqa: E402
before_n = episode_queue.next_episode_number(sid2)
ep9 = memory.SERIES_DIR / sid2 / "episodes" / "ep_009"
ep9.mkdir(parents=True, exist_ok=True)
(ep9 / "script.json").write_text("{}", encoding="utf-8")
check("an episode started (being made, or stopped part-way) keeps its number: the next approval gets a new one",
      episode_queue.next_episode_number(sid2) == max(before_n, 10))
nfo = client.get(f"/api/series/{sid2}/draft").json()
check("the kept-scripts list knows the next episode number (a script written for an earlier one is marked)",
      nfo["next_ep"] == max(before_n, 10) and nfo["continuity"] in ("arc", "standalone")
      and "function serDraftOutdated" in page and "for Ep ${x.ep}" in page)
import shutil  # noqa: E402
shutil.rmtree(ep9)

# ---------------------------------------------------------------- Initial Places in the New Show form (stage 1)
jungle = {"genre": "adventure", "worlds": ["village_jungle"], "flavour": "funny", "audience": "kids", "look": "bright_toon", "telling": "dialogue"}
plain = concepts.suggest_start_places("kids_3d", "IN", "hi", recipe=jungle, count=4)
pool = recipes.place_pool(recipes.clean(jungle))
check("with no AI, Suggest places picks 4 places from the recipe's World",
      plain["source"] == "builtin" and len(plain["places"]) == 4 and all(p["kit"] in pool for p in plain["places"]))
again = concepts.suggest_start_places("kids_3d", "IN", "hi", recipe=jungle, count=4,
                                      have=[p["name"] for p in plain["places"]])
check("places already in the box are not suggested again",
      not {p["name"] for p in plain["places"]} & {p["name"] for p in again["places"]})
place_prompts = []
place_answer = [[{"name": "मीरा का घर", "kind": "गाँव का घर", "kit": "village", "about": "a small mud house"},
            {"name": "Old (Banyan), Tree", "kind": "jungle clearing", "kit": "not_a_kit"},
            {"name": "मीरा का घर", "kind": "dup", "kit": "village"},
            {"name": "Sunday Market", "kind": "", "kit": "bazaar"}]]


def places_ai(m, prompt, *a, **k):
    place_prompts.append(prompt)
    return place_answer.pop(0) if place_answer else []


with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(concepts.usage, "studio_call", side_effect=places_ai):
    got = client.post("/api/series/start-places", json={"format": "kids_3d", "market": "IN", "lang": "hi",
                                                          "title": "Meera Ki Duniya", "cast": "Meera (Young Girl)",
                                                          "recipe": jungle, "have": ["Pond"]}).json()
pp = place_prompts[0]
check("the AI is told the World's set kits, the cast, the market, Hindi names and the places already in the box",
      "village" in pp and "Meera (Young Girl)" in pp and "India" in pp and "Devanagari" in pp and "pond" in pp)
names = [p["name"] for p in got["places"]]
check("AI places are cleaned: no brackets or commas in names, no repeats, every kit one the studio builds",
      got["source"] == "ai" and names == ["मीरा का घर", "Old Banyan Tree", "Sunday Market"]
      and all(p["kit"] in recipes.KIT_NAMES for p in got["places"]) and got["places"][2]["kind"] == "Bazaar")
check("the New Show form has the Initial Places box and its Suggest button, written like the cast",
      'id="modal_ser_places"' in page and 'data-act="ser-ai-places"' in page and "/api/series/start-places" in page
      and "function serRememberPlaces" in page and "S.serPlaceDetails = {};" in page)

# ---------------------------------------------------------------- stage 2: an idea's named home places fill the box
fmt3d = formats.get("kids_3d")
one = concepts._clean({"title": "Meera Ki Duniya", "character_seed": [{"name": "Meera", "species": "Girl"}],
                       "world": "village_jungle", "places": ["village", "jungle", "river"],
                       "home_places": [{"name": "मीरा का (घर)", "kind": "गाँव का घर", "kit": "village"},
                                       {"name": "Old Banyan Tree", "kind": "jungle clearing", "kit": "made_up"},
                                       {"name": "मीरा का घर", "kind": "dup", "kit": "village"}, "not a place"]},
                      fmt3d, "hi", recipes.clean(jungle))
check("an AI idea keeps its named home places, cleaned: no brackets, no repeats, every one on a set the studio builds",
      [p["name"] for p in one["home_places"]] == ["मीरा का घर", "Old Banyan Tree"]
      and one["home_places"][0]["kind"] == "गाँव का घर" and all(p["kit"] in recipes.KIT_NAMES for p in one["home_places"]))
bare = concepts._clean({"title": "X", "character_seed": [], "world": "space", "places": ["space", "planet"]}, fmt3d, "en")
check("an idea without named places still fills the box, from its own set kits",
      [p["kit"] for p in bare["home_places"]] == ["space", "planet"] and bare["home_places"][0]["name"] == recipes.KIT_NAMES["space"])
built = concepts.suggest("kids_3d", "IN", "hi", count=4, recipe=recipes.DEFAULT)["concepts"]
check("built-in ideas (no AI) carry home places too", built and all(i["home_places"] for i in built))
check("the AI is asked for each idea's named home places (name, kind, set kit)",
      "home_places" in json.dumps(concepts.CONCEPT_SCHEMA) and '"home_places": the 3-5 places this show keeps coming back to' in Path("studio/concepts.py").read_text(encoding="utf-8"))
check("Use This Blueprint fills the Initial Places box and the idea card shows the named places",
      "serFillPlaces(t.home_places)" in page and 'value = serPlacesText(list)' in page
      and "t.home_places?.length ? t.home_places.map(" in page)
check("the character window's Save & close saves a changed name or voice that was not saved with its own button",
      'data-act="ser-char-done"' in page and 'a === "ser-char-done"' in page and "function charEditChanges" in page
      and 'base + "/rename"' in page and 'base + "/voice"' in page)

# a renamed character in a Hindi show: an empty Hindi box means PeakCut spells the NEW name (never keeps the old one)
hs = memory.create_series("Hindi Rename Show", genre="g", default_language="hi",
                          characters=[{"id": "danny", "name": "Danny", "name_hi": "डैनी"}])
r1 = client.post(f"/api/series/{hs['id']}/characters/danny/rename", json={"name": "Raju", "name_hi": ""}).json()
check("renamed with the Hindi box empty: the new name is spelled in Hindi letters, the old spelling is gone",
      r1["name"] == "Raju" and r1["name_hi"] == "राजू" and "Danny" in r1["aka"])
r2 = client.post(f"/api/series/{hs['id']}/characters/danny/rename", json={"name": "Bholu", "name_hi": "भोलू"}).json()
check("a Hindi spelling the owner types is kept as typed", r2["name_hi"] == "भोलू")
r3 = client.post(f"/api/series/{hs['id']}/characters/danny/rename", json={"name": "Kallu Bhai", "name_hi": ""}).json()
check("without an AI the rules spell it (names they know, and words like bhai)", r3["name_hi"] == "कल्लू भाई")
check("the character window clears an untouched Hindi spelling when the name changes, so the new name is spelled",
      "hiBox.dataset.typed" in page and "PeakCut spells the new name in Hindi letters when you save" in page)
# ---------------------------------------------------------------- stage 3: Build series from your idea fills the places
brief_places = {**brief_answer, "places": [
    {"name": "Raju ka (Ghar)", "kind": "gully home", "kit": "city", "about": "A small  blue house."},
    {"name": "Station Ground", "kind": "cricket ground", "kit": "made_up", "about": "Dusty pitch."},
    {"name": "raju ka ghar", "kind": "dup", "kit": "city"}, "not a place"]}
brief_prompts = []
def brief_ai(m, prompt, *a, **k):
    brief_prompts.append(prompt)
    return brief_places
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]),         patch.object(concepts.usage, "studio_call", side_effect=brief_ai):
    fp = concepts.series_from_brief("Raju plays cricket near his house and the station ground")
pool3 = recipes.place_pool(fp["recipe"])
check("Build series from your idea reads the places it names: cleaned, no repeats, each on a set of the show's World",
      [p["name"] for p in fp["places"]] == ["Raju ka Ghar", "Station Ground"]
      and all(p["kit"] in pool3 for p in fp["places"]) and fp["places"][0]["kind"] == "gully home"
      and fp["places"][0]["about"] == "A small blue house.")
check("the AI is asked for every location the idea names (and a few that fit when it names none)",
      "places" in concepts.BRIEF_SCHEMA["properties"] and "EVERY location their idea" in brief_prompts[0]
      and "if it names none, 3-4 that fit" in brief_prompts[0])
check("an idea read without any places leaves the box alone (no made-up generic names)", fb["places"] == [])
check("Build series from this puts the places in the Initial Places box and the steps say so",
      "serFillPlaces(r.places)" in page and "cast and locations (Initial Places)" in page)
check("each place's details show under the box; the own-idea box folds when the form is filled; the rest of the "
      "window waits while the idea is read (Cancel still closes it)",
      'id="ser_place_details"' in page and "function serShowPlaceDetails" in page and "S.serBriefFolded = true" in page
      and "S.serBrief && !S.serBriefFolded" in page and 'x.dataset.act !== "dlg-close"' in page and "nsm-reading" in page)
check("the AI must give the places of your idea", "places" in concepts.BRIEF_SCHEMA["required"])

# every AI Studio call: a stuck or broken answer, or a too-slow one, is asked again once; every wait is at least 90 s;
# every Gemini answer is capped (a stuck answer stops instead of running for minutes)
from studio import usage as usage_mod
tries = []
def flaky_call(model, prompt, schema, **k):
    tries.append(k)
    if len(tries) == 1:
        raise ai.Unreadable("The AI's answer could not be read.", 10, 20)
    return brief_places, 10, 20
with patch.object(usage_mod.ai, "call", side_effect=flaky_call):
    out1 = usage_mod.studio_call("m", "p", {}, "Studio: test", None, timeout=30)
check("a broken answer is asked again once, and a 30 s wait becomes 90 s",
      len(tries) == 2 and out1[0]["title"] == "Gully Kings" and tries[0]["timeout"] == 90)
tries.clear()
def slow_call(model, prompt, schema, **k):
    tries.append(k)
    if len(tries) == 1:
        raise TimeoutError("The read operation timed out")
    return {"ok": 1}, 1, 1
with patch.object(usage_mod.ai, "call", side_effect=slow_call):
    out2 = usage_mod.studio_call("m", "p", {}, "Studio: test", None, timeout=300)
check("a too-slow answer is asked again once; a longer wait is kept", len(tries) == 2 and tries[0]["timeout"] == 300)
tries.clear()
def always_broken(model, prompt, schema, **k):
    tries.append(k)
    raise ai.Unreadable("The AI's answer could not be read.")
try:
    with patch.object(usage_mod.ai, "call", side_effect=always_broken):
        usage_mod.studio_call("m", "p", {}, "Studio: test", None, retry=False)
except ai.Unreadable:
    pass
check("a caller that asks again itself (retry=False) is asked only once", len(tries) == 1 and "retry" not in tries[0])
check("the script loop asks again itself; Build series from your idea caps its answer lower",
      "retry=False)" in Path("studio/storyteller.py").read_text(encoding="utf-8")
      and "timeout=120, temperature=0.4, max_out=12000" in Path("studio/concepts.py").read_text(encoding="utf-8"))
sentg = {}
class _R:
    status_code = 200
    text = ""
    def json(self):
        return {"candidates": [{"content": {"parts": [{"text": '{"a": 1}'}]}}], "usageMetadata": {}}
def fake_post(url, json=None, **k):
    sentg.update(json["generationConfig"])
    return _R()
with patch.object(ai.httpx, "post", side_effect=fake_post), patch.object(ai, "key", return_value="x"):
    ai._gemini("gemini-x", "p", {"type": "OBJECT"})
check("every Gemini answer is capped (32,768 tokens unless the call asks for less)", sentg.get("maxOutputTokens") == 32768)
check("a slow answer says it took too long, not to check the internet",
      "took too long" in ai.explain(TimeoutError("The read operation timed out")))

# the 3D look read from words: parts of a word never count ("pigtails" is not a pig, "9 year old" is not old,
# a "walking stick" is not a king), and a creature takes the colours its description names
from studio.anim3d import characters as ch3
g1 = ch3.design_for({"name": "Gullu", "species": "9 Year Old Boy", "visual_anchor": "young boy, yellow kurta, blue half pants"})
g2 = ch3.design_for({"name": "Chinki", "species": "8 Year Old Girl", "visual_anchor": "young girl, green frock, two pigtails with red ribbons, large round glasses"})
g3 = ch3.design_for({"name": "Dadi", "species": "Old Grandmother", "visual_anchor": "old woman, white saree, holding a walking stick"})
g4 = ch3.design_for({"name": "Pankhu", "species": "Magical Talking Kite", "visual_anchor": "flying kite, orange and purple body",
                     "toon": {"type": "critter", "eyes": "big"}})
check("a 9 year old boy is a child (not an old man with glasses)", g1["type"] == "human" and g1["age"] == "child" and not g1.get("glasses"))
check("a girl with pigtails is a girl (not a pig)", g2["type"] == "human" and g2["gender"] == "f" and g2.get("glasses"))
check("a grandmother with a walking stick has no crown", g3["age"] == "old" and g3.get("hat") != "crown")
check("a creature's body takes the named colours (orange, purple), not plain white",
      g4["type"] == "critter" and g4["body"] == ch3._colors("orange")[0] and g4["accent"] == ch3._colors("purple")[0])
check("real pigs, piglets, kings and 70-year-olds are still read",
      ch3.design_for({"name": "P", "species": "piglet"})["type"] == "animal"
      and ch3.design_for({"name": "K", "species": "king"}).get("hat") == "crown"
      and ch3.design_for({"name": "N", "species": "woman, 70 years old"})["age"] == "old")
check("a show made in 3D never gets a flat AI-drawn picture for a character; the 3D render is tried twice",
      "if not is_3d else []" in Path("studio/visuals.py").read_text(encoding="utf-8")
      and "for attempt in range(2):" in Path("studio/visuals.py").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- stage 4: Create saves the Initial Places as Locations
from studio.anim3d import sets as sets3
made = client.post("/api/series", json={
    "title": "Places Show", "genre": "g", "default_language": "hi", "format": "village_heroes", "characters": [],
    "recipe": {**recipes.DEFAULT, "worlds": ["village_jungle"]}, "places": ["village", "jungle"],
    "home_places": [{"name": "गुल्लू का घर", "kind": "मिट्टी का घर", "kit": "village", "about": "Small mud house with a tulsi plant."},
                    {"name": "Old Banyan Tree", "kind": "jungle clearing", "kit": "", "about": ""},
                    {"name": "old banyan tree", "kind": "dup"}, {"name": "  "}, "not a place"]}).json()
locs = memory.get_series(made["id"]).get("locations") or []
check("Create saves the Initial Places into the show's Locations (no repeats, no blanks), not the plain set names",
      [l["name"] for l in locs] == ["गुल्लू का घर", "Old Banyan Tree"])
check("each saved place is on a 3D set; a place typed by hand gets the set its name and kind point to",
      locs[0]["kit"] == "village" and locs[1]["kit"] in sets3.KITS and all(l.get("edited") for l in locs))
check("each saved place keeps what it is like (the AI's details, else its kind)",
      locs[0]["description"] == "Small mud house with a tulsi plant." and locs[1]["description"] == "Old Banyan Tree: jungle clearing")
plain = client.post("/api/series", json={"title": "Kit Show", "genre": "g", "characters": [], "places": ["village"]}).json()
check("without Initial Places a picked idea's sets are kept as before",
      [l["kit"] for l in memory.get_series(plain["id"]).get("locations") or []] == ["village"])
check("the New Show form sends the Initial Places with their details when you press Create",
      "home_places: serPlacesForCreate()" in page and "function serPlacesForCreate" in page)

# after Create, each starting place is designed in the background from what it is like, then photographed
import threading as _th
from studio.anim3d import places as places3
designed, pictured = [], []
def fake_design(sid, name, about="", lang="en"):
    designed.append((name, about, lang, sid))
    return memory.save_location_design(sid, name, {"base": "village", "items": [{"thing": "tulsi plant", "count": 1,
                                                    "where": "left", "size": 1.0, "model": "x"}], "words": [name.lower()]})
with patch.object(places3, "design", side_effect=fake_design), \
        patch.object(server, "_ask_picture", side_effect=lambda sid, lid, loc, out: pictured.append((sid, out.name))):
    made2 = client.post("/api/series", json={"title": "Designed Places", "genre": "g", "default_language": "hi",
                                             "characters": [], "home_places": [
                                                 {"name": "गुल्लू का घर", "kind": "घर", "kit": "village", "about": "Mud house with a tulsi plant."}]}).json()
    for t in [t for t in _th.enumerate() if t.name == "start-places"]:
        t.join(20)
loc2 = (memory.get_series(made2["id"]).get("locations") or [{}])[0]
# (only this show's: an earlier test's show may still be designing its places in the background)
designed = [d for d in designed if d[3] == made2["id"]]
pictured = [n for sid_, n in pictured if sid_ == made2["id"]]
check("after Create each starting place is designed from what it is like (in the show's language), keeping its set",
      designed and designed[0][0] == "गुल्लू का घर" and "Mud house with a tulsi plant." in designed[0][1]
      and "village set" in designed[0][1] and designed[0][2] == "hi"
      and loc2.get("design", {}).get("items") and loc2["kit"] == "village")
check("then its picture is made, named with its design so the old plain picture is replaced",
      pictured and pictured[0].endswith("_d1.jpg") and server._location_image_path(made2["id"], loc2).name == pictured[0])
check("Create says how many places were saved, and the page asks for a fresh picture once a place is designed",
      "📍 ${nPlaces} places" in page and "_d${(l.design?.items || []).length}" in page)

# ---------------------------------------------------------------- stage 5: scripts use the saved places
s5 = memory.get_series(made2["id"])
check("a place written a little differently, or by a word its design keeps, is the same saved place",
      memory.find_location(s5, "गुल्लू का घर")["id"] == loc2["id"]
      and memory.find_location({"locations": [{"id": "x", "name": "Old Banyan Tree"}]}, "the old banyan tree (evening)")["id"] == "x"
      and memory.find_location({"locations": [{"id": "y", "name": "गुल्लू का घर", "design": {"words": ["gullu's house"]}}]}, "Gullu's House")["id"] == "y"
      and memory.find_location({"locations": [{"id": "z", "name": "Old Banyan Tree"}]}, "Banyan Market") is None)
ctx5 = memory.get_continuity_context(made2["id"])
rule5 = storyteller._places_rule(ctx5)
check("pitches and scripts get each saved place with what it is like and what stands there",
      ctx5["places"][0]["things"] == ["tulsi plant"] and "- गुल्लू का घर: Mud house with a tulsi plant." in rule5
      and "what stands there: tulsi plant" in rule5)
check("scripts are asked to keep most scenes in the show's places and use at most 2 new ones",
      "at least 3 in 4" in rule5 and "at most 2 NEW places" in rule5 and "use its exact name" in rule5)
check("a show without places gets no places text", storyteller._places_rule({"locations": []}) == "")
check("Script Review marks each scene's place: one of the show's saved places, or a new one",
      "function serPlaceBadge" in page and "${serPlaceBadge(sn)}" in page and "🆕 New place" in page)

check("every script scene must say its place (set with place, kit and location_name), so saved places are found",
      "set" in storyteller.SCRIPT_SCHEMA["properties"]["scenes"]["items"]["required"]
      and storyteller.SCRIPT_SCHEMA["properties"]["scenes"]["items"]["properties"]["set"]["required"] == ["place", "kit", "location_name"])

check("a design's single words (things seen there, like 'boat') don't pull another place in; its longer names do",
      memory.find_location({"locations": [{"id": "g", "name": "नदी का घाट", "design": {"words": ["boat", "stairs", "river ghat"]}}]}, "boat") is None
      and memory.find_location({"locations": [{"id": "g", "name": "नदी का घाट", "design": {"words": ["boat", "river ghat"]}}]}, "the river ghat")["id"] == "g"
      and "serLoosePlace(w).split(\" \").length >= 2" in page)
check("a scene written on its own must name its place too",
      "set" in storyteller.SINGLE_SCENE_SCHEMA["required"] and "5. PLACE ('set')" in Path("studio/storyteller.py").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- stage 7: the prompt to copy into another AI
from studio import config as cfg7
bp_in, bp_jp = concepts.brief_prompt("IN"), concepts.brief_prompt("JP")
check("India gets the Hindi prompt, other markets the English one, every choice list filled with PeakCut's own names",
      bp_in["lang"] == "hi" and "भारत" in bp_in["text"] and "मेरा आइडिया" in bp_in["text"]
      and bp_jp["lang"] == "en" and "for Japan" in bp_jp["text"]
      and all("{{" not in b["text"] and "village_heroes" in b["text"] and "bright_toon" in b["text"]
              and "village_jungle" in b["text"] for b in (bp_in, bp_jp)))
check("the prompt first has the AI suggest 5 series ideas with titles (your own idea optional), then the plan for the one picked",
      all("STEP 1" in b["text"] and "STEP 2" in b["text"] and "5" in b["text"] for b in (bp_in, bp_jp))
      and "My idea (optional)" in bp_jp["text"] and "SERIES TITLE" in bp_jp["text"] and "ज़रूरी नहीं" in bp_in["text"]
      and "It suggests 5 series ideas with titles" in page)
check("the prompt asks for the places (name, kind, what stands there) and Episode 1 set in them",
      "PLACES" in bp_jp["text"] and "What kind of place" in bp_jp["text"] and "What stands there" in bp_jp["text"]
      and "use the PLACES above" in bp_jp["text"] and "What kind of place" in bp_in["text"])
own7 = cfg7.DATA_DIR / "prompts" / "series_brief.en.txt"
own7.parent.mkdir(parents=True, exist_ok=True)
own7.write_text("My own prompt for {{MARKET}}: formats {{FORMATS}}", encoding="utf-8")
mine = concepts.brief_prompt("US")
own7.unlink()
check("a prompt file in the data folder is used instead of PeakCut's, with its choice lists filled too",
      mine["text"].startswith("My own prompt for the United States") and "kids_3d" in mine["text"] and mine["file"].startswith("your own")
      and concepts.brief_prompt("US")["file"] == "PeakCut's")
r7 = client.get("/api/series/brief-prompt?market=IN")
check("the page gets the prompt for the market picked", r7.status_code == 200 and r7.json()["lang"] == "hi")
r7e = client.get("/api/series/brief-prompt?market=IN&lang=en").json()
check("India can also copy the English prompt (still for India); other markets get English",
      r7e["lang"] == "en" and "for India" in r7e["text"] and concepts.brief_prompt("US", "hi")["lang"] == "hi"
      and '[["hi", "हिंदी"], ["en", "English"]]' in page and "&lang=" in page)
check("the Copy AI prompt button sits bottom-left of Start from your own idea, beside Build, with its instruction",
      'data-act="ser-copy-brief-prompt"' in page and "${COPY_ICON} Copy AI prompt" in page
      and page.index('data-act="ser-copy-brief-prompt"') < page.index('data-act="ser-from-brief"')
      and "No story written yet? Copy this prompt" in page and 'a === "ser-copy-brief-prompt"' in page)

# ---------------------------------------------------------------- your own planned episodes are kept with the show
plan_answer = {**brief_answer, "later_episodes": [{"title": "Ep2", "premise": "The kite meets a crow."},
                                                  {"title": "", "premise": ""}, "x", {"title": "Ep3", "premise": "Diwali night."}]}
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(concepts.usage, "studio_call", side_effect=lambda *a, **k: plan_answer):
    fpl = concepts.series_from_brief("a plan with later episodes")
check("Build series from this keeps the plan's later episodes too (empty ones dropped), and never invents them",
      [x["title"] for x in fpl["later_episodes"]] == ["Ep2", "Ep3"] and "Never invent them" in json.dumps(concepts.BRIEF_SCHEMA) + Path("studio/concepts.py").read_text(encoding="utf-8")
      and fb.get("later_episodes") == [])
mp = client.post("/api/series", json={"title": "Planned Show", "genre": "g", "characters": [], "planned_episodes": [
    {"num": 1, "title": "Ep1", "premise": "Gullu finds a kite."}, {"num": 2, "title": "Ep2", "premise": "A crow."},
    {"num": 2, "title": "dup", "premise": "later wins"}, {"num": 0, "premise": "bad"}, {"num": 3}]}).json()
pl = memory.get_series(mp["id"])["planned_episodes"]
check("Create keeps Episode 1 and the later planned episodes with the show (one per episode, in order)",
      [(x["num"], x["title"]) for x in pl] == [(1, "Ep1"), (2, "dup")])
r_keep = client.post(f"/api/series/{mp['id']}/planned-episodes", json={"num": 1, "premise": "My own edited idea"}).json()
check("an idea typed in the AI Pitches box is kept with the show (it replaces that episode's plan)",
      [x["premise"] for x in r_keep["planned_episodes"] if x["num"] == 1] == ["My own edited idea"]
      and len(r_keep["planned_episodes"]) == 2)
r_del = client.post(f"/api/series/{mp['id']}/planned-episodes", json={"num": 2, "premise": ""}).json()
check("emptying the idea removes only that episode's plan; a bad episode number is refused",
      [x["num"] for x in r_del["planned_episodes"]] == [1]
      and client.post(f"/api/series/{mp['id']}/planned-episodes", json={"num": 0, "premise": "x"}).status_code == 400)
check("AI Pitches shows your planned story first (Write this script), the AI pitches stay as a second choice, "
      "and the idea box holds your story and is kept when you leave it or write",
      "📝 From your plan · Story" in page and "✍️ Write this script" in page and "✨ Get AI pitches instead" in page
      and "${esc(planLocked ? planText : S.serSeedIdea || planText)}" in page and "serKeepIdea(promptText, true)" in page
      and "planned_episodes: S.serBriefResult ?" in page)

check("the AI Pitches tab lists your whole episode plan (made, next, later): add, change or remove a coming one "
      "in a pinned pop-up; removing is red and asks first",
      "function serPlanPanelHtml" in page and "${serPlanPanelHtml(s, epCount)}" in page and "📚 Story plan" in page
      and "➕ Add a story" in page and 'a === "ser-plan-save"' in page and 'a === "ser-plan-del"' in page
      and 'button[data-act="ser-plan-del"]' in page and 'class="dlg dlg-pinned" id="sp_dlg"' in page
      and "Pick the story number first" in page)

check("your own ideas (the episode plan, then the idea box holding this episode's planned story) sit below the AI "
      "pitches, and there is only one Write button for the idea box (no second card repeating it)",
      page.index("minmax(280px, 1fr));gap:16px;margin-bottom:32px") < page.index("${serPlanPanelHtml(s, epCount)}")
      < page.index("Or Enter Your Custom Seed Idea") < page.index("📝 From your plan · Story ${plan.num} → Episode ${nextEp}")
      < page.index('id="ser_custom_prompt"') and page.count('data-act="ser-custom-script"') == 1
      and '<div class="card ser-plan-card">' not in page)

# ---- growing the plan: short idea -> whole story (a free AI's pasted answer or PeakCut's AI), older shows' plans
from studio import episode_plan  # noqa: E402
cp = memory.clean_plan([{"num": 2, "title": "a", "premise": "one line"}, {"num": 3, "title": "b", "premise": "x" * 320},
                        {"num": 4, "premise": "short but whole", "full": True, "used": 1}])
check("each planned idea is marked short or full (old plans: a long story counts as full) and used or not",
      [(p["num"], p["full"], p["used"]) for p in cp] == [(2, False, False), (3, True, False), (4, True, True)])
gp = client.post("/api/series", json={"title": "Grow Show", "genre": "g", "default_language": "en",
                                      "characters": [{"name": "Gullu", "species": "boy", "personality": "curious",
                                                      "visual_anchor": "red cap, blue shorts"}],
                                      "brief": "SERIES TITLE: Grow Show. EPISODE 1: Gullu's kite. LATER EPISODES: 2 crow; 3 rain",
                                      "planned_episodes": [{"num": 1, "title": "Kite", "premise": "Gullu flies a kite.", "full": True},
                                                           {"num": 2, "title": "Crow", "premise": "A crow takes the string.", "full": False},
                                                           {"num": 4, "title": "Fair", "premise": "The village fair.", "full": False}]}).json()
gsid = gp["id"]
gs = memory.get_series(gsid)
gs["episodes"] = [{"episode_num": 1, "title": "Kite", "summary": "Gullu's kite flew to the old banyan tree.", "unresolved_hook": "a crow watched"}]
memory._save_json(memory.SERIES_DIR / gsid / "series.json", gs)
check("Create keeps Episode 1 as a full story and the later one-line ideas as short ideas",
      [(p["num"], p["full"]) for p in memory.get_series(gsid)["planned_episodes"]] == [(1, True), (2, False), (4, False)]
      and "full: true }" in page and "full: false }" in page)
pr = client.get(f"/api/series/{gsid}/planned-episodes/prompt", params={"num": 3, "idea": "a rainy day"}).json()
check("📋 Copy AI prompt: the episode's number and idea, and the whole show (characters with looks, the episodes made "
      "with what was left open, the plan before and after) for a free AI",
      pr["lang"] == "en" and "Write Episode 3" in pr["text"] and "a rainy day" in pr["text"] and "red cap, blue shorts" in pr["text"]
      and "Episode 1: Kite" in pr["text"] and "a crow watched" in pr["text"] and "PLANNED BEFORE EPISODE 3" in pr["text"]
      and "Episode 2: Crow" in pr["text"] and "PLANNED AFTER EPISODE 3" in pr["text"] and "Episode 4: Fair" in pr["text"]
      and "for Episode 4" in pr["text"] and "{{" not in pr["text"]
      and "(empty)" in client.get(f"/api/series/{gsid}/planned-episodes/prompt", params={"num": 3}).json()["text"]
      and client.get(f"/api/series/{gsid}/planned-episodes/prompt", params={"num": 0}).status_code == 400)
hs = client.post("/api/series", json={"title": "हिंदी शो", "genre": "g", "default_language": "hi", "characters": []}).json()
hp = client.get(f"/api/series/{hs['id']}/planned-episodes/prompt", params={"num": 1}).json()
(data / "prompts").mkdir(parents=True, exist_ok=True)
(data / "prompts" / "episode_story.en.txt").write_text("MY OWN {{NUM}} {{IDEA}}", encoding="utf-8")
own_p = client.get(f"/api/series/{gsid}/planned-episodes/prompt", params={"num": 5, "idea": "boat"}).json()
(data / "prompts" / "episode_story.en.txt").unlink()
check("a Hindi show gets the Hindi prompt; the prompt file can be your own (data/prompts)",
      hp["lang"] == "hi" and "एपिसोड 1 लिखें" in hp["text"] and "(खाली)" in hp["text"]
      and own_p["text"].strip() == "MY OWN 5 boat" and own_p["file"].startswith("your own"))

asked_ep = {}
def ep_ai(answer):
    def f(m, prompt, *a, **k):
        asked_ep["p"], asked_ep["k"] = prompt, k
        return answer
    return f
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(episode_plan.usage, "studio_call", side_effect=ep_ai([{"num": 9, "title": "The crow", "premise": "Long story."}])):
    w1 = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 2, "text": "Crow: a crow takes the string"}).json()
check("✨ Build episode from this: one whole story for the pop-up's episode (not saved yet), the AI told the whole show "
      "and the creator's text, with an answer cap",
      w1["episodes"] == [{"num": 2, "title": "The crow", "premise": "Long story.", "full": True, "used": False}]
      and "a crow takes the string" in asked_ep["p"] and "red cap, blue shorts" in asked_ep["p"]
      and "Never invent an episode" in asked_ep["p"] and asked_ep["k"].get("max_out") == 12000
      and [p["premise"] for p in memory.get_series(gsid)["planned_episodes"] if p["num"] == 2] == ["A crow takes the string."])
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(episode_plan.usage, "studio_call", side_effect=ep_ai([{"num": 7, "title": "A", "premise": "a"},
                                                                          {"num": 8, "title": "B", "premise": "b"}])):
    w2 = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 7, "text": "EPISODE 7 ... EPISODE 8 ..."}).json()
check("a pasted answer with several episodes gives each one with its own number",
      [(e["num"], e["title"]) for e in w2["episodes"]] == [(7, "A"), (8, "B")])
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(episode_plan.usage, "studio_call", side_effect=TimeoutError("The read operation timed out")):
    wbad = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 3, "text": ""})
with patch.object(ai, "ready", return_value=False):
    wnone = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 3, "text": ""})
check("when the AI does not answer (or none is set up) the pop-up says so plainly",
      wbad.status_code == 502 and "Press again" in wbad.json()["detail"]
      and wnone.status_code == 502 and "Copy AI prompt" in wnone.json()["detail"]
      and client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 0}).status_code == 400)
mn = client.post(f"/api/series/{gsid}/planned-episodes/many", json={"episodes": [
    {"num": 1, "title": "made", "premise": "x"}, {"num": 2, "title": "New crow", "premise": "y" * 400, "full": True},
    {"num": 7, "title": "A", "premise": "a", "full": True}]}).json()
pl2 = {p["num"]: p for p in memory.get_series(gsid)["planned_episodes"]}
check("several episodes go into the plan at once: never one already made; a short idea is replaced by its full story",
      mn["added"] == [2, 4] and pl2[1]["title"] == "Kite" and pl2[2]["title"] == "New crow" and pl2[2]["full"]
      and pl2[4]["full"] and pl2[3]["title"] == "Fair" and sorted(pl2) == [1, 2, 3, 4])   # (no gaps: Story 7 is Story 4)
u = client.post(f"/api/series/{gsid}/planned-episodes", json={"num": 2, "title": "New crow", "premise": "y" * 400, "full": True, "used": True}).json()
check("writing the script from a plan idea marks it used (so the plan shows ✅ made, not 'made from another idea')",
      [p["used"] for p in u["planned_episodes"] if p["num"] == 2] == [True] and "serKeepIdea(promptText, true)" in page)
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(episode_plan.usage, "studio_call", side_effect=ep_ai([{"num": 1, "title": "Other", "premise": "o"},
                                                                          {"num": 5, "title": "Rain", "premise": "rain"},
                                                                          {"num": 4, "title": "Not this", "premise": "n"}])):
    fb2 = client.post(f"/api/series/{gsid}/planned-episodes/from-brief").json()
pl3 = {p["num"]: p for p in memory.get_series(gsid)["planned_episodes"]}
nobrief = client.post(f"/api/series/{hs['id']}/planned-episodes/from-brief")
check("📥 Fill from my New Show plan: only what the saved plan has (never invented); made episodes and ideas "
      "already planned are kept; a show with no saved plan is told so",
      fb2["added"] == [5] and pl3[5]["title"] == "Rain" and pl3[1]["title"] == "Kite" and pl3[3]["title"] == "Fair"
      and "Never invent an episode" in asked_ep["p"] and "LATER EPISODES: 2 crow" in asked_ep["p"]
      and nobrief.status_code == 400 and "no saved plan" in nobrief.json()["detail"])
check("the plan list: 💭 short idea → ✍️ Write the full story, 📖 full story → 📥 Use this, and Fill from my New Show "
      "plan; no ➡️ Keep for later any more (a story not used simply waits for its turn)",
      "💭 short idea" in page and "📖 full story" in page and 'data-act="ser-plan-grow"' in page
      and 'data-act="ser-plan-use"' in page and 'data-act="ser-plan-from-brief"' in page
      and 'a === "ser-plan-grow"' in page and 'a === "ser-plan-use"' in page and "ser-plan-move" not in page
      and 'a === "ser-plan-from-brief"' in page)
check("a planned story is Story N (like Set 1, Set 2); only a made one is called Episode N",
      "`✅ Episode ${p.num}`" in page and '`${isNext ? "▶️" : "🗓️"} Story ${p.num}`' in page and "📚 Story plan" in page
      and '"up next" : "waiting"' in page and " Ep ${p.num}</span>" not in page)
check("the add / grow pop-up: your own idea box, 📋 Copy AI prompt, ✨ Build episode from this (other buttons wait while "
      "it writes; several pasted episodes all go into the plan), then 💾 Save",
      'id="sp_idea"' in page and 'data-act="ser-plan-prompt">${COPY_ICON} Copy AI prompt' in page
      and "📥 Read the pasted answer (no AI call)" in page and "✨ Write it with PeakCut's AI" in page and 'a === "ser-plan-build"' in page and "planHeld" in page
      and "/planned-episodes/many" in page and "Tip: writing Story" in page and "sp-cols" in page)

pz = client.post(f"/api/series/{gsid}/planned-episodes", json={"num": 9, "title": "Old title",
    "premise": "EPISODE 9\nTitle (नाम): **बारिश का मेला**\nStory (कहानी): बारिश हुई। सब भागे।"}).json()
p9 = [p for p in pz["planned_episodes"] if p["title"] == "बारिश का मेला"][0]
check("a free AI's answer saved straight into The story is tidied: its own title, the story without the headings",
      (p9["title"], p9["premise"], p9["full"]) == ("बारिश का मेला", "बारिश हुई। सब भागे।", True)
      and memory.split_pasted("t", "Gullu said Title: no. Story: yes.")[2] is False
      and memory.split_pasted("t", "A plain story.") == ("t", "A plain story.", False))
check("Use this on a later episode asks, then swaps it with the next one (card, next row and box all follow)",
      "Make this Story ${next}?" in page and "moves up to Story ${next}" in page and "📥 Yes, use it now" in page
      and "📥 Fill from my New Show plan" in page and "plan.filter(p => !serStoryDone(s, p)).length <= 1" in page)

no_calls = []
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(episode_plan.usage, "studio_call", side_effect=lambda *a, **k: no_calls.append(1) or []):
    rp1 = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 3, "text":
        "Sure! Here it is.\n\nEPISODE 1\nTitle: The banyan box\nStory: Gullu opens the box. A hook for Episode 2."}).json()
    rp2 = client.post(f"/api/series/{gsid}/planned-episodes/write", json={"num": 7, "text":
        "**EPISODE 7**\nTitle: Rain\nStory: It rains.\n\nEPISODE 8\nTitle (नाम): मेला\nStory (कहानी): मेला लगा।"}).json()
check("a free AI's pasted answer (EPISODE / Title / Story) is read by PeakCut itself: no AI call at all; one episode "
      "is the pop-up's, several keep their own numbers",
      no_calls == [] and rp1.get("read") and [(e["num"], e["title"], e["premise"]) for e in rp1["episodes"]]
      == [(3, "The banyan box", "Gullu opens the box. A hook for Episode 2.")]
      and [(e["num"], e["title"]) for e in rp2["episodes"]] == [(7, "Rain"), (8, "मेला")]
      and episode_plan.read_pasted("Gullu finds a puppy", 3) == []
      and "serLooksPasted" in page and "(no AI call)" in page)

dup = episode_plan.read_pasted("EPISODE 5\nTitle: A\nStory: a.\n\nEPISODE 5\nTitle: B\nStory: b.", 5)
one = episode_plan.read_pasted("EPISODE 7\nTitle: Seven\nStory: s.", 4)
check("a paste with the same episode number twice keeps both (the review shows the clash, nothing dropped silently); "
      "one episode remembers the number its answer said",
      [(e["num"], e["title"]) for e in dup] == [(5, "A"), (5, "B")] and (one[0]["num"], one[0]["said"]) == (4, 7))
check("several pasted episodes open a review step first (nothing saved until Save): 🆕 new, ⚠️ replaces an idea "
      "already planned, ⛔ already made or the same number twice (Save locked), ➡️ Move clashes to free numbers; "
      "one episode for another number moves the number or says so",
      "if (eps.length > 1) return serPlanManyDlg(eps, !!r.read);" in page and "function serPlanManyDlg" in page
      and "stories found in your paste" in page and "⚠️ Replaces your Story" in page
      and "is already made into an episode: pick" in page and "Two stories have number" in page and "sv.disabled = !!bad" in page
      and 'a === "ser-plan-many-free"' in page and 'a === "ser-plan-many-save"' in page
      and 'id="sp_num_note"' in page and "Your answer is for Episode" in page)
check("the line under the plan uses the same marks and button looks as the list",
      '<span class="ser-plan-kind short">💭 short idea</span>' in page and '<span class="flow-btn primary">✍️ Write this script</span>' in page)
check("🎧 Listen: every planned episode (and the pop-up, before saving) is read out by the narrator with where it sits "
      "in the show, in the show's language, through the free voice only (no AI call); one player keeps playing while "
      "the list redraws, with Pause and Stop",
      'data-act="ser-plan-listen"' in page and 'data-act="ser-plan-listen-dlg"' in page and "function serPlanSpeech" in page
      and "यह ${bName}" in page and "It comes after ${bName}" in page and "const serPlanAudio = new Audio();" in page
      and 'a === "ser-plan-pause"' in page and 'a === "ser-plan-stop"' in page
      and "/plan-voice" in page and "serPlanClips[text]" in page)
check("🎧 the player shows a timeline: time played, the story's length (~ while it is still coming in), a bar that "
      "moves, and a click on the bar jumps there; in the pop-up too",
      "function serPlanTimelineHtml" in page and 'class="sp-tl-track"' in page and "serPlanAudio.addEventListener(\"timeupdate\", serPlanTick)" in page
      and '<div class="sp-tl-slot">' in page and "S.serPlanGuess = words.length / 14" in page)

# the voice starts after the first sentence: the next piece is made while one plays; a story heard before is kept and plays at once (a fake voice here, no internet)
import asyncio, time  # noqa: E401,E402
from studio import tts  # noqa: E402
_real_piece, _real_offline, _asked = tts._stream_tts_chunk, tts.offline_voice, []
async def _fake_piece(text, voice, retries=3, rate="+0%", pitch="+0Hz"):
    _asked.append(voice); await asyncio.sleep(0.4); return (b"ID3" + text.encode("utf-8")[:12] + b"\x00" * 1500, [], 1.0)
async def _no_voice(*a, **k):
    raise tts.VoiceServiceError("no internet")
try:
    tts._stream_tts_chunk = _fake_piece
    vs = client.post("/api/series", json={"title": "Voice Show", "genre": "g", "default_language": "hi", "characters": []}).json()
    long_story = "गुल्लू नदी के घाट पर जाता है। " * 60
    ask = client.post(f"/api/series/{vs['id']}/plan-voice", json={"text": long_story}).json()
    first = client.get(ask["url"])
    check("🎧 Listen gets a link to play, in the show's own voice (Hindi here)",
          ask["url"].endswith(".mp3") and not ask["ready"] and first.status_code == 200 and len(_asked) > 3
          and all(v.startswith("hi-") for v in _asked))
    # straight from the voice maker: the first sound comes long before the whole story; never more than two pieces
    # asked for at once (the free service sends "no audio" when asked for many); an empty answer is asked again
    _busy, _most, _empty_once = [0], [0], {3}
    async def _slow_piece(text, voice, retries=3, rate="+0%", pitch="+0Hz"):
        _busy[0] += 1; _most[0] = max(_most[0], _busy[0])
        try:
            await asyncio.sleep(0.3); n = len(_asked); _asked.append(voice)
            if n in _empty_once:
                _empty_once.clear(); raise tts.UnknownVoice("No audio was received")
            return (b"ID3" + b"\x00" * 1500, [], 1.0)
        finally:
            _busy[0] -= 1
    async def _listen():
        t0, firsts, n = time.time(), None, 0
        async for _ in tts.stream_narration(long_story, "hi-IN-MadhurNeural", Path(tempfile.mkdtemp()) / "v.mp3"):
            firsts = firsts or time.time() - t0; n += 1
        return firsts, time.time() - t0, n
    tts._stream_tts_chunk = _slow_piece; _asked.clear()
    first_at, all_at, n_sounds = asyncio.run(_listen())
    check("the narrator starts after the first piece, not after the whole story; at most two pieces are asked for at "
          "once; a piece sent back empty is asked again on its own, so no part of the story is lost",
          first_at < 0.6 and all_at > first_at * 2 and _most[0] <= 2
          and n_sounds == len(tts._split_into_tts_chunks(long_story)))
    tts._stream_tts_chunk = _fake_piece
    _asked.clear(); again = client.get(ask["url"])
    check("a story heard before is kept and plays again at once, with no new voice made",
          again.content == first.content and not _asked
          and client.post(f"/api/series/{vs['id']}/plan-voice", json={"text": long_story}).json()["ready"])
    tts._stream_tts_chunk, tts.offline_voice = _no_voice, (lambda v: None)
    gone = client.get(client.post(f"/api/series/{vs['id']}/plan-voice", json={"text": "दूसरी कहानी।"}).json()["url"])
    check("with no internet (and no offline voice) the player gets a clear error, not a silent sound",
          gone.status_code == 502 and "internet" in gone.json()["detail"])
    check("a made-up link is refused", client.get(f"/api/series/{vs['id']}/plan-voice/0123456789abcdef.mp3").status_code == 404
          and client.get(f"/api/series/{vs['id']}/plan-voice/..%2Fx.mp3").status_code == 404)
finally:
    tts._stream_tts_chunk, tts.offline_voice = _real_piece, _real_offline

# 📚 each story shows what became of it, beside its kind (like the sets of AI pitches): 📝 Script written,
# ⏳ Episode N in production, ✅ Episode N; worked out from the scripts and episodes, never stored
from studio import drafts as drafts_  # noqa: E402
ts = client.post("/api/series", json={"title": "Tag Show", "genre": "g", "characters": [], "planned_episodes": [
    {"num": 1, "title": "Old one", "premise": "made before stories were remembered", "full": True, "used": True},
    {"num": 2, "title": "Two", "premise": "made from its story", "full": True},
    {"num": 3, "title": "Three", "premise": "being made", "full": True},
    {"num": 4, "title": "Four", "premise": "a script waits in Script Review", "full": True},
    {"num": 5, "title": "Five", "premise": "nothing yet", "full": True}]}).json()
tsid = ts["id"]
for n, t, st_ in ((1, "Old one", "completed"), (2, "Two", "completed"), (3, "Three", "rendering")):
    memory.add_episode(tsid, {"episode_num": n, "title": t, "status": st_})
for n, src in ((1, {}), (2, {"plan": 2, "title": "Two"}), (3, {"plan": 3, "title": "Three"})):
    f = memory.SERIES_DIR / tsid / "episodes" / f"ep_{n:03d}" / "script.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"title": "x", "scenes": [], **({"_source": src} if src else {})}), encoding="utf-8")
drafts_.new(tsid, {"title": "Four", "scenes": []}, 4, {"own": True, "plan": 4, "title": "Four"})
tp = {p["num"]: p for p in client.get(f"/api/series/{tsid}").json()["planned_episodes"]}
check("each story shows what became of it: ✅ Episode N when made (also one made before stories were remembered), "
      "⏳ in production while it is made, 📝 Script written while a script waits in Script Review, nothing before",
      tp[1].get("made_ep") == 1 and tp[2].get("made_ep") == 2 and tp[3].get("making_ep") == 3 and "made_ep" not in tp[3]
      and tp[4].get("scripts") == 1 and not any(k in tp[5] for k in ("made_ep", "making_ep", "scripts"))
      and "made_ep" not in (memory.get_series(tsid)["planned_episodes"][1]))
pitch_ep = memory.SERIES_DIR / tsid / "episodes" / "ep_002" / "script.json"
pitch_ep.write_text(json.dumps({"title": "x", "scenes": [], "_source": {"set_id": "abc", "idx": 0}}), encoding="utf-8")
memory.update_series(tsid, {"planned_episodes": [dict(p, used=True) if p["num"] == 2 else p for p in memory.get_series(tsid)["planned_episodes"]]})
check("an episode made from an AI pitch is not given to the story planned for that number",
      "made_ep" not in {p["num"]: p for p in client.get(f"/api/series/{tsid}").json()["planned_episodes"]}[2])
check("Write remembers the story (plan_num), the draft and the approved episode keep it, and the row shows the tag "
      "beside the 📖 full story mark",
      "plan_num: planNum || undefined," in page and '"plan": plan_num,' in Path("studio/server.py").read_text(encoding="utf-8")
      and 'script = {**script, "_source": {"plan": int(src["plan"])' in Path("studio/server.py").read_text(encoding="utf-8")
      and "${kind}${tag}</b>" in page and 'class="ser-plan-ep sp-made"' in page and "serPlanRefresh(sid)" in page)

check("while a script is written, its note sits under the busy button (no wider than it), not beside it taking the "
      "story box's room; a full-width button (pitch cards) stays full width",
      '<span class="write-busy' in page and ".write-busy > small { width: 0; min-width: 100%" in page
      and ".write-busy.full { display: flex; width: 100% }" in page)
check("while the acting is written: a spinner and how far it has got (on the card only: its tag and its row; by Approve just the 'Not ready yet' note); the "
      "scenes the server is writing count as being written, not as missing with a button to write them again",
      "serActingProgress" not in page and '<span class="ser-kept-tag wr"><span class="btn-spin sm"></span>' in page
      and "health?.todo?.acting_writing" in page)
# a script remembers its story by title too: 📥 Use this swaps two stories' numbers and the tag follows the story
sw = client.post("/api/series", json={"title": "Swap Show", "genre": "g", "characters": [], "planned_episodes": [
    {"num": 1, "title": "Kite", "premise": "kite story " * 40, "full": True}, {"num": 2, "title": "Crow", "premise": "crow story " * 40, "full": True}]}).json()
drafts_.new(sw["id"], {"title": "x", "scenes": []}, 1, {"own": True, "plan": 1, "title": "x"})   # (one kept before titles were)
client.post(f"/api/series/{sw['id']}/planned-episodes", json={"num": 1, "title": "Crow", "premise": "crow story " * 40, "full": True})
client.post(f"/api/series/{sw['id']}/planned-episodes", json={"num": 2, "title": "Kite", "premise": "kite story " * 40, "full": True})
swt = {p["title"]: (p["num"], p.get("scripts")) for p in client.get(f"/api/series/{sw['id']}").json()["planned_episodes"]}
check("📥 Use this swapping two stories: the script written from Kite stays Kite's (now Story 2), Crow (now Story 1) is free",
      swt["Kite"] == (2, 1) and swt["Crow"] == (1, None))

# 4 December: the Story plan is numbered 1, 2, 3... with no gaps, by itself; made stories keep their numbers
rn = client.post("/api/series", json={"title": "Renumber Show", "genre": "g", "characters": [], "planned_episodes": [
    {"num": 1, "title": "Made", "premise": "made from its story", "full": True},
    {"num": 2, "title": "Gone", "premise": "to be removed", "full": True},
    {"num": 3, "title": "Wait", "premise": "a script waits", "full": True},
    {"num": 4, "title": "Untitled-ish", "premise": "", "full": False}]}).json()
rnid = rn["id"]
memory.update_series(rnid, {"planned_episodes": memory.clean_plan(memory.get_series(rnid)["planned_episodes"]
                                                                   + [{"num": 4, "title": "", "premise": "no title story"}])})
memory.add_episode(rnid, {"episode_num": 1, "title": "Made", "status": "completed"})
f1 = memory.SERIES_DIR / rnid / "episodes" / "ep_001" / "script.json"
f1.parent.mkdir(parents=True, exist_ok=True)
f1.write_text(json.dumps({"title": "x", "scenes": [], "_source": {"plan": 1, "plan_title": "Made"}}), encoding="utf-8")
drafts_.new(rnid, {"title": "w", "scenes": []}, 2, {"own": True, "plan": 3, "plan_title": "Wait"})
drafts_.new(rnid, {"title": "u", "scenes": []}, 2, {"own": True, "plan": 4})   # (a story with no title: known by number)
rd = client.post(f"/api/series/{rnid}/planned-episodes", json={"num": 2, "title": "", "premise": ""}).json()
rdp = {p["num"]: p for p in rd["planned_episodes"]}
check("a story removed: the stories after it move up one (no gap), a made story keeps its number and its ✅, and the "
      "scripts follow their stories (by title, or by the number they remember)",
      sorted(rdp) == [1, 2, 3] and rdp[1].get("made_ep") == 1 and rdp[2]["title"] == "Wait" and rdp[2].get("scripts") == 1
      and rdp[3]["premise"] == "no title story" and rdp[3].get("scripts") == 1)
ra = client.post(f"/api/series/{rnid}/planned-episodes", json={"num": 9, "title": "Far", "premise": "added far away", "full": True}).json()
check("a story added under a far number takes the next one (Story 4 after Story 3)",
      [(p["num"], p["title"]) for p in ra["planned_episodes"]][-1] == (4, "Far"))
memory.update_series(rnid, {"planned_episodes": memory.clean_plan(memory.get_series(rnid)["planned_episodes"]
                                                                   + [{"num": 7, "title": "Late", "premise": "l"}])})
k1 = client.post(f"/api/series/{rnid}/planned-episodes", json={"num": 2, "title": "Late", "premise": "l", "keep_numbers": True}).json()
check("📥 Use this's first half of a swap keeps the numbers (keep_numbers): the second half renumbers",
      sorted(p["num"] for p in k1["planned_episodes"]) == [1, 2, 3, 4, 7]
      and "keep_numbers: true" in page and "the stories are numbered with no gaps" in page)
mm = episode_plan.renumber(rnid)
check("renumbering again closes the gap left (Story 7 becomes Story 5), and does nothing when there is none",
      mm == {7: 5} and episode_plan.renumber(rnid) == {})

# Take 2, 3...: written to differ from the takes before it (same idea, a different route)
tk = client.post("/api/series", json={"title": "Takes Show", "genre": "g", "characters": [], "planned_episodes": [
    {"num": 1, "title": "Kite", "premise": "kite story " * 40, "full": True}]}).json()
tkid, seen_takes = tk["id"], []
def _fake_write(*a, **k):
    seen_takes.append(k.get("other_takes"))
    return {"title": f"Kite take {len(seen_takes)}", "synopsis": "Gullu flies a kite.",
            "scenes": [{"setting": "roof", "activity": f"Gullu climbs the roof ({len(seen_takes)})", "lines": []}]}
with patch.object(storyteller, "generate_episode_script", side_effect=_fake_write):
    t1 = client.post(f"/api/series/{tkid}/script", json={"pitch": "kite story", "ep": 1, "plan_num": 1}).json()
    t2 = client.post(f"/api/series/{tkid}/script", json={"pitch": "kite story", "ep": 1, "plan_num": 1}).json()
    t3 = client.post(f"/api/series/{tkid}/script", json={"pitch": "something else", "ep": 1}).json()
tl = {x["id"]: x["source"] for x in drafts_.listing(tkid)}
check("Take 2 of a story is told the takes before it (title, story, scenes one line each); a new idea is told none",
      seen_takes[0] == [] and len(seen_takes[1]) == 1 and seen_takes[1][0]["title"] == "Kite take 1"
      and seen_takes[1][0]["take"] == 1 and "Gullu climbs the roof (1)" in seen_takes[1][0]["scenes"][0]
      and seen_takes[2] == [])
check("a story of the Story plan counts its own takes (not with the own ideas), and Take 2 remembers it was written "
      "to differ from Take 1; its card says 📚 Story N · Take 2 and 'told differently from Take 1'",
      tl[t1["_draft_id"]]["take"] == 1 and tl[t2["_draft_id"]]["take"] == 2 and tl[t3["_draft_id"]]["take"] == 1
      and tl[t2["_draft_id"]]["differs_from"] == [1] and "differs_from" not in tl[t1["_draft_id"]]
      and "`📚 Story ${plan}`" in page and "told differently from Take ${src.differs_from.join" in page)
rule = storyteller.takes_rule(seen_takes[1])
check("the prompt for another take: the takes before it, and to tell the same idea a clearly different way "
      "(new opening, trouble, twist, places, lines and title; an outline's key moments kept)",
      'Take 1: "Kite take 1"' in rule and "CLEARLY DIFFERENT take" in rule and "give it a new title" in rule
      and "keep its key moments but reach them by different routes" in rule and storyteller.takes_rule([]) == ""
      and "{take_rule}{cast_rule}" in Path("studio/storyteller.py").read_text(encoding="utf-8"))
with patch.object(storyteller, "generate_episode_script", side_effect=_fake_write):
    t4 = client.post(f"/api/series/{tkid}/script", json={"pitch": "something else", "ep": 1, "rewrite_of": t3["_draft_id"]}).json()
check("✨ Re-write Script of an own idea is told the script it rewrites, to go another way",
      [t["title"] for t in seen_takes[3]] == ["Kite take 3"])
check("the idea box and ✍️ Write are locked while the story in it already has its script (Script Review or being made), "
      "with a note and a button there; 📥 Use this on another story opens them again",
      "const planLocked = !!(plan && (plan.scripts || plan.making_ep))" in page and 'class="sub ser-box-locked"' in page
      and 'readonly class="ser-box-ro"' in page and "This story already has its script" in page)
check("a story's 📝 Script written tag names the episode the script becomes when approved (the next free one), "
      "not the story's number (after 📥 Use this, Story 2 can hold the script for Episode 1)",
      'q["for_ep"] = next_ep' in Path("studio/episode_plan.py").read_text(encoding="utf-8")
      and "· Episode ${p.for_ep || p.num}" in page)
check("a story with a kept script has 📄 Open script beside its tag, opening that script in Script Review",
      'q["script_id"] = newest[p["num"]]' in Path("studio/episode_plan.py").read_text(encoding="utf-8")
      and 'data-act="ser-plan-open-script"' in page and 'if (a === "ser-plan-open-script")' in page)
check("a story whose episode is made or being made keeps only 🎧 Listen (no Use this, Edit or Remove), and the "
      "actions refuse it too",
      "const made = serStoryDone(s, p), isNext = p.num === next" in page
      and "if (q && (q.made_ep || q.making_ep)) return toast(" in page)
check("made and in-production stories keep every button in its place (rows stay lined up): the 📥 Use this place "
      "shows ✅ Made / ⏳ In production, greyed out, and Edit / Remove are greyed out",
      '${p.making_ep ? "⏳ In production" : "✅ Made"}</button>' in page and ".ser-plan-acts .btn.sp-slot { min-width" in page)
check("AI Pitches shows one ideas button at a time: the centre one while there are no ideas yet, and ✨ Get 3 more "
      "ideas (Set N) at the top once a set exists",
      '${pitches.length ? `<button class="btn sm" data-act="ser-fetch-pitches"' in page and "✨ Refresh AI Ideas" not in page)
_ser = Path("studio/series.py").read_text(encoding="utf-8")
_prod = Path("studio/production.py").read_text(encoding="utf-8")
check("before the first scene the production panel lists each step of getting ready (new characters, acting, things, "
      "movements, places) with what it is doing now and how long it took",
      "def prep(label, detail=\"\", frac=0.0):" in _ser and "prep=prep)" in _ser and 'say(None)   # ready' in _prod
      and "const prepRows = prep.map(r =>" in page and "Getting ready before Scene 1" in page)
from studio import production as _production
# a resume: the getting-ready steps done before come back from prep.json, and what got no look is not asked again
from studio.anim3d import props as _props_, motions as _motions_, places as _places_  # noqa: E402
pm_dir = Path(tempfile.mkdtemp(prefix="peakcut-prep-"))
_production.prep_memo_save(pm_dir, rows=[{"label": "Designing the things in the scenes", "detail": "2 of 2", "took": 9}])
_production.prep_memo_save(pm_dir, no_thing=["hawa"])
pmm = _production.prep_memo(pm_dir)
asked_things = []
_ps = client.post("/api/series", json={"title": "Prep Show", "genre": "g", "characters": []}).json()
with patch.object(_props_, "script_things", return_value=["hawa", "zorblat"]), \
        patch.object(_props_, "design", side_effect=lambda sid, n: asked_things.append(n) or None):
    tried_ = set(pmm["no_thing"])
    _props_.prepare(_ps["id"], {"scenes": []}, tried=tried_)
    _props_.prepare(_ps["id"], {"scenes": []}, tried=tried_)
with patch.object(_motions_, "script_actions", return_value=[("fly_kite", "s")]), \
        patch.object(_motions_, "design", return_value=None) as _md:
    mt = set()
    _motions_.prepare({"scenes": []}, tried=mt)
    _motions_.prepare({"scenes": []}, tried=mt)
check("a thing, movement or place the AI could not make for this episode is asked for once, not on every resume "
      "(kept in the episode's prep.json)",
      pmm["rows"][0]["took"] == 9 and pmm["no_thing"] == ["hawa"] and asked_things == ["zorblat"]
      and tried_ == {"hawa", "zorblat"} and _md.call_count == 1 and mt == {"fly_kite"}
      and 'tried=no_look["no_thing"]' in _prod and 'tried=no_look["no_move"]' in _prod and 'tried=no_look["no_place"]' in _prod
      and "tried.add(name.lower())" in Path("studio/anim3d/places.py").read_text(encoding="utf-8"))
check("on a resume the getting-ready steps done before show as ♻️ Reused from before (a step that runs again takes its "
      "row back); words start with a capital: Done, Last: 2 of 2, Reused",
      'production.prep_memo(ep_dir0).get("rows")' in _ser and '"stage": "cached"' in _ser and "prep_save()" in _ser
      and 'reused ? "Reused from before" : (r.detail ? "Last: " + r.detail : "Done")' in page
      and '${x.stage === "cached" ? "Reused" : serDur(x.took)}' in page and '"last: " + r.detail' not in page)
_fxs = client.post("/api/series", json={"title": "Sky Show", "genre": "g", "characters": [], "default_language": "hi"}).json()
fx_asked = []
with patch.object(_props_, "script_things", return_value=["bird", "hawa", "चिड़िया", "rain"]), \
        patch.object(_props_.ai, "ready", return_value=True), \
        patch.object(_props_.ai, "models", side_effect=lambda: fx_asked.append(1) or []):
    fx_added = _props_.prepare(_fxs["id"], {"scenes": []})
check("birds, wind (हवा), rain, the sun... are the sky's own effects: never designed as things (they were designed "
      "again on every run and never shown, as the effect wins in the scene)",
      fx_added == [] and fx_asked == [] and _props_.find(None, "hawa") == {"name": "wind", "fx": True}
      and _props_.find(None, "bird")["fx"] and _props_.find(None, "kite") == {"name": "kite"}
      and "n < 150) setTimeout(() => thPreview(img, n + 1), n < 30 ? 6000 : 30000)" in page)
from studio.anim3d import story as _story_  # noqa: E402
_own = _props_.lexicon({"props": [{"id": "bird", "name": "bird", "words": ["bird", "चिड़िया"], "recipe": [{"shape": "sphere"}]},
                                  {"id": "chest", "name": "chest", "words": ["chest", "box"], "recipe": [{"shape": "box"}]}]})
check("a thing the show designed and kept wins over a sky effect of the same word (seen on the Things page and in "
      "the scenes), never over a built-in thing (a chest's word 'box' does not take the box away)",
      _story_.thing_named("bird", _own)[0] == "vault:bird" and _story_.thing_named("चिड़िया", _own)[0] == "vault:bird"
      and _story_.thing_named("bird", [])[1] == "fx" and _story_.thing_named("box", _own)[0] == "box"
      and _story_.thing_named("wind", _own)[1] == "fx")
from studio import series as _series_mod  # noqa: E402
seen_prep = []
def _fake_build(series, ep_num, script, ep_dir, on_status=None, prep=None, **k):
    seen_prep.append([dict(r) for r in _series_mod._active_tasks[f"{series['id']}:{ep_num}"]["prep"]])   # at the start
    prep("Checking the scenes and their places")
    if len(seen_prep) == 1:   # the first run designs the things; the resume has nothing left to design
        prep("Designing the things in the scenes", "1 of 1 (kite)")
    prep(None)
    seen_prep.append([dict(r) for r in _series_mod._active_tasks[f"{series['id']}:{ep_num}"]["prep"]])
    return {"ok": False, "stopped": True, "progress": {}}
with patch.object(_series_mod.production, "build_episode", side_effect=_fake_build), \
        patch.object(_series_mod.visuals, "generate_character_avatar", return_value=None):
    _scr = {"title": "P", "scenes": [{"scene_num": 1, "dialogue": "hi", "setting": "farm", "_acting": "done"}]}
    _series_mod._run_episode_pipeline(_ps["id"], 1, json.loads(json.dumps(_scr)))
    _series_mod._run_episode_pipeline(_ps["id"], 1, json.loads(json.dumps(_scr)))
first_end, resume_start, resume_end = seen_prep[1], seen_prep[2], seen_prep[3]
check("a resumed production shows the steps finished before at once (♻️ Reused), runs only what is needed, and keeps "
      "them in order",
      [(r["label"], r["stage"]) for r in first_end] == [("Checking the scenes and their places", "done"),
                                                        ("Designing the things in the scenes", "done")]
      and [r["stage"] for r in resume_start] == ["cached", "cached"]
      and [(r["label"], r["stage"]) for r in resume_end] == [("Checking the scenes and their places", "done"),
                                                             ("Designing the things in the scenes", "cached")]
      and resume_end[1]["detail"] == "1 of 1")
check("the narrator is never taken for a new character, however the script spells it (नाररेटर, नैरेटर, कथावाचक)",
      all(_production.is_narrator(x) for x in ("Narrator", "नाररेटर", "नैरेटर", "कथावाचक", "सूत्रधार"))
      and not _production.is_narrator("गुल्लू")
      and _production._split_dialogue("नाररेटर: रात हुई।" + chr(10) + "गुल्लू: अरे!", "Narrator", {"गुल्लू": {}})[0][0] == "Narrator")
from studio.anim3d import sets as _sets_t
_ts = _sets_t.tidy_set({"place": "गुल्लू का घर का आँगन", "kit": "bedroom", "time": "Night", "weather": "Clear starry night",
                        "era": "Contemporary village", "culture": "Indian"})
check("✨ AI Write Scene's place is in the pickers' words, and a courtyard (आँगन) is outdoors, never a bedroom; a real "
      "room keeps its indoor kit",
      _ts == {"place": "गुल्लू का घर का आँगन", "kit": "village", "time": "night", "weather": "clear", "era": "modern",
              "culture": "indian"}
      and _sets_t.tidy_set({"place": "दादी का कमरा", "kit": "bedroom"})["kit"] == "bedroom")
_sw = Path("studio/storyteller.py").read_text(encoding="utf-8")
check("✨ AI Write Scene keeps the AI's scene name, lines and prompt (shown before the save copies the boxes), names "
      "the scene from its place, and gives a newcomer's lines to the newcomer",
      re.search(r"Object\.assign\(cur, res\);[^`]*?drawSeriesStudio\(\);\s*serDraftSaveNow\(\);", page) is not None
      and 'res["lines"] = lines_from_dialogue(series_id, res, known)' in _sw and "never \"Scene N Setting\"" in _sw
      and _sw.count("_sets.tidy_set(res[\"set\"])") == 1)
_srv_t = Path("studio/server.py").read_text(encoding="utf-8")
check("one next-episode number everywhere: the page, the pitch sets and the AI's 'next episode' count the episodes "
      "being made or waiting in the queue, not only the made ones",
      '"next_ep": episode_queue.next_episode_number(sid)}' in _srv_t
      and "return episode_queue.next_episode_number(sid)" in _srv_t
      and '"next_episode_num": _next_ep(series_id, len(episodes) + 1)' in Path("studio/memory.py").read_text(encoding="utf-8")
      and "function serNextEp(s)" in page and "episodes || []).length + 1" not in page.replace("(s?.episodes || []).length + 1);", "")
      and "becomes Ep ${S.draftNextEp}" in page)
check("stories wait in their order: the one up next is the first not made into an episode yet (an episode made from "
      "an AI pitch leaves it next); 📥 Use this swaps with that story; the box writes for the story it shows",
      "const serNextStory = s =>" in page and "const nx = serNextStory(s), next = nx ? nx.num : p.num;" in page
      and "const planNum = serNextStory(S.activeSeries)?.num || 0;" in page
      and "const plan = serNextStory(s);" in page)
check("every copy button shows it worked on the button itself (green ✅ Copied for a moment), as well as the toast",
      "function copiedMark(b)" in page and page.count("copiedMark(b);") >= 4 and ".btn.copied, .btn.copied:hover" in page)
check("while an episode is made, the Vault tabs fill in: the status says when the show changed and the page reloads it",
      'st["series_at"]' in Path("studio/server.py").read_text(encoding="utf-8")
      and "st.series_at !== was" in page and "function serRefreshTabCounts()" in page)

print("ALL PASS")
