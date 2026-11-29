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
check("mentioning a character inserts a close-up reaction shot",
      any(s["kind"] == "close" and s.get("target") == "pinky" and 4.5 <= s["t0"] <= 5.5 for s in sp_react["shots"]))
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
check("narration shows the place (a sweep, a rise, the main view), not people posing",
      n_shots and all(s["kind"] in ("scenic", "high", "landmark", "establish", "insert", "sky", "close") for s in n_shots)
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
closes = [s for s in named["shots"] if s.get("named")]
check("'चिकी' in Hindi cuts to Chiki", any(s["target"] == "chiki" and s["t0"] < 3.5 for s in closes))
check("'बंदर' (monkey) cuts to Chiki the langur, the monkey of the cast", any(s["target"] == "chiki" and s["t0"] > 6 for s in closes))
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
check("'सब देखो', 'चलो दोस्तों': a group shot at the word", any(s.get("group") and s["kind"] == "wide" for s in spec4["shots"]))
R7 = [("Balu", "चलो आज का दिन शुरू करते हैं।"), ("Chiki", "अरे वाह! मैंने आज पहली बार इतना बड़ा इंद्रधनुष देखा, कितना सुंदर है!"),
      ("Balu", "हाँ, सच में बहुत सुंदर है।")]
sp7, ws7, t7 = timed(R7)
spec7 = director.build_spec({"setting": "jungle", "lines": [{"speaker": a, "text": b, "emotion": "excited"} for a, b in R7]},
                            {"default_language": "hi", "characters": jj}, kids, "hi", sp7, ws7, t7 + 1, 2, "16:9", "s7",
                            size=(320, 180), fps=12)
spk7 = {round(l["e"], 2): l["who"] for l in spec7["lines"]}
check("an exciting line ends on a listener's reaction (not the speaker's face)",
      any(s.get("react") and s["kind"] == "close" and s["target"] != spk7.get(round(s["t1"], 2)) for s in spec7["shots"]))
talking = [s for s in spec4["shots"] if s["kind"] in ("close", "ots", "two", "wide") and not s.get("narr")]
check("no shot of people talking lasts more than 6.5 seconds", all(s["t1"] - s["t0"] <= 6.6 for s in talking))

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
basket = {"name": "basket", "words": ["basket", "टोकरी", "टोकरियाँ"], "size": 0.6,
          "parts": [{"shape": "cylinder", "size": [0.4, 0.3, 0.35], "pos": [0, 0.18, 0], "color": "#a0703a"},
                    {"shape": "torus", "size": [0.3, 0.03], "pos": [0, 0.5, 0], "color": "#7a5228"}]}
asked4 = []
with patch.object(ai, "ready", return_value=True), patch.object(ai, "models", return_value=["m"]), \
        patch.object(usage, "studio_call", side_effect=lambda m, p, *a, **k: asked4.append(p) or basket):
    added = vaultmod.prepare(vsid, {"scenes": [{"setup": {"things": [{"thing": "basket"}, {"thing": "banana"}, {"thing": "barrel"}]}}]})
vs = memory.get_series(vsid)
by = {p["id"]: p for p in vs.get("props", [])}
check("a new thing is designed by the AI from shapes, with its Hindi words, and kept in the series",
      "basket" in by and by["basket"].get("recipe") and "टोकरी" in by["basket"]["words"] and len(asked4) == (1 if HAVE_LIB else 2))
check("a built-in thing needs no design, and a library thing gets its model",
      "banana" not in by and (not HAVE_LIB or by.get("barrel", {}).get("model", "").endswith("/barrel")))
lines5 = [("Balu", "देखो उस टोकरी में क्या है?")]
sp5, ws5, t5 = timed(lines5)
spec5 = director.build_spec({"setting": "jungle", "lines": [{"speaker": "Balu", "text": lines5[0][1]}]},
                            dict(vs, characters=jj), kids, "hi", sp5, ws5, t5 + 1, 1, "16:9", "s5", size=(320, 180), fps=12)
check("saying 'टोकरी' shows the series' own basket, built from its shapes",
      any(p["name"] == "vault:basket" and p.get("recipe") for p in spec5["story"]["props"]))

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
_real_src = Path("data/assets/motions/source/quaternius")
if (_real_src / motion_library.FILES[1]).is_file():
    motion_library.SOURCE = _real_src.resolve()   # the downloaded recordings; the library is written to the test's folder
    _real_cmu = Path("data/assets/motions/source/cmu/data")
    if _real_cmu.is_dir():
        motion_library.CMU_SOURCE = _real_cmu.resolve()
    lib = motion_library.build(force=True)
    check("the recorded movements are turned into the Motion Vault's library (40+)", len(lib) >= 40 and motion_library.LIBRARY.is_file())
    ph = lib["talk_on_phone"]
    check("talking on the phone: the right hand up at the ear, the whole time (a loop)",
          ph["loop"] and min(k["arm_r_raise"] for k in ph["keys"]) > _math.radians(90))
    dr = lib["drink"]
    check("drinking: a hand comes up to the mouth and down again",
          max(k.get("arm_l_raise", 0) for k in dr["keys"]) > _math.radians(85) and dr["keys"][-1].get("arm_l_raise", 0) < _math.radians(30))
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

print("ALL PASS")
