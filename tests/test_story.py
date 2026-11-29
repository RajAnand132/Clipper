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
print("ALL PASS")
