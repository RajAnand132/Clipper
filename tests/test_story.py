"""Story visuals (studio/anim3d/story.py, director.py, web/studio3d/story.js): what the lines talk about is shown.

    python tests/test_story.py

Offline. The render checks need Chrome or Edge (they are skipped without one)."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
data = Path(tempfile.mkdtemp(prefix="peakcut-story-"))
os.environ["PEAKCUT_DATA"] = str(data)

from studio import formats, production  # noqa: E402
from studio.anim3d import director, story, worker  # noqa: E402
from studio.anim3d import blocking as _blk  # noqa: E402


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


def cues(text, speaker="Narrator", show=None):
    ws = [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate(text.split())]
    ln = {"text": text, "speaker": speaker}
    if show:
        ln["show"] = show
    return [(c["name"], c["how"]) for c in story.find_cues([ln], [(0, len(ws) * 0.4)], ws, 20)]


# ---------------------------------------------------------------- finding what to show
check("'stars falling' (English) → falling stars in the sky", cues("Why are the stars falling from the sky?") == [("falling_stars", "sky")])
check("'तारे गिर रहे' (Hindi) → falling stars", cues("आसमान से तारे क्यों गिर रहे हैं?") == [("falling_stars", "sky")])
check("stars without falling → a starry sky", cues("look at the stars tonight") == [("stars", "sky")])
check("'गाड़ी' → a car drives in", cues("वो गाड़ी आ रही है!", "Chintu") == [("car", "drive")])
check("a memory → a thought bubble", cues("याद है, पापा की पतंग?", "Chintu") == [("kite", "bubble")])
check("the narrator's memories are shown in the scene, not in a bubble", cues("He remembered the kite", "Narrator") == [("kite", "fly")])
check("rain and lightning together", cues("बारिश होने लगी और बिजली कड़की") == [("rain", "around"), ("lightning", "sky")])
check("a shining thing → a glowing orb", cues("अरे, वो चमकती हुई चीज़ क्या है?", "Chintu") == [("orb", "float")])
check("look-alike words show nothing (कारण, सरकार, बस)", cues("कारण यह है कि सरकार ने बस कहा") == [])
check("the script can ask for a thing", cues("Look over there!", "Maya", show=[{"thing": "a red balloon", "how": "enter"}])
      == [("balloons", "fly")])
many = cues("a car a ball a cake a gift a book and rain and fireworks and the moon")
check("at most 3 things and 2 happenings per scene", sum(1 for n, h in many if h in ("drive", "drop", "pop", "fly", "float")) <= 3
      and sum(1 for n, h in many if h in ("sky", "around")) <= 2)

# ---------------------------------------------------------------- the Director places and times it
series = {"id": "t", "format": "kids_3d", "characters": [
    {"name": "Chintu", "species": "Little Boy", "visual_anchor": "little boy, orange cap"},
    {"name": "Bhalu", "species": "Brown Bear", "visual_anchor": "big brown bear, red scarf"}]}
fmt = formats.resolve(series)
sc = production.normalize_scene({"setting": "jungle at night", "lines": [
    {"speaker": "Chintu", "text": "आसमान से तारे क्यों गिर रहे हैं?", "emotion": "surprised"},
    {"speaker": "Bhalu", "text": "देखो, वो गाड़ी आ रही है!", "emotion": "excited"},
    {"speaker": "Chintu", "text": "याद है, पापा की पतंग?", "emotion": "happy"}]}, series, fmt, "hi")
spans, words, t = [], [], 0.3
for ln in sc["lines"]:
    s0 = t
    for w in ln["text"].split():
        words.append({"w": w, "s": round(t, 2), "e": round(t + 0.38, 2)})
        t += 0.42
    spans.append((s0, t))
    t += 1.6
total = t + 1.0
spec = director.build_spec(sc, series, fmt, "hi", spans, words, total, 2, "16:9", "x", size=(640, 360), fps=12)
st = spec["story"]
check("the spec carries the falling stars, the car and the kite bubble",
      [f["name"] for f in st["fx"]] == ["falling_stars"] and [(p["name"], p["how"]) for p in st["props"]] == [("car", "drive"), ("kite", "bubble")])
kinds = [s["kind"] for s in spec["shots"]]
check("the camera looks up at the sky, cuts to the car and to the bubble", "sky" in kinds and "insert" in kinds and "bubble" in kinds)
sky = next(s for s in spec["shots"] if s["kind"] == "sky")
check("the sky shot comes at the word 'तारे'", abs(sky["t0"] - (st["fx"][0]["t0"] - 0.1)) < 0.01)
shots = spec["shots"]
check("the shots still cover the scene with no gaps", shots[0]["t0"] == 0 and abs(shots[-1]["t1"] - total) < 0.01
      and all(abs(a["t1"] - b["t0"]) < 1e-6 for a, b in zip(shots, shots[1:])))
xs = [c["x"] for c in spec["cast"]]
car = st["props"][0]
check("the car parks outside the characters, never between them", car["x"] < min(xs) or car["x"] > max(xs))
check("everyone looks up at the stars, and at the car", any("at" in l for l in st["looks"]) and any(l.get("prop") == car["id"] for l in st["looks"]))
check("the listener reacts with surprise", any(e["emo"] == "surprised" and e["who"] != "chintu" for e in spec["emotions"]))

# ---------------------------------------------------------------- it renders
if worker.available():
    with worker.Browser() as b:
        ok = b.render(spec, data / "story.mp4")
    check("a scene with stars, a car and a bubble renders", ok and (data / "story.mp4").stat().st_size > 10000)
    every = [{"id": f"p{i}", "name": n, "how": "pop", "t0": 0, "t1": 9, "x": -8 + (i % 9) * 2, "z": 2 - (i // 9) * 2}
             for i, (n, _p, k, _h) in enumerate(story.LEXICON) if k == "prop"]
    fx = [{"name": n, "t0": 0.1, "t1": 9} for n in ("falling_stars", "fireworks", "rainbow", "moon", "sun", "birds", "butterflies",
                                                    "sparkles", "rain", "snowfall", "lightning", "wind", "stars")]
    gal = {"w": 640, "h": 360, "fps": 12, "duration": 3, "seed": 2, "fov": 50, "world": {"preset": "forest_green", "mood": "night"},
           "cast": [], "lines": [], "words": [], "actions": [], "emotions": [], "shots": [{"kind": "sky", "t0": 0, "t1": 3}],
           "story": {"props": every, "fx": fx, "looks": []}}
    with worker.Browser() as b:
        ok = b.snapshot(gal, 1.2, data / "all.jpg")
    check(f"all {len(every)} things and {len(fx)} happenings build and render together", ok)
else:
    print("SKIP render checks: no Chrome or Edge")
# ---------------------------------------------------------------- places named in a line
check("a temple, a haveli and a mountain are places", story.place_named("मंदिर")[0] == "temple"
      and story.place_named("हवेली")[0] == "haveli" and story.place_named("पहाड़")[0] == "mountain" and story.place_named("घर") is None)


kids = formats.get("kids_3d")


def place_spec(setting, text, speaker="Narrator"):
    sc = production.normalize_scene({"setting": setting, "lines": [{"speaker": speaker, "text": text}]}, {"default_language": "hi"}, kids, "hi")
    words, t = [], 0.3
    for w in text.split():
        words.append({"w": w, "s": round(t, 2), "e": round(t + 0.36, 2)})
        t += 0.42
    return director.build_spec(sc, {"default_language": "hi"}, kids, "hi", [(0.3, t)], words, t + 3, 2, "16:9", "x",
                               size=(320, 180), fps=12)


here = place_spec("मंदिर का आँगन, सुबह", "यह मंदिर बहुत पुराना और सुंदर है")
check("in the temple, naming it turns the camera to it", any(s["kind"] == "landmark" and s.get("at") for s in here["shots"])
      and not [p for p in here["story"]["props"] if p["name"].startswith("place_")])
away = place_spec("गाँव की गली, सुबह", "देखो वहाँ दूर एक मंदिर है")
far = [p for p in away["story"]["props"] if p["name"] == "place_temple"]
check("in the village, a temple named appears far off, with a shot of it", far and far[0]["how"] == "far"
      and any(s["kind"] == "landmark" and s.get("target") == far[0]["id"] for s in away["shots"]))
inside = place_spec("रसोई", "कल हम मंदिर जाएँगे", "चिंटू")
check("indoors it is a thought bubble", [p["how"] for p in inside["story"]["props"] if p["name"] == "place_temple"] == ["bubble"])
if worker.available():
    with worker.Browser() as b:
        ok = b.snapshot(away, 2.0, data / "far_temple.jpg") and b.snapshot(here, 1.5, data / "temple_landmark.jpg")
        every = {"w": 640, "h": 360, "fps": 12, "duration": 3, "seed": 2, "fov": 46, "world": {"preset": "field", "mood": "day"},
                 "cast": [], "lines": [], "words": [], "actions": [], "emotions": [], "shots": [{"kind": "wide", "t0": 0, "t1": 3}],
                 "story": {"props": [{"id": f"p{i}", "name": "place_" + n, "how": "far", "t0": 0, "t1": 3, "x": -30 + i * 4, "z": -22}
                                     for i, (n, _r, _k) in enumerate(story.PLACES)], "fx": [], "looks": []}}
        ok = ok and b.snapshot(every, 1.5, data / "all_places.jpg")
    check(f"all {len(story.PLACES)} places build and render", ok)

# Color + size modifiers & character-mention reaction shots
pb = story.find_cues([{"speaker": "Narrator", "text": "गुलाबी केला और बड़ा सुनहरा ताज"}], [(0.0, 4.0)],
                     [{"w": "गुलाबी", "s": 0.4, "e": 0.8}, {"w": "केला", "s": 0.9, "e": 1.3},
                      {"w": "बड़ा", "s": 1.8, "e": 2.1}, {"w": "सुनहरा", "s": 2.2, "e": 2.5}, {"w": "ताज", "s": 2.6, "e": 3.0}], 6.0)
check("pink banana ('गुलाबी केला') gets pink color override",
      any(c["name"] == "banana" and c.get("color") == 0xff69b4 for c in pb))
check("big golden crown ('बड़ा सुनहरा ताज') gets scale and gold color",
      any(c["name"] == "crown" and c.get("color") == 0xf2c14e and c.get("scale") == 1.45 for c in pb))

sc_react = {"setting": "village, morning",
            "lines": [{"speaker": "Chiku", "text": "What a lovely morning in the village!"},
                      {"speaker": "Chiku", "text": "Look at Pinky running over there!"},
                      {"speaker": "Pinky", "text": "I am coming!"}]}
words_react = [{"w": "lovely", "s": 0.6, "e": 1.0}, {"w": "Look", "s": 4.5, "e": 4.8},
               {"w": "Pinky", "s": 5.0, "e": 5.4}, {"w": "I", "s": 7.5, "e": 7.8}]
sp_react = director.build_spec(sc_react, {"default_language": "en", "characters": [{"name": "Chiku"}, {"name": "Pinky"}]},
                               kids, "en", [(0.4, 2.8), (3.0, 7.2), (7.4, 9.5)], words_react, 10.0, 2, "16:9", "react",
                               size=(320, 180), fps=12)
# (plan 20 part A: a name said is no longer a cut to that person — it made a flurry of short shots; long, steady
# shots now, see tests/test_realism.py)
check("mentioning a character does not cut away to them just for the name",
      not any(s.get("named") for s in sp_react["shots"])
      and not any(s["kind"] == "close" and s.get("target") == "pinky" and 4.9 <= s["t0"] <= 5.2 for s in sp_react["shots"]))
check("the real film look is the default", sp_react.get("render_style") == "cinematic")
sp_toon = director.build_spec(sc_react, {"default_language": "en", "look": "toon", "characters": [{"name": "Chiku"}, {"name": "Pinky"}]},
                              kids, "en", [(0.4, 2.8), (3.0, 7.2), (7.4, 9.5)], words_react, 10.0, 2, "16:9", "react",
                              size=(320, 180), fps=12)
check("a series can choose the toon look", sp_toon.get("render_style") == "toon")

# ---------------------------------------------------------------- Stage 1 (plan 14): what was wrong on screen


def spec_for(lines, chars, total=None, words=None, seed="s1"):
    """A scene from (speaker, text, emotion) lines, each 3 s long, with every word timed."""
    spans, ws, t = [], [], 0.5
    for sp, text, _e in lines:
        n = len(text.split())
        spans.append((t, t + max(2.5, n * 0.35)))
        ws += [{"w": w, "s": t + k * 0.35, "e": t + k * 0.35 + 0.3} for k, w in enumerate(text.split())]
        t = spans[-1][1] + 0.4
    sc = {"setting": "jungle", "lines": [{"speaker": sp, "text": tx, "emotion": e} for sp, tx, e in lines]}
    return director.build_spec(sc, {"default_language": "hi", "characters": chars}, kids, "hi", spans, words or ws,
                               total or t + 2.0, 1, "16:9", seed, size=(320, 180), fps=12)


jj = [{"name": "Balu", "species": "Sloth Bear"}, {"name": "Chiki", "species": "Langur Monkey"},
      {"name": "Tinku", "species": "Elephant Calf"}]
happy = spec_for([("Balu", "वाह! कितना मज़ा आया!", "happy"), ("Chiki", "हाँ! बहुत मज़ा आया!", "excited"),
                  ("Tinku", "वाह! चलो फिर से खेलें!", "excited")], jj)
jumps = [a for a in happy["actions"] if a["type"] == "jump"]
check("a happy ending is one short celebration, not everyone jumping to the end",
      len(jumps) <= 1 and all(a["t1"] - a["t0"] <= 1.3 for a in jumps))
check("happy hops at most twice in a scene, once each",
      len([a for a in happy["actions"] if a["type"] == "bounce"]) <= 2)

narr = spec_for([("Narrator", "जंगल में सुबह हो चुकी थी और सूरज की किरणें पेड़ों से छनकर आ रही थीं।", ""),
                 ("Balu", "चलो दोस्तों!", "happy"),
                 ("Narrator", "तीनों दोस्त नदी की ओर चल पड़े जहाँ पानी कल कल बह रहा था।", "")], jj, seed="n2")
n_lines = [l for l in narr["lines"] if l["who"] is None]
n_shots = [s for s in narr["shots"] if any(l["s"] - 0.2 <= s["t0"] <= l["e"] for l in n_lines)]
check("narration shows the place (a sweep, a rise, the main view, or travelling with them on a journey), not people posing",
      n_shots and all(s["kind"] in ("scenic", "high", "landmark", "establish", "insert", "sky", "close",
                                    "track_side", "track_lead", "track_dest") for s in n_shots)
      and not any(s["kind"] in ("wide", "two", "ots") for s in n_shots if s["t0"] > 3.3))
check("nobody poses (thinking, looking around) while the narrator speaks",
      not [a for a in narr["actions"] if a["type"] in ("think", "look_around")])

blue = story.find_cues([{"speaker": "Narrator", "text": "पेड़ से नीली चमक निकलने लगी"}], [(0, 3)],
                       [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate("पेड़ से नीली चमक निकलने लगी".split())], 6)
check("'नीली चमक' (blue sparkle) is blue", any(c["name"] == "sparkles" and c.get("color") == 0x3498db for c in blue))
merged = story.find_cues([{"speaker": "Balu", "text": "बिल्कुल गुलाबी केले लटक रहे हैं", "show": [{"thing": "banana"}]}], [(0, 4)],
                         [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate("बिल्कुल गुलाबी केले लटक रहे हैं".split())], 8)
check("the script asked for 'banana' and the line says 'गुलाबी केले': the bananas are pink",
      [c.get("color") for c in merged if c["name"] == "banana"] == [0xff69b4])
check("'केलों' (of the bananas) is bananas", cues("उन चमकीले गुलाबी केलों को देखने लगे")[:1] == [("banana", "drop")]
      or any(n == "banana" for n, _h in cues("उन चमकीले गुलाबी केलों को देखने लगे")))
check("a colour said after the thing counts too ('केले बिल्कुल गुलाबी')",
      any(c["name"] == "banana" and c.get("color") == 0xff69b4 for c in story.find_cues(
          [{"speaker": "Balu", "text": "ये केले बिल्कुल गुलाबी हैं"}], [(0, 3)],
          [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate("ये केले बिल्कुल गुलाबी हैं".split())], 6)))

named = spec_for([("Balu", "अरे चिकी भाई, ज़रा इस पेड़ को तो देखो!", "excited"), ("Chiki", "क्या हुआ बालू भाई?", "curious"),
                  ("Balu", "यह किसी शरारती बंदर की करतूत है!", "happy")], jj, seed="m3")
# (plan 20 part A: a name said no longer cuts to that person; who a word names is still known — the narration acts it)
jj_cast = [{"id": "balu", "name": "Balu", "kind": "sloth bear"}, {"id": "chiki", "name": "Chiki", "kind": "langur monkey"},
           {"id": "tinku", "name": "Tinku", "kind": "elephant calf"}]
check("'चिकी' in Hindi is Chiki", (director._who_is_named("चिकी", jj_cast, "balu") or {}).get("id") == "chiki"
      and not [s for s in named["shots"] if s.get("named")])
check("'बंदर' (monkey) is Chiki the langur, the monkey of the cast",
      (director._who_is_named("बंदर", jj_cast, "balu") or {}).get("id") == "chiki")
check("and no second monkey appears", not [p for p in named["story"]["props"] if p["name"] == "monkey"])
check("a monkey is still shown when nobody in the scene is one",
      any(p["name"] == "monkey" for p in spec_for([("Balu", "देखो वहाँ एक बंदर बैठा है!", "surprised"),
                                                   ("Tinku", "हाँ!", "happy")], [jj[0], jj[2]], seed="m4")["story"]["props"]))
check("names meet across spellings", director._skeleton("Pinky") == director._skeleton("पिंकी")
      and director._skeleton("Kabeer") == director._skeleton("कबीर") and director._skeleton("Chiki") == director._skeleton("चिकी"))
# ---------------------------------------------------------------- Stage 3 (plan 14): the script writes the acting
from studio.anim3d import acting  # noqa: E402
from studio import storyteller  # noqa: E402
L3 = [("Narrator", "चिकी दौड़कर बालू के पास गया।", ""), ("Chiki", "बालू भाई, देखो ये गुलाबी केले!", "excited"),
      ("Balu", "वाह! कितने सुंदर हैं।", "happy"), ("Tinku", "मैं जा रहा हूँ, अलविदा!", "happy")]
spans3, ws3, t = [], [], 0.5
for _sp, text, _e in L3:
    n = len(text.split())
    spans3.append((t, t + max(2.5, n * 0.4)))
    ws3 += [{"w": w, "s": t + k * 0.4, "e": t + k * 0.4 + 0.35} for k, w in enumerate(text.split())]
    t = spans3[-1][1] + 0.4
sc3 = {"setting": "jungle", "set": {"kit": "jungle"},
       "setup": {"things": [{"thing": "banana", "color": "pink", "count": 3, "where": "right"}, {"thing": "spaceship laser", "where": "left"}],
                 "start": [{"who": "Tinku", "where": "left"}, {"who": "Balu", "where": "right"}]},
       "lines": [
           {"speaker": "Narrator", "text": L3[0][1], "do": [{"who": "Chiki", "act": "walk_to", "target": "Balu", "at": "दौड़कर"}]},
           {"speaker": "Chiki", "text": L3[1][1], "emotion": "excited", "do": [{"who": "Chiki", "act": "points", "target": "banana", "at": "देखो"}],
            "camera": {"shot": "thing", "on": "banana"}, "react": [{"who": "Tinku", "face": "amazed", "to": "Chiki", "at": "गुलाबी"}]},
           {"speaker": "Balu", "text": L3[2][1], "emotion": "happy", "do": [{"who": "Balu", "act": "eat", "target": "banana"}],
            "camera": {"shot": "close", "on": "Balu"}},
           {"speaker": "Tinku", "text": L3[3][1], "emotion": "happy", "do": [{"who": "Tinku", "act": "leave", "at": "अलविदा"}]}]}
sp3 = director.build_spec(sc3, {"default_language": "hi", "characters": jj}, kids, "hi", spans3, ws3, t + 3.0, 2, "16:9", "act3",
                          size=(320, 180), fps=12)
cast3 = {c["id"]: c for c in sp3["cast"]}
check("the script's setup: three pink bananas stand on the right from the start",
      len([p for p in sp3["story"]["props"] if p["name"] == "banana" and p["how"] == "set" and p["t0"] == 0
           and p.get("color") == 0xff69b4]) == 3)
check("a line naming a thing already in the place cuts to it, and adds no second one",
      len([p for p in sp3["story"]["props"] if p["name"] == "banana"]) == 3
      and any(s["kind"] == "insert" and s["target"].startswith("set0") for s in sp3["shots"]))
check("where the script says they start: Tinku on the left, Balu on the right",
      cast3["tinku"]["x"] < cast3["chiki"]["x"] < cast3["balu"]["x"])
check("the narrator's 'Chiki ran up to Balu' makes Chiki walk to Balu at that word",
      any(w["kind"] == "move" and abs(w["t0"] - (ws3[1]["s"] + 0.1)) < 0.6 for w in cast3["chiki"]["walk"]))
check("'points' becomes the point gesture, at the word 'देखो'",
      any(a["who"] == "chiki" and a["type"] == "point" and abs(a["t0"] - next(w["s"] for w in ws3 if w["w"] == "देखो")) < 0.05 for a in sp3["actions"]))
check("a reaction: Tinku amazed (surprised face), looking at Chiki",
      any(e["who"] == "tinku" and e["emo"] == "surprised" for e in sp3["emotions"])
      and any(lk.get("who") == ["tinku"] and "at" in lk for lk in sp3["story"]["looks"]))
check("the camera the script asked for: a close-up on Balu on his line",
      any(s["kind"] == "close" and s.get("target") == "balu" and s.get("asked") for s in sp3["shots"]))
check("'leave' becomes walking out, and Tinku is gone after", cast3["tinku"]["hide"] is not None)
check("what cannot be done is noted, not faked: a thing with no design; eating is acted now (Stage 5)",
      not any("eat" in d for d in sp3["acting"]["dropped"]) and any("spaceship laser" in d for d in sp3["acting"]["dropped"]))
check("the script writer is shown exactly what can be acted", all(k in acting.prompt_text() for k in acting.ACTS)
      and "FACES" in acting.prompt_text() and "CAMERA SHOTS" in acting.prompt_text())
from unittest.mock import patch  # noqa: E402
from studio import ai, usage  # noqa: E402
check("the main script stays quick: words only, the acting comes after, scene by scene",
      "do" not in str(storyteller.SCRIPT_SCHEMA) and all(k in str(storyteller.ACTING_SCHEMA) for k in ("do", "camera", "react", "setup")))
check("a scene with no lines gets no acting call", "error" in storyteller.write_acting("none", {"lines": []}))
fake = {"setup": {"things": [{"thing": "banana", "color": "pink", "count": 2, "where": "right"}], "start": [{"who": "Chiki", "where": "left"}]},
        "lines": [{"i": 1, "do": [{"who": "Chiki", "act": "point", "target": "banana", "at": "देखो"}], "camera": {"shot": "close", "on": "Chiki"}},
                  {"i": 9, "do": [{"who": "Balu", "act": "wave"}]}]}
seen_prompt = {}
with patch.object(ai, "models", return_value=["m"]),         patch.object(usage, "studio_call", side_effect=lambda m, p, *a, **k: seen_prompt.setdefault("p", p) and fake):
    got = storyteller.write_acting("none", {"setting": "jungle", "lines": [
        {"speaker": "Narrator", "text": "जंगल में सुबह थी।"}, {"speaker": "Chiki", "text": "देखो, गुलाबी केले!"}]})
check("a scene's acting lands on its own lines; a line number that does not exist is ignored",
      got["lines"][1]["do"][0]["act"] == "point" and got["lines"][1]["camera"]["shot"] == "close"
      and "do" not in got["lines"][0] and got["setup"]["things"][0]["thing"] == "banana")
check("the acting request shows only what the 3D studio can do, with the numbered lines",
      "walk_in" in seen_prompt["p"] and "0. Narrator:" in seen_prompt["p"] and "1. Chiki:" in seen_prompt["p"])
check("old scripts without acting still work the same way", director.build_spec(
    {"setting": "jungle", "lines": [{"speaker": "Balu", "text": "चलो!"}]}, {"default_language": "hi", "characters": jj},
    kids, "hi", [(0.3, 2.0)], [], 3.0, 1, "16:9", "old", size=(320, 180), fps=12)["acting"] == {"done": [], "dropped": []})
# ---------------------------------------------------------------- Stage 4 (plan 14): things kept in place, the camera
from studio import memory  # noqa: E402
from studio.anim3d import props as vaultmod  # noqa: E402


def timed(lines_):
    sp, ws, t = [], [], 0.5
    for _s, text in lines_:
        n = len(text.split())
        sp.append((t, t + max(3.4, n * 0.42)))
        ws += [{"w": w, "s": t + k * 0.42, "e": t + k * 0.42 + 0.35} for k, w in enumerate(text.split())]
        t = sp[-1][1] + 0.4
    return sp, ws, t


S4 = [("Narrator", "पेड़ पर तीन गुलाबी केले लटक रहे हैं और हवा से वे हिलने लगे।"),
      ("Chiki", "अरे देखो! एक नारियल गिर गया! वाह, यह तो कमाल है सब देखो!"),
      ("Balu", "मेरे हाथ में यह सुनहरी चाबी है, चलो दोस्तों खज़ाना ढूँढते हैं।")]
sp4, ws4, t4 = timed(S4)
sc4 = {"setting": "jungle", "set": {"kit": "jungle"}, "lines": [{"speaker": a, "text": b, "emotion": "excited"} for a, b in S4]}
spec4 = director.build_spec(sc4, {"default_language": "hi", "characters": jj}, kids, "hi", sp4, ws4, t4 + 2, 3, "16:9", "s4",
                            size=(320, 180), fps=12)
pr4 = spec4["story"]["props"]
bananas = [p for p in pr4 if p["name"] == "banana"]
check("'पेड़ पर तीन गुलाबी केले लटक रहे': three pink bananas hang on the tree from the start",
      len(bananas) == 3 and all(p["how"] == "hang" and p["t0"] == 0 and p.get("color") == 0xff69b4 for p in bananas))
check("'हिलने लगे': they sway from that word", all(any(e["do"] == "sway" for e in p.get("events", [])) for p in bananas))
check("'नारियल गिर गया': the coconut falls at 'गिर'", any(p["name"] == "coconut" and any(e["do"] == "fall" for e in p.get("events", []))
                                                       for p in pr4))
check("'मेरे हाथ में … चाबी': the key is in Balu's hand", any(p["name"] == "key" and p["how"] == "hand" and p["who"] == "balu" for p in pr4))
# (plan 20 part A: "सब", "दोस्तों" no longer cut to a wide group shot at the word — it made a flurry of short shots)
check("'सब देखो', 'चलो दोस्तों': no cut away just for the word", not any(s.get("group") for s in spec4["shots"]))
R7 = [("Balu", "चलो आज का दिन शुरू करते हैं।"), ("Chiki", "अरे वाह! मैंने आज पहली बार इतना बड़ा इंद्रधनुष देखा, कितना सुंदर है!"),
      ("Balu", "हाँ, सच में बहुत सुंदर है।")]
sp7, ws7, t7 = timed(R7)
# (plan 20 part A: a listener's reaction shot is for a real surprise or fright, not every excited line)
spec7 = director.build_spec({"setting": "jungle", "lines": [{"speaker": a, "text": b, "emotion": "surprised"} for a, b in R7]},
                            {"default_language": "hi", "characters": jj}, kids, "hi", sp7, ws7, t7 + 1, 2, "16:9", "s7",
                            size=(320, 180), fps=12)
spk7 = {round(l["e"], 2): l["who"] for l in spec7["lines"]}
check("a surprising line ends on a listener's reaction (not the speaker's face)",
      any(s.get("react") and s["kind"] == "close" and s["target"] != spk7.get(round(s["t1"], 2)) for s in spec7["shots"]))
talking = [s for s in spec4["shots"] if s["kind"] in ("close", "ots", "two", "wide") and not s.get("narr")]
# (plan 20 part A: talking shots hold 5-8 seconds and never more than about 11)
check("no shot of people talking lasts more than 11 seconds", all(s["t1"] - s["t0"] <= 11.1 for s in talking))

# the Prop Vault (the library checks use the real model library when this machine has it)
from studio.anim3d import models as libmod  # noqa: E402
_real = Path("data/assets/models/lib/models.json")
HAVE_LIB = _real.is_file()
if HAVE_LIB:
    libmod.LIB, libmod.CATALOG = _real.parent, _real
    libmod.catalog.cache_clear()
check("a thing in the library is found by its name ('old wooden barrel' → a barrel model)",
      not HAVE_LIB or (vaultmod.library_match("old wooden barrel") or "").endswith("/barrel"))
check("a thing the library does not have is not matched to something else", vaultmod.library_match("magic basket") is None)
vsid = memory.create_series("Vault Test", default_language="hi")["id"]
# (a conch: not a built-in thing, not in the model library; the basket this used before is now built in)
basket = {"name": "conch", "words": ["conch", "शंख", "शंखों"], "size": 0.6,
          "parts": [{"shape": "cylinder", "size": [0.4, 0.3, 0.35], "pos": [0, 0.18, 0], "color": "#a0703a"},
                    {"shape": "torus", "size": [0.3, 0.03], "pos": [0, 0.5, 0], "color": "#7a5228"}]}
asked4 = []
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(usage, "studio_call", side_effect=lambda m, p, *a, **k: asked4.append(p) or basket):
    added = vaultmod.prepare(vsid, {"scenes": [{"setup": {"things": [{"thing": "conch"}, {"thing": "banana"}, {"thing": "barrel"}]}}]})
vs = memory.get_series(vsid)
by = {p["id"]: p for p in vs.get("props", [])}
check("a new thing is designed by the AI from shapes, with its Hindi words, and kept in the series",
      "conch" in by and by["conch"].get("recipe") and "शंख" in by["conch"]["words"] and len(asked4) == (1 if HAVE_LIB else 2))
check("a built-in thing needs no design, and a library thing gets its model",
      "banana" not in by and (not HAVE_LIB or by.get("barrel", {}).get("model", "").endswith("/barrel")))
lines5 = [("Balu", "देखो उस शंख में क्या है?")]
sp5, ws5, t5 = timed(lines5)
spec5 = director.build_spec({"setting": "jungle", "lines": [{"speaker": "Balu", "text": lines5[0][1]}]},
                            dict(vs, characters=jj), kids, "hi", sp5, ws5, t5 + 1, 1, "16:9", "s5", size=(320, 180), fps=12)
check("saying 'शंख' shows the series' own conch, built from its shapes",
      any(p["name"] == "vault:conch" and p.get("recipe") for p in spec5["story"]["props"]))

# things stay: what a scene left in its place is there in the next scene in that place
carry = [{"name": "banana", "how": "hang", "x": 3, "z": -1, "color": 0xff69b4}]
spec6 = director.build_spec({"setting": "jungle", "_carry": carry, "lines": [{"speaker": "Balu", "text": "चलो!"}]},
                            {"default_language": "hi", "characters": jj}, kids, "hi", [(0.3, 2.0)], [], 3.0, 2, "16:9", "s6",
                            size=(320, 180), fps=12)
check("what the scene before left in this place still stands there",
      any(p["name"] == "banana" and p["how"] == "hang" and p["t0"] == 0 for p in spec6["story"]["props"]))
import json as _json  # noqa: E402
sf = data / "left.scene.json"
sf.write_text(_json.dumps({"story": {"props": [{"name": "banana", "how": "drop", "x": 1, "z": 1},
                                               {"name": "kite", "how": "fly", "x": 0, "z": 0, "events": [{"t": 1, "do": "fly_off"}]},
                                               {"name": "place_temple", "how": "far", "x": 9, "z": -20}]}}), encoding="utf-8")
check("a made scene leaves its things (not ones that flew off or far-off places)",
      [p["name"] for p in production._left_in_place(sf)] == ["banana"])

if worker.available():
    import os as _os  # noqa: E402
    real_lib = Path("data/assets/models/lib/models.json")
    with worker.Browser() as b:
        ok4 = b.snapshot(spec4, 0.8, data / "s4_hang.jpg") and b.snapshot(spec4, sp4[1][0] + 1.0, data / "s4_fall.jpg") \
            and b.snapshot(spec5, 1.2, data / "s5_basket.jpg") and b.snapshot(spec4, sp4[2][0] + 0.8, data / "s4_hand.jpg")
    check("hanging, falling, held and AI-designed things render", ok4)

# ---------------------------------------------------------------- what an episode talked about but did not show (29 Nov)
from studio.anim3d import sets as setsmod  # noqa: E402
gsid = memory.create_series("Gaps", default_language="hi")["id"]
memory.register_location(gsid, {"name": "फूलों से भरी पहाड़ी और बहती नदी के पास", "kit": "mountain"})
gs = memory.get_series(gsid)
river_sc = {"setting": "river", "set": {"kit": "river", "location_name": "फूलों से भरी पहाड़ी और बहती नदी के पास"}}
check("a place remembered from an earlier script does not hide this script's river",
      setsmod.scene_set(river_sc, kids, gs, 1)["preset"] == "river")
locs = gs["locations"]
locs[0]["edited"] = True
check("but a place YOU fixed always wins", setsmod.scene_set(river_sc, kids, dict(gs, locations=locs), 1)["preset"] == "mountain")
D = [("Narrator", "पुराने लकड़ी के दरवाज़े के सामने सब खड़े थे।"), ("Tara", "देखो, दरवाज़ा अपने आप खुल गया!")]
spd, wsd, td = timed(D)
specd = director.build_spec({"setting": "पुराने लकड़ी के दरवाज़े के सामने", "set": {"kit": "garden"},
                             "lines": [{"speaker": a, "text": b} for a, b in D]}, {"default_language": "hi", "characters": jj},
                            kids, "hi", spd, wsd, td + 1, 2, "16:9", "door", size=(320, 180), fps=12)
doors = [p for p in specd["story"]["props"] if p["name"] == "door"]
check("a door named in the setting stands in the place from the start, only one", len(doors) == 1 and doors[0]["t0"] == 0)
check("'दरवाज़ा … खुल गया': the door opens at that word",
      any(e["do"] == "open" for p in specd["story"]["props"] if p["name"] == "door" for e in p.get("events", [])) or
      any(s.get("target") == doors[0]["id"] for s in specd["shots"]))
B = [("Chiki", "चलो नाव में बैठकर नदी पार करते हैं!")]
spb, wsb, tb = timed(B)
specb = director.build_spec({"setting": "river", "set": {"kit": "river"}, "lines": [{"speaker": "Chiki", "text": B[0][1]}]},
                            {"default_language": "hi", "characters": jj}, kids, "hi", spb, wsb, tb + 1, 2, "16:9", "boat",
                            size=(320, 180), fps=12)
check("a boat by the river floats on the water", any(p["name"] == "boat" and p["z"] <= -6 for p in specb["story"]["props"]))
six = [{"name": n, "species": "Kid"} for n in ("A1", "B2", "C3", "D4", "E5", "F6")]
spec6c = director.build_spec({"setting": "garden", "lines": [{"speaker": c["name"], "text": "हाँ!"} for c in six]},
                             {"default_language": "hi", "characters": six}, kids, "hi",
                             [(0.3 + k * 1.2, 1.2 + k * 1.2) for k in range(6)], [], 8.0, 1, "16:9", "six", size=(320, 180), fps=12)
check("six characters can be in one scene", len(spec6c["cast"]) == 6)

# ---------------------------------------------------------------- Stage 5 (plan 14): acting with things
S5 = [("Narrator", "चिकी पेड़ से एक केला तोड़ता है।"), ("Chiki", "बालू भाई, ये लो केला!"),
      ("Balu", "धन्यवाद! मैं इसे खाता हूँ।"), ("Narrator", "धीरे धीरे रात हो गई।")]
sp5, ws5, t5 = timed(S5)
sc5 = {"setting": "jungle", "set": {"kit": "jungle"}, "lines": [
    {"speaker": "Narrator", "text": S5[0][1], "do": [{"who": "Chiki", "act": "pick", "target": "banana", "at": "तोड़ता"}]},
    {"speaker": "Chiki", "text": S5[1][1], "do": [{"who": "Chiki", "act": "give", "target": "Balu", "at": "लो"}]},
    {"speaker": "Balu", "text": S5[2][1], "do": [{"who": "Balu", "act": "eat", "target": "banana", "at": "खाता"}]},
    {"speaker": "Narrator", "text": S5[3][1]}]}
spec5b = director.build_spec(sc5, {"default_language": "hi", "characters": jj}, kids, "hi", sp5, ws5, t5 + 3, 2, "16:9", "s5",
                             size=(320, 180), fps=12)
ban = [p for p in spec5b["story"]["props"] if p["name"] == "banana"]
c5 = {c["id"]: c for c in spec5b["cast"]}
check("'picks a banana from the tree': one banana, hanging on a tree", len(ban) == 1 and ban[0]["how"] == "hang")
st = ban[0].get("states") or []
check("it goes to Chiki's hand, then to Balu's", [s.get("who") for s in st if s["how"] == "hand"][:2] == ["chiki", "balu"])
check("Chiki walks over to the tree before picking",
      any(w["kind"] == "move" for w in c5["chiki"]["walk"]) and any(a["type"] == "reach_up" and a["who"] == "chiki"
                                                                   for a in spec5b["actions"]))
check("both hold out a hand to give and take", {a["who"] for a in spec5b["actions"] if a["type"] == "give"} == {"chiki", "balu"})
check("Balu eats it: the eat pose, and the banana is eaten",
      any(a["type"] == "eat" and a["who"] == "balu" for a in spec5b["actions"])
      and any(e["do"] == "eaten" for e in ban[0].get("events", [])))
check("'रात हो गई': night falls at that line", any(e["to"] == "night" and e["t"] >= sp5[3][0] - 0.1 for e in spec5b["time_events"]))
check("nothing asked was dropped", not spec5b["acting"]["dropped"])

S6 = [("Narrator", "तारा दरवाज़ा खोलती है और अंदर आती है।"), ("Tara", "नमस्ते सबको!"), ("Narrator", "फिर बालू दरवाज़े से बाहर चला गया।")]
sp6, ws6, t6 = timed(S6)
sc6 = {"setting": "garden", "set": {"kit": "garden"}, "setup": {"things": [{"thing": "door", "where": "back"}]}, "lines": [
    {"speaker": "Narrator", "text": S6[0][1], "do": [{"who": "Tara", "act": "enter_through", "target": "door", "at": "खोलती"}]},
    {"speaker": "Tara", "text": S6[1][1]},
    {"speaker": "Narrator", "text": S6[2][1], "do": [{"who": "Balu", "act": "exit_through", "target": "door", "at": "बाहर"}]}]}
jt = jj + [{"name": "Tara", "species": "Kid"}]
spec6d = director.build_spec(sc6, {"default_language": "hi", "characters": jt}, kids, "hi", sp6, ws6, t6 + 3, 2, "16:9", "s5d",
                             size=(320, 180), fps=12)
door = next(p for p in spec6d["story"]["props"] if p["name"] == "door")
c6 = {c["id"]: c for c in spec6d["cast"]}
win = next((w for w in c6["tara"]["walk"] if w["kind"] == "in"), None)
check("Tara comes in through the door: her walk starts behind it", win and abs(win["pts"][0][0] - door["x"]) < 0.1
      and win["pts"][0][1] < door["z"])
check("the door opens as she comes in", any(e["do"] == "open" for e in door.get("events", [])))
wout = next((w for w in c6["balu"]["walk"] if w["kind"] == "out"), None)
check("Balu goes out through it: his walk ends behind the door", wout and abs(wout["pts"][-1][0] - door["x"]) < 0.1
      and wout["pts"][-1][1] < door["z"])

S7 = [("Narrator", "बालू और चिकी नाव में बैठ गए।"), ("Chiki", "चलो, नदी पार करते हैं!")]
sp7, ws7, t7 = timed(S7)
sc7 = {"setting": "river", "set": {"kit": "river"}, "lines": [
    {"speaker": "Narrator", "text": S7[0][1], "do": [{"who": "Balu", "act": "board", "target": "boat", "at": "नाव"},
                                                    {"who": "Chiki", "act": "board", "target": "boat", "at": "बैठ"}]},
    {"speaker": "Chiki", "text": S7[1][1], "do": [{"who": "Chiki", "act": "row", "at": "पार"}]}]}
spec7b = director.build_spec(sc7, {"default_language": "hi", "characters": jj}, kids, "hi", sp7, ws7, t7 + 4, 2, "16:9", "s5b",
                             size=(320, 180), fps=12)
boats = [p for p in spec7b["story"]["props"] if p["name"] == "boat"]
check("one boat, on the river's water", len(boats) == 1 and boats[0]["z"] <= -6)
check("both get into it, in two seats",
      sorted((r["who"], r["seat"]) for r in spec7b["rides"]) == [("balu", 0), ("chiki", 1)])
check("rowing: the row pose, and the boat sails off", any(a["type"] == "row" for a in spec7b["actions"])
      and any(e["do"] == "sail" for e in boats[0].get("events", [])))
if worker.available():
    with worker.Browser() as b:
        ok5 = b.snapshot(spec5b, sp5[0][0] + 1.6, data / "s5_pick.jpg") and b.snapshot(spec5b, sp5[3][1], data / "s5_night.jpg") \
            and b.snapshot(spec6d, sp6[0][1], data / "s5_door.jpg") and b.snapshot(spec7b, t7 + 2, data / "s5_row.jpg")
    check("picking, night, the door and rowing render", ok5)

# ---------------------------------------------------------------- Stage 5b (plan 14): the Motion Vault
import math as _math  # noqa: E402
from studio import ai as _ai, usage as _usage  # noqa: E402
from studio.anim3d import motions  # noqa: E402

raw = {"name": "salute", "seconds": 9, "keys": [{"at": 1.0, "arm_r_raise": 400, "head_nod": -10, "elbow": 30},
                                               {"at": 0.4, "arm_r_raise": 120, "arm_r_out": 40}]}
cl = motions.clean(raw)
check("a movement is made safe: angles clamped, in radians, unknown joints dropped",
      abs(cl["keys"][2]["arm_r_raise"] - _math.radians(175)) < 1e-3 and "elbow" not in cl["keys"][2])
check("its keys in time order, from rest at 0 to rest at its end, length kept within 6 s",
      [k["at"] for k in cl["keys"]] == [0.0, 0.4, 1.0, 6.0] and cl["seconds"] == 6.0 and len(cl["keys"][0]) == 1)
check("cleaning it again changes nothing", motions.clean(cl)["keys"] == cl["keys"])

calls = []


def _fake_call(model, prompt, schema, purpose, where=None, **kw):
    calls.append(purpose)
    return ({"name": "pour", "seconds": 2.0, "words": ["pour", "डालना", "डालती"],
             "keys": [{"at": 0.0}, {"at": 0.6, "arm_r_raise": 80, "lean": 15}, {"at": 1.4, "arm_r_raise": 80, "tilt": 10},
                      {"at": 2.0}]}, 10, 10)


_real = (_ai.ready, _ai.models, _usage.studio_call)
_ai.ready, _ai.models, _usage.studio_call = (lambda: True), (lambda: ["fake"]), _fake_call
try:
    P = [("Meera", "मैं पौधों में पानी डालती हूँ।")]
    spP, wsP, tP = timed(P)
    scP = {"setting": "garden", "set": {"kit": "garden"}, "lines": [
        {"speaker": "Meera", "text": P[0][1], "do": [{"who": "Meera", "act": "pours", "at": "डालती"}]}]}
    jm = [{"name": "Meera", "species": "Kid"}, {"name": "Balu", "species": "Sloth Bear"}]
    before = director.build_spec(scP, {"default_language": "hi", "characters": jm}, kids, "hi", spP, wsP, tP + 1, 2,
                                 "16:9", "pour0", size=(320, 180), fps=12)
    check("a new action before it is learned: listed, not faked",
          any("pour" in d and "learned" in d for d in before["acting"]["dropped"]))
    check("hand-made actions are never designed again", motions.design("pick") is None and motions.design("waves") is None)
    learned = motions.prepare({"scenes": [scP]}, "hi", "test")
    check("before the episode is made, the new action is designed once and kept", learned == ["pour"] and calls == ["Studio: design a movement"])
    check("the second time it is not designed again (no AI call)", motions.prepare({"scenes": [scP]}, "hi") == [] and len(calls) == 1)
    check("the learned movement is found by its Hindi word too", (motions.recipe("डालती") or {}).get("name") == "pour")
    after = director.build_spec(scP, {"default_language": "hi", "characters": jm}, kids, "hi", spP, wsP, tP + 1, 2,
                                "16:9", "pour1", size=(320, 180), fps=12)
    mv = [a for a in after["actions"] if a["type"] == "motion"]
    check("then the scene plays it, at its word, for its length",
          len(mv) == 1 and mv[0]["who"] == "meera" and abs((mv[0]["t1"] - mv[0]["t0"]) - 2.0) < 0.05
          and abs(mv[0]["t0"] - next(w["s"] for w in wsP if w["w"].startswith("डालती"))) < 0.05)
    check("and the scene carries its key poses for the 3D engine", "pour" in after["motions"]
          and after["motions"]["pour"]["keys"][1]["arm_r_raise"] > 1.3 and not after["acting"]["dropped"])
    check("a movement can be removed (future episodes only)", motions.forget("pours") and motions.recipe("pour") is None)
    motions.keep(after["motions"]["pour"])
finally:
    _ai.ready, _ai.models, _usage.studio_call = _real
if worker.available():
    with worker.Browser() as b:
        ok5b = b.snapshot(after, mv[0]["t0"] + 0.9, data / "s5b_pour.jpg")
    check("a learned movement renders", ok5b)

# ---------------------------------------------------------------- Stage 5b part 2: the motion library (recorded movements)
from studio.anim3d import motion_library  # noqa: E402
lib: dict = {}   # (filled below when the recordings are on this computer)
_real_src = Path("data/assets/motions/source/quaternius")
if (_real_src / motion_library.FILES[1]).is_file():
    motion_library.SOURCE = _real_src.resolve()   # the downloaded recordings; the library is written to the test's folder
    _real_cmu = Path("data/assets/motions/source/cmu/data")
    if _real_cmu.is_dir():
        motion_library.CMU_SOURCE = _real_cmu.resolve()
    lib = motion_library.build(force=True)
    check("the recorded movements are turned into the Motion Vault's library (40+)", len(lib) >= 40 and motion_library.LIBRARY.is_file())
    ph = lib["talk_on_phone"]
    check("talking on the phone: the right hand up at the ear, the whole time (a loop; the elbow bent up)",
          ph["loop"] and min(k["arm_r_raise"] for k in ph["keys"]) > _math.radians(30) and min(k["elbow_r"] for k in ph["keys"]) > _math.radians(100))
    dr = lib["drink"]
    check("drinking: a hand comes up to the mouth and down again (the arm forward, the elbow bending)",
          max(k.get("arm_l_raise", 0) for k in dr["keys"]) > _math.radians(60) and max(k.get("elbow_l", 0) for k in dr["keys"]) > _math.radians(80)
          and dr["keys"][-1].get("arm_l_raise", 0) < _math.radians(30))
    check("recorded movements keep their many keys (smooth) and play straight between them",
          len(dr["keys"]) > 8 and dr.get("linear") and all(abs(v) <= _math.radians(175) + 1e-6 for k in dr["keys"]
                                                             for j, v in k.items() if j not in ("at", "lift")))
    check("found by English and Hindi words", (motions.recipe("drinks") or {}).get("name") == "drink"
          and (motions.recipe("पीती") or {}).get("name") == "drink" and (motions.recipe("तैरना") or {}).get("name") == "swim")
    if _real_cmu.is_dir():
        check("the CMU recordings add their acted movements (100+ in all)", len(lib) >= 100
              and lib["cry"]["source"].startswith("CMU") and lib["act_like_monkey"]["loop"])
        check("found by the words a script uses: 'रोती' is crying, 'बंदर जैसा' and 'imitate_monkey' act like a monkey",
              (motions.recipe("रोती") or {}).get("name") == "cry" and (motions.recipe("बंदर जैसा") or {}).get("name") == "act_like_monkey"
              and (motions.recipe("imitate_monkey") or {}).get("name") == "act_like_monkey")
        check("no movement starts with the actor standing in a 'T' (arms straight out)",
              not any(r["keys"][0].get("arm_l_out", 0) > _math.radians(65) and r["keys"][0].get("arm_r_out", 0) > _math.radians(65)
                      and abs(r["keys"][0].get("arm_l_raise", 0)) < _math.radians(35) for n, r in lib.items() if n != "airplane"))
    check("no recorded movement hides the face (looking down at most 25 degrees, lean and nod together)",
          all(k.get("lean", 0) + k.get("head_nod", 0) <= _math.radians(25) + 1e-3 or k.get("head_nod", 0) <= 0
              for r in lib.values() for k in r["keys"]))
    check("hand-made actions still win over the library (sit, eat, open stay as they are)",
          motions.builtin("sit") and motions.design("sit") is None)
    calls.clear()
    _ai.ready, _ai.models, _usage.studio_call = (lambda: True), (lambda: ["fake"]), _fake_call
    try:
        D = [("Meera", "मैं पानी पीती हूँ और फिर फ़ोन पर बात करती हूँ।")]
        spD, wsD, tD = timed(D)
        scD = {"setting": "garden", "set": {"kit": "garden"}, "lines": [{"speaker": "Meera", "text": D[0][1], "do": [
            {"who": "Meera", "act": "drinks", "at": "पीती"}, {"who": "Meera", "act": "talk_on_phone", "at": "फ़ोन", "while_talking": True}]}]}
        check("the library is used before the AI: nothing to design", motions.prepare({"scenes": [scD]}, "hi") == [] and calls == [])
    finally:
        _ai.ready, _ai.models, _usage.studio_call = _real
    specD = director.build_spec(scD, {"default_language": "hi", "characters": jm}, kids, "hi", spD, wsD, tD + 1, 2, "16:9",
                                "lib", size=(320, 180), fps=12)
    mvD = {a["name"]: a for a in specD["actions"] if a["type"] == "motion"}
    check("a scene plays recorded movements at their words: drinking, then the phone call",
          set(mvD) == {"drink", "talk_on_phone"} and mvD["drink"]["t0"] < mvD["talk_on_phone"]["t0"]
          and specD["motions"]["drink"].get("linear") and not specD["acting"]["dropped"])
    if worker.available():
        with worker.Browser() as b:
            okL = b.snapshot(specD, mvD["drink"]["t0"] + 0.6, data / "s5b_drink.jpg")
        check("a recorded movement renders", okL)
else:
    print("(skipped the motion library checks: run python -m studio.fetch_assets motions first)")

# ---------------------------------------------------------------- Stage 5b part 5: new kinds of places, designed and kept
from studio.anim3d import places, sets as _sets5  # noqa: E402
VOLCANO = {"base": "lava_land", "words": ["volcano lab", "ज्वालामुखी प्रयोगशाला"], "items": [
    {"thing": "lava rock", "count": 5, "where": "around", "size": 1.6, "parts": [
        {"shape": "sphere", "size": [0.8], "pos": [0, 0.6, 0], "color": "#3a2a2a"},
        {"shape": "cylinder", "size": [0.5, 0.6, 0.12], "pos": [0, 1.25, 0], "color": "#ff5a1f", "glow": True}]},
    {"thing": "volcano", "count": 1, "where": "far", "size": 14, "parts": [
        {"shape": "cone", "size": [6, 10], "pos": [0, 5, 0], "color": "#5a3b2e"},
        {"shape": "sphere", "size": [1.6], "pos": [0, 10, 0], "color": "#ff6a00", "glow": True}]},
    {"thing": "barrel", "count": 3, "where": "left", "size": 1.0},
    {"thing": "glowing crystal", "count": 4, "where": "back", "size": 1.4, "parts": [
        {"shape": "cone", "size": [0.35, 1.3], "pos": [0, 0.65, 0], "color": "#7af0ff", "glow": True}]},
    {"thing": "teapot", "count": 2, "where": "nowhere", "size": 99, "parts": [{"shape": "pyramid", "size": [1], "pos": [0, 0, 0], "color": "#fff"}]}]}
pcalls = []


def _fake_place(model, prompt, schema, purpose, where=None, **kw):
    pcalls.append(purpose)
    return (VOLCANO, 10, 10)


vsid = memory.create_series("Volcano", default_language="hi")["id"]
check("a place a set kit fits is not designed: the river is the river",
      places.known({"setting": "river", "set": {"kit": "river"}}) and places.known({"setting": "a quiet village by the hills"}))
VS = {"setting": "volcano lab", "set": {"kit": "volcano_lab", "location_name": "Volcano Lab"},
      "lines": [{"speaker": "Chiki", "text": "यह ज्वालामुखी की प्रयोगशाला है!"}]}
check("a place none of the 57 kits fits is new", not places.known(VS))
_ai.ready, _ai.models, _usage.studio_call = (lambda: True), (lambda: ["fake"]), _fake_place
try:
    check("before the episode is made, the new place is designed once and kept in the Location Vault",
          places.prepare(vsid, [VS, dict(VS)], "hi") == ["Volcano Lab"] and pcalls == ["Studio: design a place"])
    check("the second time it is not designed again (no AI call)", places.prepare(vsid, [VS], "hi") == [] and len(pcalls) == 1)
finally:
    _ai.ready, _ai.models, _usage.studio_call = _real
vs_ser = memory.get_series(vsid)
vloc = memory.find_location(vs_ser, "Volcano Lab")
vd = vloc["design"]
check("its design is made safe: a real base set, items of known kinds, sizes and counts within reason",
      vd["base"] in _sets5.KITS and len(vd["items"]) == 4 and all(0.3 <= i["size"] <= 12 and 1 <= i["count"] <= 8 for i in vd["items"])
      and all(q["shape"] in ("box", "sphere", "cylinder", "cone", "torus", "capsule") for i in vd["items"] for q in i.get("parts", [])))
check("an item the 3D library has uses its model (the barrel)", any(i["thing"] == "barrel" and i.get("model") for i in vd["items"])
      or not Path("data/assets/models/lib/models.json").is_file())
w1 = _sets5.scene_set(VS, kids, vs_ser, 2)
w2 = _sets5.scene_set(VS, kids, vs_ser, 7)
check("the scene is built on the place's base set, dressed by its design", w1["preset"] == vd["base"] == "lab" and len(w1["design"]) == 12)   # (indoors: no far-away volcano)
check("the dressing never stands where the characters act (the middle of the stage), and stays inside the room",
      not any(abs(d["x"]) < 7 and -3.4 < d["z"] < 6 for d in w1["design"])
      and all(abs(d["x"]) < 11 and d["z"] > -5 for d in w1["design"]))   # (indoors: and inside the room's walls)
check("and it is laid out the same way every time", w1["design"] == w2["design"])
specV = director.build_spec(VS, vs_ser, kids, "hi", [(0.4, 3.0)], [], 4.0, 2, "16:9", "volc", size=(320, 180), fps=12)
check("the scene loads the models the place needs", all(d["model"] in [m["id"] for m in specV["models"]]
                                                       for d in specV["world"]["design"] if d.get("model")))
if worker.available():
    with worker.Browser() as b:
        okV = b.snapshot(dict(specV, shots=[{"kind": "high", "t0": 0, "t1": 9}]), 1.0, data / "s5b_volcano.jpg")
    check("a designed place renders", okV)

# ---------------------------------------------------------------- Step 1 (roadmap; plan 14 Stage 6): living scenes
import asyncio as _asyncio  # noqa: E402
import json as _json  # noqa: E402


def _inside(b, spec, js_list, times=(2.0,)):
    """Set a scene up in the browser and ask it questions (window.peakcutScene), after drawing it at each time."""
    async def go():
        ws, ev = await b._session()
        try:
            await ev("window.setup(" + _json.dumps(spec, ensure_ascii=False) + ")", timeout=120)
            out = []
            for t, js in zip(times, js_list):
                await ev(f"window.renderAt({t})", timeout=60)
                out.append(_json.loads(await ev("(() => { const S = window.peakcutScene(); return JSON.stringify(" + js + "); })()")))
            return out
        finally:
            await ws.close()
    return _asyncio.run(go())


LJ = [{"name": "Meera", "species": "Kid"}, {"name": "Chiki", "species": "Langur Monkey"}]


def life_spec(kit, time, lines, events_text=None, seed="life"):
    spans, words, t = [], [], 0.5
    for sp, text in lines:
        spans.append((t, t + 3.2))
        words += [{"w": w, "s": t + k * 0.4, "e": t + k * 0.4 + 0.35} for k, w in enumerate(text.split())]
        t += 3.6
    sc = {"setting": kit, "set": {"kit": kit, "time": time}, "lines": [{"speaker": a, "text": b} for a, b in lines]}
    return director.build_spec(sc, {"default_language": "hi", "characters": LJ}, formats.get("kids_3d"), "hi", spans, words,
                               t + 1, 2, "16:9", seed, size=(320, 180), fps=12), spans


_jser = {"characters": [{"name": "गुल्लू", "species": "boy", "voice_id": "v-g"}, {"name": "चिंकी", "species": "girl", "voice_id": "v-c"}]}
_jsc = {"setting": "home", "lines": [{"speaker": "गुल्लू और चिंकी", "text": "हाँ दादी!"}], "characters": ["गुल्लू और चिंकी"]}
check("a line said together ('गुल्लू और चिंकी') is the two of them, not a third child, in the first one's voice",
      sorted(c["name"] for c in director._cast_for(_jsc, _jser, formats.get("kids_3d"))) == ["गुल्लू", "चिंकी"]
      and production._voice_for("गुल्लू और चिंकी", {c["name"]: c for c in _jser["characters"]}, formats.get("kids_3d"), "hi")["voice_id"] == "v-g"
      and director._joint("गुल्लू और राजू", _jser) == [])
check("a joined name is split into its people, so 'गुल्लू और चिंकी' is never saved as one character",
      director.split_names("गुल्लू और चिंकी") == ["गुल्लू", "चिंकी"] and director.split_names("Maya and Rohan") == ["Maya", "Rohan"]
      and director.split_names("A, B & C") == ["A", "B", "C"] and director.split_names("Sandy") == ["Sandy"]
      and "split_names" in Path("studio/series.py").read_text(encoding="utf-8"))
LL = [("Meera", "चिकी, देखो कितनी सुंदर सुबह है!"), ("Chiki", "हाँ मीरा, चलो खेलते हैं!")]
_lf = _blk.layout_for   # the eye check wants the two side by side, as a row (the layouts have their own checks)
_blk.layout_for = lambda *a, **k: "row"
gspec, gsp = life_spec("garden", "noon", LL)
_blk.layout_for = _lf
vspec, _ = life_spec("village", "noon", LL, seed="v2")
nspec, nsp = life_spec("garden", "dusk", [("Narrator", "धीरे धीरे रात हो गई।"), ("Meera", "चलो घर चलते हैं।")], seed="n3")
check("the 3D engine's life (life.js) is part of what makes old scenes be made again",
      any(str(p).endswith("life.js") for p in [production._runtime_stamp.__code__.co_consts]) or "life.js" in Path("studio/production.py").read_text(encoding="utf-8"))
if worker.available():
    with worker.Browser() as b:
        GRASS = "(() => { const g = S.scene.children.find(o => o.isInstancedMesh); if (!g) return null; const m = new (S.camera.matrix.constructor)(); let bad = 0; for (let i = 0; i < g.count; i++) { g.getMatrixAt(i, m); if (Math.abs(m.elements[12]) > 23 || m.elements[14] > 8 || m.elements[14] < -18) bad++; } return {n: g.count, bad}; })()"
        g = _inside(b, gspec, [f"{{grass: {GRASS}, lamps: S.life.lamps.length, birds: S.life.birds.length, walkers: S.life.walkers.length}}"])[0]
        check("grass in the wind covers the garden, every blade on the stage (whatever the place's seed)",
              g["grass"] and g["grass"]["n"] > 1500 and g["grass"]["bad"] == 0)
        check("by day: birds cross the sky; no lanterns where night never comes; nobody strolls in a garden",
              g["birds"] > 0 and g["lamps"] == 0 and g["walkers"] == 0)
        v = _inside(b, vspec, ["{walkers: S.life.walkers.length, hens: S.life.hens.length}"])[0]
        check("a village has people strolling behind and hens pecking", v["walkers"] >= 5 and v["hens"] >= 2)
        LAMP = "{lit: S.life.lamps.map(l => l.light.intensity), birds: S.life.birds.length}"
        ev_t = next(e["t"] for e in nspec["time_events"] if e["to"] == "night")
        n0, n1 = _inside(b, nspec, [LAMP, LAMP], times=(max(0.1, ev_t - 0.5), nspec["duration"] - 0.2))
        check("'रात हो गई': the lanterns are dark before it, and lit once night has fallen",
              len(n0["lit"]) == 4 and max(n0["lit"]) < 0.3 and min(n1["lit"]) > 2.0)
        EYES = "(() => { const c = S.cast.chiki, m = S.cast.meera; const iris = c.eyes[0].userData.iris; return {lids: c.lids.length + m.lids.length, lid: c.lids[0] && c.lids[0].rotation.x, irisX: iris && iris.position.x, sway: c.swayers.length, tailX: (c.swayers.find(o => o.userData.sway === 'tail') || {position: {x: 0}}).position.x}; })()"
        t_meera, t_chiki = gsp[0][0] + 1.0, gsp[1][0] + 1.0
        e1, e2 = _inside(b, gspec, [EYES, EYES], times=(t_meera, t_chiki))
        check("every character has eyelids, open while they listen", e1["lids"] == 4 and e1["lid"] < -1.0)
        check("the eyes follow whoever talks: Chiki's pupils move when Meera stops and Chiki starts",
              e1["irisX"] is not None and abs(e1["irisX"] - e2["irisX"]) > 0.002)
        check("a monkey's tail and ears sway (and the tail is somewhere else a moment later)",
              e1["sway"] >= 2 and abs(e1["tailX"] - e2["tailX"]) > 1e-4)
        BLINK = "{lid: S.cast.meera.lids[0].rotation.x}"
        blinks = _inside(b, gspec, [BLINK] * 140, times=[round(0.03 * k, 2) for k in range(140)])   # (a blink every ~3 s)
        check("they blink: the lids close for a moment now and then", max(x["lid"] for x in blinks) > 0.3 and min(x["lid"] for x in blinks) < -1.0)   # (open at rest, mostly shut mid-blink)
        a1 = b.snapshot(gspec, 2.0, data / "life_a.jpg") and (data / "life_a.jpg").read_bytes()
        a2 = b.snapshot(gspec, 2.0, data / "life_b.jpg") and (data / "life_b.jpg").read_bytes()
        check("the same frame drawn twice is the same picture (scenes made in pieces match when resumed)", a1 and a1 == a2)
        bspec = dict(gspec, story={"props": [{"id": "ball", "name": "ball", "how": "drop", "t0": 0.5, "t1": 9, "x": 1.0, "z": 1.2}],
                                   "fx": [], "looks": []})
        BALL = "(() => { const p = S.story.props.find(p => p.id === 'ball'); return {x: p.g.position.x, y: p.g.position.y}; })()"
        r1, r2 = _inside(b, bspec, [BALL, BALL], times=(1.45, 2.6))
        check("a dropped ball bounces, then rolls on a little and stops", r1["y"] < 0.05 and abs(r2["x"] - r1["x"]) > 0.3)

# ---------------------------------------------------------------- Step 2 (roadmap): better bodies and journeys
cl2 = motions.clean({"name": "salute2", "seconds": 2, "keys": [{"at": 0.5, "arm_r_raise": 120, "elbow_r": 200, "knee_l": 60}]})
check("AI-designed movements may bend elbows and knees too, within what a body can do",
      abs(cl2["keys"][1]["elbow_r"] - _math.radians(150)) < 1e-3 and abs(cl2["keys"][1]["knee_l"] - _math.radians(60)) < 1e-3)
if lib:
    check("the recordings keep their elbows and knees: the phone call's forearm bent up to the ear, sneaking on bent knees",
          min(k.get("elbow_r", 0) for k in lib["talk_on_phone"]["keys"]) > _math.radians(100)
          and max(k.get("knee_l", 0) for k in lib["sneak"]["keys"]) > _math.radians(80))
J2 = [("Meera", "चलो चिकी, आज पहाड़ पर चलते हैं!"), ("Narrator", "दोनों दोस्त पहाड़ की ओर चल पड़े।"),
      ("Chiki", "वाह, क्या सुंदर रास्ता है!"), ("Meera", "बस थोड़ा और, हम पहुँचने वाले हैं!")]
spJ, wsJ, tJ = timed(J2)
JSC = {"setting": "forest", "set": {"kit": "forest_green"}, "lines": [{"speaker": a, "text": b} for a, b in J2]}
jspec = director.build_spec(JSC, {"default_language": "hi", "characters": LJ}, kids, "hi", spJ, wsJ, tJ + 1, 2, "16:9", "jour",
                            size=(320, 180), fps=12)
jy = jspec.get("journey") or {}
check("'नदी की ओर चल पड़े' in the older narration: a journey to the river", (narr.get("journey") or {}).get("dest") == "river")
check("'पहाड़ की ओर चल पड़े': a journey to the mountain, from that line", jy.get("dest") == "mountain"
      and spJ[1][0] <= jy.get("t0", -1) <= spJ[1][1] and jspec["world"].get("road", {}).get("dest") == "mountain")
check("everyone walks off together down the road, far from where they stood: first onto the road, each to their place in the group, then down it together",
      all(c["walk"] and c["walk"][-1]["pts"][-1][1] < -10 and c["walk"][-1].get("road")
          and any(w["t0"] == jy["t0"] for w in c["walk"]) for c in jspec["cast"])
      and len({c["walk"][-1]["t0"] for c in jspec["cast"]}) == 1)
_rw = [c["walk"][-1] for c in jspec["cast"]]
check("down the road at a walking pace (not half a metre a second, which made the feet slide), and never inside each other",
      all(1.2 <= _blk._len(w["pts"]) / (w["t1"] - w["t0"]) <= 2.0 or _blk._len(w["pts"]) >= 59 for w in _rw)
      and all(_math.dist(_blk.where_at(a, t), _blk.where_at(b, t)) >= _blk._body(a) + _blk._body(b)
              for t in (jy["t0"] + 5, jy["t1"] - 1) for i, a in enumerate(jspec["cast"]) for b in jspec["cast"][i + 1:]))
check("from then on the camera travels with them (beside, ahead, behind looking at the mountain)",
      {s["kind"] for s in jspec["shots"] if s["t0"] >= jy["t0"]} == {"track_side", "track_lead", "track_dest"}
      and all(s["t1"] <= jy["t0"] + 1e-6 for s in jspec["shots"] if not s["kind"].startswith("track_")))
def _overlaps(cast, total, things=()):
    """(seconds two bodies overlap, seconds a body is inside a thing), sampled every 0.1 s."""
    pp = tt = 0
    for k in range(int(total * 10)):
        t = k / 10
        at = [(c, _blk.where_at(c, t)) for c in cast]
        at = [(c, p) for c, p in at if p is not None]
        pp += sum(1 for i, (a, p) in enumerate(at) for b, q in at[i + 1:] if _math.dist(p, q) < _blk._body(a) + _blk._body(b) - 0.05)
        tt += sum(1 for c, p in at for tx, tz, rx, rz in things if abs(p[0] - tx) < rx + _blk._body(c) - 0.05
                  and abs(p[1] - tz) < rz + _blk._body(c) - 0.05)
    return pp / 10, tt / 10
_crowd = [{"id": i, "name": i, "design": d} for i, d in (
    ("gullu", {"type": "human", "scale": 1.1}), ("pankhu", {"type": "critter", "scale": 0.8}),
    ("chinki", {"type": "human", "scale": 0.8}), ("chipku", {"type": "animal", "scale": 0.56, "parts": [{"part": "wings_feather"}]}))]
check("a bird's wings and a round critter's body count in how wide they are (the wings cut through faces)",
      _blk._body(_crowd[3]) > _blk._body(dict(_crowd[3], design={"type": "animal", "scale": 0.56})) + 0.3
      and _blk._half(_crowd[3]) > _blk._half(dict(_crowd[3], design={"type": "animal", "scale": 0.56}))
      and _blk._body(_crowd[1]) > 2 * _blk._body(_crowd[2]))
_worst = 0.0
for _seed in range(12):
    for _st in ("together", "side", "back", None):
        _cc = [dict(c) for c in _crowd]
        _blk.arrange(_cc, "market", _seed)
        _ln = [{"who": _cc[k % 4]["id"], "s": 1.0 + k * 4, "e": 4.5 + k * 4, "text": "अरे वाह! क्या?", "emotion": "excited"} for k in range(8)]
        _blk.plan(_cc, _ln, 34.0, {"preset": "market"}, _seed, 2, _st, things=[(0.4, -2.6, 0.9, 0.5)])
        _worst = max(_worst, *_overlaps(_cc, 34.0, [(0.4, -2.6, 0.9, 0.5)]))
check("nobody walks through anybody or any thing: four arriving together (the one going furthest first, one after "
      "another, as they were when they started) and every step after, in 48 scenes", _worst == 0.0)
# depth staging (plan 21 part 1): six layouts, nobody hidden, inside the floor, never the same twice in a row
_lay_ok, _seen_lay = True, set()
for _pre in ("field", "kitchen", "market"):
    for _n in (2, 3, 4, 5):
        for _lay in _blk.LAYOUTS:
            for _seed in range(4):
                _cc = [dict(c, id=f"{c['id']}{k}") for k, c in enumerate((_crowd * 2)[:_n])]
                _blk.arrange(_cc, _pre, _seed, _lay, _cc[-1]["id"])
                zlo, zhi = _blk._depth_range(_pre)
                for a in _cc:
                    if not (zlo - 1e-6 <= a["z"] <= zhi + 1e-6 and abs(a["x"]) <= 6.5 + 1e-6):
                        _lay_ok = False
                    for b in _cc:
                        if b is not a and b["z"] > a["z"] + 0.3 and abs(a["x"] - b["x"]) < _blk._body(a) + _blk._body(b) + 0.3:
                            _lay_ok = False   # someone right behind someone nearer the camera: hidden
                        if b is not a and _math.dist((a["x"], a["z"]), (b["x"], b["z"])) < _blk._body(a) + _blk._body(b):
                            _lay_ok = False
                if _lay != "row" and not (_lay in ("triangle", "semicircle") and _n < 3):   # (as layout_for picks them)
                    _seen_lay.add(round(max(c["z"] for c in _cc) - min(c["z"] for c in _cc), 1) >= 1.0)
_prev, _again = None, False
for _turn in range(40):
    _now = _blk.layout_for(_crowd, "field", _turn, _prev)
    _again = _again or _now == _prev
    _prev = _now
check("depth staging: six layouts (row, two planes, triangle, diagonal, near and far, semicircle); nobody stands right "
      "behind someone nearer the camera, nobody in anybody, everyone inside the place's floor (a room's is shallower)",
      _lay_ok and _seen_lay == {True} and set(_blk.LAYOUTS) == {"row", "two_planes", "triangle", "diagonal", "near_far", "semicircle"}
      and _blk._depth_range("kitchen")[0] > _blk._depth_range("field")[0])
check("a layout per scene, never the one the scene before had; a coach keeps its line; one person stands alone; "
      "a triangle and a semicircle need three",
      not _again and _blk.layout_for(_crowd, "train_interior", 1) == "row" and _blk.layout_for(_crowd[:1], "field", 2) == "row"
      and _blk.layout_for(_crowd[:2], "field", 2) not in ("triangle", "semicircle")
      and _blk.layout_for(_crowd[:2], "field", 5) not in ("triangle", "semicircle"))
_cc = [dict(c) for c in _crowd]
_blk.arrange(_cc, "field", 3, "two_planes", "pankhu")
_front = max(_cc, key=lambda c: c["z"])
check("whoever speaks most stands in the front plane", _front["id"] == "pankhu")
_cc = [dict(c) for c in _crowd]
_blk.arrange(_cc, "field", 3, "two_planes", "gullu")
_ln = [{"who": "chinki" if k % 2 else "gullu", "s": 1.0 + k * 4, "e": 4.6 + k * 4, "text": "सुनो, ये बात ज़रूरी है", "emotion": ""} for k in range(6)]
_blk.plan(_cc, _ln, 26.0, {"preset": "field"}, 3, 2, "busy")
_ch = next(c for c in _cc if c["id"] == "chinki")
check("someone at the back with a line steps forward a little before it, and back after",
      any(w["pts"][-1][1] > w["pts"][0][1] + 0.5 for w in _ch["walk"]) and _ch["walk"][-1]["pts"][-1][1] <= _ch["z"] + 0.6)
_cc = [dict(c) for c in _crowd]
_blk.arrange(_cc, "field", 3, "semicircle", "gullu")
_th = (_cc[0]["x"], _cc[0]["z"], 0.8, 0.5)
_blk.clear_of(_cc, [_th])
check("nobody stands in a thing: a spot that falls on one moves just clear of it",
      all(not (abs(c["x"] - _th[0]) < _th[2] + _blk._body(c) and abs(c["z"] - _th[1]) < _th[3] + _blk._body(c)) for c in _cc))
gj = director.build_spec(dict(JSC, set={"kit": "garden"}), {"default_language": "hi", "characters": LJ}, kids, "hi", spJ, wsJ,
                         tJ + 1, 2, "16:9", "jour", size=(320, 180), fps=12)
check("no journey where a road would run through the place's buildings (a garden)", not gj.get("journey"))
TSC = {"setting": "village", "set": {"kit": "village"}, "lines": [
    {"speaker": "Narrator", "text": J2[1][1], "do": [{"who": "Meera", "act": "sets off", "target": "temple"}]},
    {"speaker": "Chiki", "text": J2[2][1]}]}
tspec = director.build_spec(TSC, {"default_language": "hi", "characters": LJ}, kids, "hi", spJ[1:3], wsJ, tJ + 1, 2, "16:9", "tv",
                            size=(320, 180), fps=12)
check("the acting may say it too ('sets off' to the temple)", (tspec.get("journey") or {}).get("dest") == "temple")
if worker.available():
    with worker.Browser() as b:
        JOINT = "(() => { const c = S.cast.meera; const j = l => l.userData.joint ? l.userData.joint.rotation.x : null; return {knee0: j(c.legs[0]), knee1: j(c.legs[1]), elbow1: j(c.arms[1]), sy: c.body.scale.y, y: c.root.position.y}; })()"
        PS = [("Meera", "Meera sits now please", [{"who": "Meera", "act": "sit", "at": "now"}]),
              ("Meera", "Meera eats now please", [{"who": "Meera", "act": "eat", "target": "banana", "at": "now"}]),
              ("Meera", "Meera jumps now please", [{"who": "Meera", "act": "jump", "at": "now"}])]
        spP, wsP2, tP2 = [], [], 0.5
        for _s, text, _d in PS:
            spP.append((tP2, tP2 + 3.4))
            wsP2 += [{"w": w, "s": tP2 + k * 0.4, "e": tP2 + k * 0.4 + 0.35} for k, w in enumerate(text.split())]
            tP2 += 3.8
        pspec = director.build_spec({"setting": "garden", "set": {"kit": "garden"},
                                     "lines": [{"speaker": a, "text": t_, "do": d} for a, t_, d in PS]},
                                    {"default_language": "hi", "characters": LJ}, kids, "hi", spP, wsP2, tP2 + 1, 2, "16:9", "pz",
                                    size=(320, 180), fps=12)
        acts_p = {a["type"]: a for a in pspec["actions"] if a["who"] == "meera"}
        sit_a, eat_a, jump_a = acts_p["sit"], acts_p["eat"], acts_p["jump"]
        q = _inside(b, pspec, [JOINT] * 4, times=(sit_a["t0"] + 0.8, eat_a["t0"] + 0.8, jump_a["t0"] + 0.2, jump_a["t0"] + 0.55))
        check("arms and legs have elbows and knees: sitting on the ground stretches the legs out in front (knees nearly straight)",
              0.0 < q[0]["knee0"] < 0.5 and 0.0 < q[0]["knee1"] < 0.5)
        check("eating bends the elbow to bring the food to the mouth", q[1]["elbow1"] < -1.2)
        check("squash and stretch: tall going up, squashed (knees bent) landing", q[2]["sy"] > 1.05 and q[3]["sy"] < 0.97 and q[3]["knee0"] > 0.2)
        ROADQ = "(() => { const g = S.scene.children.find(o => o.isInstancedMesh); const m = new (S.camera.matrix.constructor)(); let on = 0; for (let i = 0; i < g.count; i++) { g.getMatrixAt(i, m); const x = m.elements[12], z = m.elements[14]; if (Math.abs(x - 2.4 * Math.sin(z * 0.055)) < 1.3) on++; } return {on, road: S.scene.children.some(o => o.isMesh && o.geometry && o.geometry.type === 'BufferGeometry' && o.geometry.index && o.geometry.index.count > 900)}; })()"
        rq = _inside(b, jspec, [ROADQ])[0]
        check("a journey's road is there, and no grass grows on it", rq["road"] and rq["on"] == 0)
        okJ = b.snapshot(jspec, (jy["t0"] + jy["t1"]) / 2, data / "s2_journey.jpg")
        check("a journey renders", okJ)

# ---------------------------------------------------------------- Step 3 (roadmap; plan 14 Stage 7): what's on screen
from studio.anim3d import onscreen  # noqa: E402
OS = [("Narrator", "चिकी ने पेड़ से तीन गुलाबी केले तोड़े, पर बालू आज नहीं आया।"), ("Chiki", "चलो, पहाड़ की ओर चल पड़ते हैं!"),
      ("Narrator", "दोनों दोस्त पहाड़ की ओर चल पड़े और धीरे धीरे रात हो गई।")]
spO, wsO, tO = timed(OS)
oser = {"default_language": "hi", "characters": [{"name": "Chiki", "species": "Langur Monkey"}, {"name": "Meera", "species": "Kid"},
                                                  {"name": "Balu", "species": "Sloth Bear"}]}
osc = {"setting": "forest", "set": {"kit": "forest_green"}, "characters": ["Chiki", "Meera"],
       "setup": {"things": [{"thing": "banana", "color": "pink", "count": 3, "where": "on_tree"},
                            {"thing": "spaceship laser", "where": "left"}]},
       "lines": [{"speaker": a, "text": b} for a, b in OS]}
osc["lines"][0]["do"] = [{"who": "Chiki", "act": "pick", "target": "banana"}, {"who": "Meera", "act": "moonwalk"}]
ospec = director.build_spec(osc, oser, kids, "hi", spO, wsO, tO + 1, 2, "16:9", "os", size=(320, 180), fps=12)
rep = onscreen.report(ospec, oser, 2, [b for _a, b in OS])
kinds = {x["kind"] for x in rep["shown"]}
txt = " | ".join(x["what"] for x in rep["shown"])
nots = {x["what"]: x["why"] for x in rep["not_shown"]}
check("what's on screen lists the place, who is there, the things (grouped, with how), the acting, the journey and the night",
      {"place", "character", "thing", "action", "journey", "time"} <= kinds and "3 × banana, hanging on a tree" in txt
      and "mountain" in txt and "night falls" in txt and rep["scene"] == 2)
check("and what is not shown, each with why: a thing with no design, a movement not learned yet, a character named but absent",
      "spaceship laser" in nots and "design" in nots["spaceship laser"]
      and any("moonwalk" in w and "learned" in nots[w] for w in nots) and "Balu" in nots and "not in this scene" in nots["Balu"])
check("someone in the scene is never listed as absent", not any(w in nots for w in ("Chiki", "Meera")))
check("it works on any saved scene, even an old one without the newer parts", onscreen.report({"world": {"preset": "garden"}})["shown"][0]["kind"] == "place")
check("production keeps it for every episode (onscreen.json is not cleaned up with the scene files)",
      "onscreen.json" in Path("studio/production.py").read_text(encoding="utf-8")
      and not Path("onscreen.json").match("scene_*"))

# ---------------------------------------------------------------- Step 3 (addition): everything the lines mention
from studio.anim3d import props as _props  # noqa: E402
MENTIONS = [{"what": "banana", "kind": "thing", "said": "केले", "line": 0}, {"what": "rainbow", "kind": "weather", "said": "इंद्रधनुष", "line": 0},
            {"what": "pick", "kind": "action", "who": "Chiki", "line": 0}, {"what": "climb", "kind": "action", "who": "Chiki", "line": 0},
            {"what": "Balu", "kind": "character", "line": 0}, {"what": "mountain", "kind": "place", "line": 2},
            {"what": "night", "kind": "time", "line": 2}, {"what": "telescope", "kind": "thing", "line": 1}]
rep2 = onscreen.report(ospec, oser, 2, [b for _a, b in OS], MENTIONS)
nots2 = {x["what"]: x["why"] for x in rep2["not_shown"]}
check("what the lines mention is checked against the picture: the bananas, the picking, the mountain, the night are shown",
      rep2["mentioned"] == 8 and rep2["mentioned_shown"] == 4 and not any(w in nots2 for w in ("banana", "pick", "mountain", "night")))
check("what is said but not shown is listed, with why: a rainbow nothing shows, a telescope with no design, a climb nobody does",
      "rainbow" in nots2 and "nothing in the scene shows it" in nots2["rainbow"] and "design" in nots2.get("telescope", "")
      and "climb" in nots2 and "nobody acts it" in nots2["climb"])
check("a character named but absent is listed once, not twice", list(x["what"] for x in rep2["not_shown"]).count("Balu") == 1)
msc = {"lines": [{"speaker": "Narrator", "text": "चिकी पेड़ पर चढ़ा और उसने एक केला तोड़ा।", "do": [{"who": "Chiki", "act": "pick", "target": "banana"}]},
                 {"speaker": "Chiki", "text": "मैं मूनवॉक करता हूँ!"}],
       "mentions": [{"what": "climb", "kind": "action", "who": "Chiki", "said": "चढ़ा", "line": 0},
                    {"what": "pick", "kind": "action", "who": "Chiki", "line": 0},
                    {"what": "moonwalk", "kind": "action", "line": 1}, {"what": "telescope", "kind": "thing", "line": 1}]}
added = motions.act_mentions(msc)
check("an action a line mentions that nobody was given is acted by who does it, at its word (Chiki climbs at 'चढ़ा')",
      added == 1 and {"who": "Chiki", "act": "climb", "at": "चढ़ा", "_from": "mention"} in msc["lines"][0]["do"])
check("one already acted is not added twice; one the studio cannot do yet is not faked (the speaker would moonwalk)",
      sum(1 for d in msc["lines"][0]["do"] if d["act"] == "pick") == 1 and not msc["lines"][1].get("do"))
check("before the episode is made, mentioned things are designed and mentioned actions learned (the same as asked ones)",
      "telescope" in _props.script_things({"scenes": [msc]}) and any(n == "moonwalk" for n, _t in motions.script_actions({"scenes": [msc]})))
_ai.ready, _ai.models = (lambda: True), (lambda: ["fake"])
_usage.studio_call = lambda *a, **k: ({"lines": [{"i": 0, "do": [{"who": "Chiki", "act": "pick", "target": "banana"}]}],
                                       "mentions": [{"what": "banana", "kind": "thing", "said": "केला", "line": 0},
                                                    {"what": "telescope", "kind": "thing", "line": 1},
                                                    {"what": "a feeling", "kind": "emotion", "line": 0}]}, 1, 1)
try:
    msid = memory.create_series("Mentions", default_language="hi")["id"]
    wa = storyteller.write_acting(msid, {"setting": "forest", "lines": [{"speaker": "Narrator", "text": "चिकी ने केला तोड़ा।"},
                                                                       {"speaker": "", "text": ""},
                                                                       {"speaker": "Chiki", "text": "दूरबीन से देखो!"}]})
finally:
    _ai.ready, _ai.models, _usage.studio_call = _real
check("the acting step keeps the AI's list of mentions, tied to the right lines (empty lines skipped), kinds it knows only",
      [(m["what"], m.get("line")) for m in wa.get("mentions", [])] == [("banana", 0), ("telescope", 2)])

# ---------------------------------------------------------------- Step 1 extras: traffic, water, vehicles people ride
check("vehicle words, in Hindi and English, are things that drive (auto, tractor, cart, scooter, bus)",
      [story.thing_named(w)[0] if story.thing_named(w) else None for w in ("ऑटो", "रिक्शा", "ट्रैक्टर", "बैलगाड़ी", "स्कूटर", "bus")]
      == ["auto", "auto", "tractor", "cart", "scooter", "bus"])
check("'बस' alone (also 'enough') is not a bus", not story.thing_named("बस"))
check("drive is an action the studio acts now, with a vehicle as its target",
      "drive" in acting.ACTS and "drive" in acting.WITH_THINGS and "drive" not in acting.LATER)
tw = libmod.world_set("city_street", False).get("traffic", []) if libmod.available() else ["car/taxi"]
check("towns have vehicles to drive past; a garden has none", tw and not libmod.world_set("garden", False).get("traffic")
      if libmod.available() else True)
kidsr = [{"name": "Meera", "species": "Kid"}, {"name": "Raju", "species": "Kid"}]
RS = [("Narrator", "मीरा और राजू ऑटो में बैठ गए।"), ("Meera", "चलो, चलते हैं!")]
rsp, rws, rt = timed(RS)
rsc = {"setting": "bazaar", "set": {"kit": "bazaar"}, "lines": [
    {"speaker": "Narrator", "text": RS[0][1], "do": [{"who": "Meera", "act": "board", "target": "auto", "at": "मीरा"},
                                                     {"who": "Raju", "act": "board", "target": "auto", "at": "राजू"}]},
    {"speaker": "Meera", "text": RS[1][1], "do": [{"who": "Meera", "act": "drive", "target": "auto", "at": "चलो,"}]}]}
rspec = director.build_spec(rsc, {"default_language": "hi", "characters": kidsr}, kids, "hi", rsp, rws, rt + 4, 1, "16:9", "ride",
                            size=(320, 180), fps=12)
autos = [p for p in rspec["story"]["props"] if p["name"] == "auto"]
check("one auto-rickshaw, behind them, drawn (not the library model) and big enough for both",
      len(autos) == 1 and autos[0]["z"] < -2 and autos[0].get("ridden") and "model" not in autos[0] and autos[0]["scale"] >= 1.9)
check("both get in, in two seats; it drives off once they are in",
      sorted((r["who"], r["seat"]) for r in rspec["rides"]) == [("meera", 0), ("raju", 1)]
      and [e["do"] for e in autos[0].get("events", [])] == ["drive"]
      and autos[0]["events"][0]["t"] >= max(r["t0"] for r in rspec["rides"]) + 2.9)
check("the camera goes wide from when they get in", any(sh["kind"] == "wide" and sh["t0"] <= rspec["rides"][0]["t0"]
                                                         and sh["t1"] >= rspec["duration"] - 0.1 for sh in rspec["shots"]))
rsc2 = dict(rsc, setting="city_street", set={"kit": "city_street"})
rspec2 = director.build_spec(rsc2, {"default_language": "hi", "characters": kidsr}, kids, "hi", rsp, rws, rt + 4, 1, "16:9", "ride2",
                             size=(320, 180), fps=12)
a2 = next(p for p in rspec2["story"]["props"] if p["name"] == "auto")
check("on a street that runs away from the camera it drives off down the road, standing far enough back",
      a2.get("away") and a2["z"] <= -1.6 - 1.7 * a2["scale"] / 2 + 0.01)
from studio.anim3d import motion_library as _ml  # noqa: E402
newm = {"carry_load", "sprint", "throw_far", "climb_up", "squat", "pick_from_table", "push_hard", "sword_ready", "disco",
        "zombie_idle"}
check("the pack's new movements are in the library list, with Hindi words (no pistols or extra punches for children)",
      newm <= {v[0] for v in _ml.CLIPS.values() if v} and not any(k.startswith("Pistol") and v for k, v in _ml.CLIPS.items())
      and "ढोना" in next(v[2] for v in _ml.CLIPS.values() if v and v[0] == "carry_load"))
check("none of them is hidden behind a hand-made action or its words (they would never play)",
      not (newm & set(acting.ACTS)) and not (newm & set(acting.ALIAS)))
with patch.object(director._motions, "recipe", lambda n: {"keys": [{"at": 0}], "seconds": 1} if n == "drive" else None):
    rspec_s = director.build_spec(rsc, {"default_language": "hi", "characters": kidsr}, kids, "hi", rsp, rws, rt + 4, 1, "16:9",
                                  "ride_s", size=(320, 180), fps=12)
steer = [a for a in rspec_s["actions"] if a.get("type") == "motion" and a["name"] == "drive"]
check("the driver steers while it drives (arms only, so they stay sitting); nobody else does",
      len(steer) == 1 and steer[0]["who"] == "meera" and steer[0].get("only") == "arms"
      and steer[0]["t0"] <= next(p_ for p_ in rspec_s["story"]["props"] if p_["name"] == "auto")["events"][0]["t"])
# (its own auto: since plan 20 part C the seed also chooses how the scene opens, so "ride_s" opens unlike "ride")
if worker.available():
    with worker.Browser() as b:
        okr = b.snapshot(rspec, rt + 2, data / "ride_auto.jpg") and b.snapshot(rspec2, rt + 2, data / "ride_away.jpg")
        town = {"setting": "downtown", "set": {"kit": "downtown", "time": "night"}, "lines": [{"speaker": "Meera", "text": "चलो!"}]}
        tspec = director.build_spec(town, {"default_language": "hi", "characters": kidsr}, kids, "hi", [(0.5, 2)],
                                    [{"w": "चलो!", "s": 0.5, "e": 1}], 4, 1, "16:9", "town", size=(320, 180), fps=12)
        okt = b.snapshot(tspec, 2.0, data / "town_night.jpg")
        wf = {"setting": "waterfall", "set": {"kit": "waterfall"}, "lines": [{"speaker": "Meera", "text": "वाह!"}]}
        wspec = director.build_spec(wf, {"default_language": "hi", "characters": kidsr}, kids, "hi", [(0.5, 2)],
                                    [{"w": "वाह!", "s": 0.5, "e": 1}], 4, 1, "16:9", "wf", size=(320, 180), fps=12)
        okw = b.snapshot(wspec, 1.0, data / "wf_a.jpg") and b.snapshot(wspec, 1.6, data / "wf_b.jpg")
    check("a ride, a car driving away, a town at night with traffic and a waterfall render", okr and okt and okw)
    check("the waterfall moves (two moments differ)", (data / "wf_a.jpg").read_bytes() != (data / "wf_b.jpg").read_bytes())

# ---------------------------------------------------------------- everyday actions, hand-made (30 November)
EV = ["close", "kick", "read", "cook", "bat", "high_five", "shake_hands", "fly", "namaste", "salute", "pray", "sing"]
check("the everyday actions are acted by hand, with their words (namaskar, shut, stirs, flies...)",
      all(e in acting.ACTS for e in EV) and not acting.LATER
      and [acting._canon(w) for w in ("namaskar", "shut", "stirs", "flies", "handshake", "high5")]
      == ["namaste", "close", "cook", "fly", "shake_hands", "high_five"])
EVS = [("Meera", "namaste", None), ("Raju", "high_five", "Meera"), ("Meera", "kick", "ball"), ("Raju", "fly", None),
       ("Meera", "read", None), ("Raju", "cook", None), ("Meera", "open", "door"), ("Meera", "close", "door"),
       ("Raju", "throw", "Meera")]
evl, evsp, evw, et = [], [], [], 0.5
for who, act_, tgt in EVS:
    txt = f"{who} देखो यह करता है"
    d_ = {"who": who, "act": act_, "at": txt.split()[0]}
    if tgt:
        d_["target"] = tgt
    evl.append({"speaker": "Narrator", "text": txt, "do": [d_]})
    evsp.append((et, et + 3.0))
    evw += [{"w": w, "s": et + k * 0.6, "e": et + k * 0.6 + 0.5} for k, w in enumerate(txt.split())]
    et += 3.4
evl[-1]["do"].insert(0, {"who": "Raju", "act": "pick", "target": "ball", "at": "Raju"})
evspec = director.build_spec({"setting": "village", "set": {"kit": "village"}, "lines": evl},
                             {"default_language": "hi", "characters": kidsr}, kids, "hi", evsp, evw, et + 1, 1, "16:9", "ev",
                             size=(320, 180), fps=12)
types = {a["type"] for a in evspec["actions"]}
byname = {p["name"]: p for p in evspec["story"]["props"]}
check("none of them is dropped, and each has its pose", not evspec["acting"]["dropped"]
      and {"namaste", "high_five", "kick", "fly", "read", "stir", "push"} <= types)
check("a high five is taken by both, each towards the other",
      sorted((a["who"], a.get("at_who")) for a in evspec["actions"] if a["type"] == "high_five") == [("meera", "raju"), ("raju", "meera")])
check("the kicked ball flies off; the book is in her hands; a pot is there to stir (things named by default)",
      any(s_["how"] == "throw" for s_ in byname["ball"].get("states", [])) and byname.get("book", {}).get("how") == "hand"
      and "pot" in byname)
check("the door opens, then shuts", [e["do"] for e in byname["door"].get("events", [])] == ["open", "close"])
check("a thing thrown to someone is caught: it ends in their hand",
      byname["ball"]["states"][-1] == {**byname["ball"]["states"][-1], "how": "hand", "who": "meera"})
check("a pose with a thing is never left out for a gesture at the same time",
      all(a.get("thing") for a in evspec["actions"] if a["type"] in ("kick", "read", "stir")))
if worker.available():
    with worker.Browser() as b:
        oke = all(b.snapshot(evspec, evsp[i][0] + 1.6, data / f"ev_{i}.jpg") for i in range(len(EVS)))
    check("every everyday action renders", oke)

# ---------------------------------------------------------------- the Movements page: hand-made actions as cards
import studio.server as _srv  # noqa: E402
mv = _srv._studio_motions()
hm = {h["name"]: h for h in mv.get("handmade", [])}
check("the Movements page lists every hand-made action with what it does and its other words",
      set(hm) == set(acting.ACTS) and "folded hands" in hm["namaste"]["what"] and "namaskar" in hm["namaste"]["words"])
check("a hug is taken by both, each towards the other (they meet, arms round each other)",
      sorted((g["who"], g["at_who"]) for g in acting.plan({"lines": [{"speaker": "Narrator", "text": "मीरा राजू",
             "do": [{"who": "Meera", "act": "hug", "target": "Raju"}]}]}, [{"id": "meera", "name": "Meera"}, {"id": "raju", "name": "Raju"}],
             [{"s": 0.5, "e": 3.0, "text": "मीरा राजू"}], [{"w": "मीरा", "s": 0.5, "e": 1.0}], 4)["gestures"] if g["type"] == "hug")
      == [("meera", "raju"), ("raju", "meera")])
if worker.available():
    from studio import anim3d as _a3
    with worker.Browser() as b:
        okp = _a3.handmade_preview("high_five", kids, data / "hp_high_five.gif", browser=b) and             _a3.handmade_preview("close", kids, data / "hp_close.gif", browser=b)
    from PIL import Image as _Im
    check("a hand-made action's preview is made: a short looping picture, with the partner or the thing it needs",
          okp and getattr(_Im.open(data / "hp_high_five.gif"), "n_frames", 1) >= 12)

# ---------------------------------------------------------------- render checks (30 November): seats, the ground, upright
check("things to sit on are known (bench, chair, sofa, stool, log, charpai / खाट)",
      [(story.thing_named(w) or [None])[0] for w in ("bench", "कुर्सी", "sofa", "stool", "log", "खाट")]
      == ["bench", "chair", "sofa", "stool", "log", "charpai"])
SB = [("Narrator", "मीरा और राजू बेंच पर बैठ गए")]
sbp, sbw, sbt = timed(SB)
sbspec = director.build_spec({"setting": "garden", "set": {"kit": "garden"}, "lines": [
    {"speaker": "Narrator", "text": SB[0][1], "do": [{"who": "Meera", "act": "sit", "target": "bench", "at": "मीरा"},
                                                    {"who": "Raju", "act": "sit", "target": "bench", "at": "राजू"}]}]},
    {"default_language": "hi", "characters": kidsr}, kids, "hi", sbp, sbw, sbt + 3, 1, "16:9", "bench", size=(320, 180), fps=12)
bench = next(p_ for p_ in sbspec["story"]["props"] if p_["name"] == "bench")
check("sitting on a bench: both sit ON it (a seat each), it stands behind them facing us, no sitting on the ground",
      bench.get("seat_thing") and sorted((r["who"], r["seat"]) for r in sbspec["rides"] if r["prop"] == bench["id"]) == [("meera", 0), ("raju", 1)]
      and not any(a["type"] == "sit" for a in sbspec["actions"]))
from studio.anim3d import blocking as _bl  # noqa: E402
check("at the station nobody walks past the platform's edge (no path behind it)", _bl.EDGE_Z.get("station") == -2.1)
if worker.available():
    import asyncio as _aio, json as _js
    LOW = """(() => { const S = window.peakcutScene(); let B = null; S.scene.traverse(o => { if (!B && o.isMesh && o.geometry) { o.geometry.computeBoundingBox(); B = o.geometry.boundingBox.constructor; } });
      const low = o => new B().setFromObject(o, true).min.y; const out = { props: {}, cast: {} };
      for (const p of S.story.props) out.props[p.name] = +low(p.g).toFixed(3); for (const id in S.cast) out.cast[id] = +low(S.cast[id].root).toFixed(3);
      return JSON.stringify(out); })()"""

    async def _lows(b, spec, t):
        ws_, ev = await b._session()
        await ev("window.setup(" + _js.dumps(spec, ensure_ascii=False) + ")", timeout=120)
        await ev(f"window.renderAt({t})")
        r = _js.loads(await ev(LOW))
        await ws_.close()
        return r
    GS = [("Narrator", "a ball an elephant and a dog")]
    gsp, gsw, gst = timed(GS)
    gspec = director.build_spec({"setting": "garden", "set": {"kit": "garden"}, "lines": [
        {"speaker": "Narrator", "text": "Meera sits, look a ball an elephant and a dog", "do": [{"who": "Meera", "act": "sit", "at": "Meera"}]}]},
        {"default_language": "en", "characters": kidsr}, kids, "en", gsp, gsw, gst + 4, 1, "16:9", "ground", size=(320, 180), fps=12)
    with worker.Browser() as b:
        low = _aio.run(_lows(b, gspec, gst + 3.5))
    check("a dropped ball that has rolled, an elephant and a dog stand on the ground (not sunk, not tipped over)",
          all(-0.08 <= low["props"].get(n, 0) <= 0.1 for n in ("ball", "elephant", "dog")) and len(low["props"]) >= 3)
    check("sitting on the ground: the body rests on it, not sunk in", -0.06 <= low["cast"]["meera"] <= 0.06)

print("ALL PASS")
