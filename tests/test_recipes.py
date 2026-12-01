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
with patch.object(ai, "models", return_value=[]), patch.object(storyteller.usage, "studio_call", side_effect=RuntimeError("off")):
    offline = storyteller.pitch_next_episodes(s["id"])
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
with patch.object(storyteller, "generate_episode_script", return_value={"title": "T", "scenes": []}):
    client.post(f"/api/series/{sid2}/script", json={"pitch": again, "ep": 1, "target_scenes": 3,
                                                    "pitch_ref": {"set_id": r1["new"], "idx": 1}})
check("the pitch a script is written from is remembered", pitch_store.get(sid2, 1)["chosen"]["title"] == "My own title")
dr = client.get(f"/api/series/{sid2}/draft").json()["draft"]
check("the script the AI wrote is saved at once (a reload or restart does not lose it)",
      dr and dr["script"]["title"] == "T" and dr["ep"] == 1 and (memory.SERIES_DIR / sid2 / "draft.json").is_file())
client.put(f"/api/series/{sid2}/draft", json={"script": {"title": "T, edited", "scenes": [{"lines": []}]}, "ep": 1})
check("edits to the script under review are saved", client.get(f"/api/series/{sid2}/draft").json()["draft"]["script"]["title"] == "T, edited")
with patch.object(series_engine, "start_episode_production", return_value={"ok": True}):
    client.post(f"/api/series/{sid2}/episodes/1/approve", json={"script": {"title": "T, edited", "scenes": []}})
check("approving the episode clears the saved draft (the episode keeps its own copy)",
      client.get(f"/api/series/{sid2}/draft").json()["draft"] is None)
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
print("ALL PASS")
