"""Roadmap Step 6 (plan 20, Realistic episodes): each part's checks, as it is built.

    python tests/test_realism.py

Part 1: words spoken, actions acted (F); the sky follows the words (E). Offline, no browser."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, ".")
os.environ["PEAKCUT_DATA"] = tempfile.mkdtemp(prefix="peakcut-realism-")
os.environ["PEAKCUT_AI_PROVIDER"] = "none"
os.environ["PEAKCUT_AI_KEY"] = ""

from studio import animals, directions, formats  # noqa: E402
from studio.anim3d import director, story  # noqa: E402


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


# ---------------------------------------------------------------- F. words spoken, actions acted
cases = {
    "भौं-भौं! अपनी पूँछ हिलाते हुए मुझे तो यह जादुई फल लगता है!": "भौं-भौं! (अपनी पूँछ हिलाते हुए) मुझे तो यह जादुई फल लगता है!",
    "ऊ-ऊ! पेड़ की डाली पर लटकते हुए ज़रा बताओ तो सही": "ऊ-ऊ! (पेड़ की डाली पर लटकते हुए) ज़रा बताओ तो सही",
    "बा-आ! अपनी नाक सूंघते हुए यहाँ तो खज़ाने की गंध आ रही है!": "बा-आ! (अपनी नाक सूंघते हुए) यहाँ तो खज़ाने की गंध आ रही है!",
    "भौं-भौं! डरकर पीछे हटते हुए अरे बाप रे!": "भौं-भौं! (डरकर पीछे हटते हुए) अरे बाप रे!",
    "ऊ-ऊ! ताली बजाते हुए हूरा! यह बहुत मज़ेदार है": "ऊ-ऊ! (ताली बजाते हुए) हूरा! यह बहुत मज़ेदार है",
    "Woof! Wagging my tail, I think this is magic fruit!": "Woof! (Wagging my tail) I think this is magic fruit!",
}
check("an action written into the spoken words is put in brackets: the real words stay spoken",
      all(directions.bracket(a) == b for a, b in cases.items()))
check("the voice then says only the words (brackets are never read)",
      animals.stage_free(directions.bracket("भौं-भौं! अपनी पूँछ हिलाते हुए मुझे तो यह जादुई फल लगता है!"))
      == "भौं-भौं! मुझे तो यह जादुई फल लगता है!")
keep = ["देखो माँ! यहाँ हवा में तैरते हुए स्वादिष्ट लड्डू और ताजे फल हैं!",
        "गोलू, देखो! आसमान में वह चमकती हुई रोशनी कैसी अजीब सी लग रही है!",
        "बा-आ! आसमान में उड़ते हुए इन बड़े जहाजों को देखकर मुझे बहुत डर लग रहा है!",
        "ऊ-ऊ! अरे वाह, मुझे भी पेड़ से कूदकर देखना है!",
        "अब हमें इस नक्शे से छिपे हुए खजाने का रास्ता मिल गया है!",
        "(हंसते हुए) अरे वाह, देखो ना!",
        "Look at those floating lights, they are pretty!"]
check("a description that is part of what is said is never moved (floating laddoos, a glowing light, 'I want to jump')",
      all(directions.bracket(t) == t for t in keep))
sc = {"scenes": [{"dialogue": "x", "lines": [
    {"speaker": "Sheru", "text": "भौं-भौं! अपनी पूँछ हिलाते हुए मुझे तो यह जादुई फल लगता है!"},
    {"speaker": "Narrator", "text": "हँसते हुए सब घर लौटे।"},
    {"speaker": "Meera", "text": "चलो घर चलें!"}]}]}
check("a whole script: the dog's direction moved, the narrator and plain lines untouched, the dialogue text follows",
      directions.fix(sc) == 1 and sc["scenes"][0]["lines"][1]["text"] == "हँसते हुए सब घर लौटे।"
      and "(अपनी पूँछ हिलाते हुए)" in sc["scenes"][0]["dialogue"])
told = {
    "गाड़ी की पुरानी सीट पर आराम से बैठते हुए बच्चों को समझाते हुए कहती हैं कि बेटा, रास्ता थोड़ा कठिन है।":
        "(गाड़ी की पुरानी सीट पर आराम से बैठते हुए बच्चों को समझाते हुए) बेटा, रास्ता थोड़ा कठिन है।",
    "गाड़ी के कोने में बैठकर अपनी पूंछ हिलाते हुए मजे से भौंकता है और हवा में सूंघकर कहता है कि मुझे यहाँ खुशबू आ रही है!":
        "(गाड़ी के कोने में बैठकर अपनी पूंछ हिलाते हुए मजे से भौंकता है और हवा में सूंघकर) मुझे यहाँ खुशबू आ रही है!",
    "(अपनी हुडी को ठीक करते हुए) और दूर इशारा करते हुए खुशी से कहता है कि वो देखो! पहाड़ियों के पीछे रोशनी है।":
        "(अपनी हुडी को ठीक करते हुए और दूर इशारा करते हुए खुशी से) वो देखो! पहाड़ियों के पीछे रोशनी है।",
    "Dadi smiles at the children and says, Beta, the road is hard today.": "(Dadi smiles at the children) Beta, the road is hard today.",
}
kept_said = ["मैं कहता हूँ कि यह गाड़ी बहुत पुरानी है।", "I said that we should go home now.", "अरे वाह, मज़ा आ गया!"]
check("a character's line that tells about them ('…बैठते हुए कहती हैं कि बेटा…', '…and says, Beta…'): the telling is "
      "acted (in brackets), only the words after it are said; 'I say that…' stays as said",
      all(directions.bracket(directions.unreport(a)) == b for a, b in told.items())
      and all(directions.unreport(t) == t for t in kept_said)
      and "Never \"कहता है कि\"" in Path("studio/storyteller.py").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- E. the sky follows the words
check("what the sun or moon does is read from the line: sets, rises, or is simply there",
      [story.sky_motion(t) for t in ("देखो सूरज ढल रहा है", "सूरज डूब गया", "सुबह हो गई, सूरज निकल आया", "the sun rose",
                                      "the sun is setting", "आज धूप कितनी अच्छी है", "सूरज")]
      == ["set", "set", "rise", "rise", "set", "stay", "stay"])
series = {"default_language": "hi", "characters": [{"name": "Meera", "species": "Kid"}, {"name": "Raju", "species": "Kid"},
                                                   {"name": "Golu", "species": "Bear"}]}


def sky_spec(text):
    ws = text.split()
    words = [{"w": w, "s": round(0.6 + k * 0.4, 2), "e": round(0.95 + k * 0.4, 2)} for k, w in enumerate(ws)]
    sc = {"setting": "field", "set": {"kit": "field"}, "characters": ["Meera", "Raju", "Golu"],
          "lines": [{"speaker": "Meera", "text": text}]}
    return director.build_spec(sc, series, formats.get("kids_3d"), "hi", [(0.6, 0.6 + len(ws) * 0.4)], words, 8.0, 1,
                               "16:9", "sky", size=(320, 180), fps=12)


for text, motion in (("देखो सूरज ढल रहा है, शाम हो गई", "set"), ("सुबह हो गई, सूरज निकल आया", "rise")):
    sp = sky_spec(text)
    sun = [f for f in sp["story"]["fx"] if f["name"] == "sun"]
    looks = [l for l in sp["story"]["looks"] if l.get("at")]
    check(f"a {'setting' if motion == 'set' else 'rising'} sun: shown {'setting' if motion == 'set' else 'rising'}, the camera on the sky, some (not all) look "
          f"towards the horizon, not straight up",
          sun and sun[0]["motion"] == motion and any(s["kind"] == "sky" for s in sp["shots"])
          and looks and all(l["at"][1] <= 6.0 for l in looks) and all(len(l["who"]) < 3 for l in looks)
          and not any(e["emo"] == "surprised" for e in sp["emotions"]))
sp = sky_spec("आज धूप कितनी अच्छी है")
check("sunshine: the sun is simply there — no sky shot, nobody looks up",
      [f.get("motion") for f in sp["story"]["fx"] if f["name"] == "sun"] == ["stay"]
      and not any(s["kind"] == "sky" for s in sp["shots"]) and not [l for l in sp["story"]["looks"] if l.get("at")])
js = Path("web/studio3d/story.js").read_text(encoding="utf-8")
check("the 3D sun sinks and reddens for a sunset, rises and warms for a sunrise, stays put otherwise",
      'd.motion === "set"' in js and 'd.motion === "rise"' in js)
# ---------------------------------------------------------------- A. film-like camera, B. natural acting
SIZE = director.SIZE
talk = [("Meera", "Raju, did you see the old lamp near the window today?", "happy"),
        ("Raju", "Yes Meera, it was glowing all night long, very strange.", "surprised"),
        ("Meera", "We should look at it closely after school today.", "calm"),
        ("Raju", "Wow! That is a great plan, let us go together!", "excited"),
        ("Meera", "First we finish our homework, then we go.", "calm"),
        ("Raju", "Hmm, okay, but quickly please, I cannot wait!", "happy"),
        ("Meera", "Look there! The lamp is moving by itself!", "scared"),
        ("Raju", "Everyone stay calm, we will be fine together.", "calm")]


def talk_spec(seed_key="talk", n=1, said=None, join=None):
    words, spans, t, lines = [], [], 0.5, []
    for who, text, emo in said or talk:
        s0 = t
        for w in text.split():
            words.append({"w": w, "s": round(t, 2), "e": round(t + 0.3, 2)}); t += 0.36
        spans.append((s0, t)); t += 0.45
        lines.append({"speaker": who, "text": text, "emotion": emo})
    sc = {"setting": "room", "set": {"kit": "room"}, "characters": ["Meera", "Raju"], "lines": lines,
          **({"_join": join} if join else {})}
    return director.build_spec(sc, series, formats.get("kids_3d"), "en", spans, words, t + 1.5, n, "16:9", seed_key,
                               size=(320, 180), fps=12)


sp = talk_spec()
talk_shots = [x for x in sp["shots"] if x["kind"] in SIZE]
jumps = sum(1 for a2, b2 in zip(sp["shots"], sp["shots"][1:]) if a2["kind"] in SIZE and b2["kind"] in SIZE
            and abs(SIZE[a2["kind"]] - SIZE[b2["kind"]]) >= 2)
check("talking is filmed in long, steady shots: no flurry of cuts, no big-small jumps between them",
      len(sp["shots"]) <= 9 and sorted(x["t1"] - x["t0"] for x in talk_shots)[len(talk_shots) // 2] >= 3.5 and jumps == 0)
check("every shot has a move and a height from its mood (push, drift, arc, follow, handheld, ...), never the same move "
      "twice in a row",
      all(x.get("move") and x.get("angle") in ("eye", "low", "high") for x in talk_shots)
      and all(a2.get("move") != b2.get("move") for a2, b2 in zip(sp["shots"], sp["shots"][1:]) if a2.get("move") and b2.get("move")))
check("no cut to someone just because their name is said", not any(x.get("named") for x in sp["shots"]))
acts = [a2["type"] for a2 in sp["actions"]]
check("small gestures on a budget: few nods, pointing only when the words point, no automatic end-of-scene jump every time",
      acts.count("nod") <= 4 and acts.count("point") <= 2
      and sum(1 for k in range(12) if any(a2["type"] == "jump" and a2["t0"] > talk_spec(f"e{k}")["duration"] - 3
                                          for a2 in talk_spec(f"e{k}")["actions"])) < 6)
rt = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
check("every movement eased in and out and varied each time, in the character's own style; talking moves on the words",
      rt.count("eased(c, a, t, (t) =>") >= 29 and "c.moveStyle" in rt and "function aimMove" in rt
      and "the hands and head move on the stressed words" in rt)

# ---------------------------------------------------------------- C. scenes open in different ways
opens = [talk_spec("metro:1", n)["staging"] for n in range(1, 6)]
check("each scene opens its own way (busy, from the back, from the side, together, a reveal): never two alike in a row",
      len(set(opens)) == 5 and all(a2 != b2 for a2, b2 in zip(opens, opens[1:]))
      and talk_spec("metro:1", 1)["staging"] != talk_spec("metro:2", 1)["staging"])

# ---------------------------------------------------------------- G. what a stage direction says, the body does
dsp = talk_spec("dirs", said=[("Meera", "(wagging her tail) Look, I found it!", "happy"),
                              ("Raju", "(laughing) That is so funny, Meera!", "happy"),
                              ("Meera", "(scratching her head) Where did it go now?", "calm")])
done = {(a2["who"], a2["type"]) for a2 in dsp["actions"] if a2.get("direction")}
check("a bracketed direction is acted while the words are spoken: a tail wag, a laugh, a head scratch",
      {t2 for _, t2 in done} >= {"wag", "laugh", "scratch"}
      and all(k in rt for k in ('"wag"', '"sniff"', '"laugh"', '"scratch"', '"tremble"', '"bow"')))
import zlib  # noqa: E402
from studio import sfx  # noqa: E402
sfx_dir = Path(os.environ["PEAKCUT_DATA"]) / "music" / "sfx"
old_dir, sfx.USER_DIR = sfx.USER_DIR, sfx_dir
sfx_dir.mkdir(parents=True, exist_ok=True)
import numpy as np  # noqa: E402
import wave  # noqa: E402
for k2, name in enumerate(("dog_bark.wav", "dog_bark_2.wav", "dog_bark-3.wav")):
    with wave.open(str(sfx_dir / name), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100)
        w.writeframes((np.sin(np.arange(4410) * (0.05 + k2 * 0.05)) * 9000).astype(np.int16).tobytes())
takes = {round(float(abs(sfx.effect(f"dog_bark~{k2}")).sum()), 1) for k2 in range(12)}
sfx.USER_DIR = old_dir
check("your own recorded sounds come in several takes (dog_bark, dog_bark_2, dog_bark-3): a dog does not bark one "
      "recording every time", len(takes) >= 2)

# ---------------------------------------------------------------- L. scenes join with movement, never a fade
from studio import production  # noqa: E402
a_ = {"setting": "park", "set": {"kit": "park", "time": "day"}}
check("how one scene hands over to the next is worked out: the same place, a new place, or later",
      production._join_kind(a_, dict(a_)) == "same"
      and production._join_kind(a_, {"setting": "school", "set": {"kit": "classroom", "time": "day"}}) == "place"
      and production._join_kind(a_, {"setting": "park", "set": {"kit": "park", "time": "night"}}) == "time")
j1 = talk_spec("join", join={"prev": "place", "next": "time"})
j2 = talk_spec("join", join={"prev": "time", "next": "place"})
j3 = talk_spec("join", join={"prev": "same", "next": "same"})
check("a new place is arrived at from above, time passing goes through the sky, the same place carries straight on; "
      "the scene leaves rising up and away or into the sky",
      j1["shots"][0].get("move") == "descend" and j1["shots"][-1]["kind"] == "sky_up"
      and j2["shots"][0]["kind"] == "sky_down" and j2["shots"][-1]["kind"] == "crane_up"
      and j3["shots"][0]["kind"] == "wide" and j3["shots"][-1]["kind"] not in ("sky_up", "crane_up", "pull")
      and all(k in rt for k in ('"sky_up"', '"sky_down"', '"crane_up"', 'move === "descend"')))

# ---------------------------------------------------------------- M2. narration brought to life
nsp = talk_spec("narr", said=[
    ("Narrator", "Meera picked up the ball from the grass.", ""),
    ("Raju", "Throw it to me, Meera!", "excited"),
    ("Narrator", "Raju felt sad, he missed the catch.", ""),
    ("Narrator", "They searched everywhere for hours, under every bush and every tree.", ""),
    ("Narrator", "Later Raju ran across the park to the gate as fast as he could.", "")])
nacts = {(a2["who"], a2["type"]) for a2 in nsp["actions"] if a2.get("narrated")}
check("what the narrator says someone does, they do at the words (Meera picks the ball up; they search; Raju runs)",
      ("meera", "reach_down") in nacts and ("raju", "look_around") in nacts and ("meera", "look_around") in nacts
      and any(w2.get("run") for c2 in nsp["cast"] if c2["id"] == "raju" for w2 in c2["walk"]) and "P.last.run" in rt)
check("a feeling the narrator tells is on the face", any(e2["who"] == "raju" and e2["emo"] == "sad" for e2 in nsp["emotions"]))
nshots = [x for x in nsp["shots"] if x.get("narr")]
check("under the narrator the camera follows who it names, a summary becomes a few short moving views, never a still "
      "picture",
      any(x["kind"] == "medium" and x.get("target") == "raju" and x["move"] == "follow" for x in nshots)
      and sum(1 for x in nshots if x.get("montage")) >= 2
      and all(x.get("move") not in (None, "hold") for x in nshots))
check("a word that only contains an action is not taken for one (खा in दिखाया, दी in नदी, डर in अंदर)",
      not any(rx.search("नदी के अंदर मछलियाँ दिखाई दीं और दिखाया") for a3, rx in director.NARR_ACTS if a3 in ("eat", "give"))
      and not any(rx.search("अंदर") for f3, rx in director.NARR_FEEL if f3 == "scared"))

# ---------------------------------------------------------------- I. picture and sound
fol = sfx.plan_scene({"world": {"preset": "park"},
                      "cast": [{"id": "a", "walk": [{"t0": 1, "t1": 2, "pts": [[0, 0], [4, 0]], "kind": "move", "run": True}]}],
                      "actions": [{"who": "a", "type": "clap", "t0": 3, "t1": 4}, {"who": "a", "type": "eat", "t0": 5, "t1": 6},
                                  {"who": "a", "type": "reach_down", "t0": 7, "t1": 8}]}, [], [], [], {}, 10)
names = [n.split("~")[0] for _, n, _ in fol]
steps = [t3 for t3, n, _ in fol if n.startswith("step_")]
check("what people do is heard: claps in time with the hands, a bite, a thing set down; a run has quick feet",
      names.count("clap") >= 2 and "bite" in names and "set_down" in names
      and len(steps) >= 2 and steps[1] - steps[0] < 0.25)
check("voices sit in the place: a little room sound indoors, a long echo in a cave, nothing added outdoors",
      "aecho" in production._room_sound({"world": {"preset": "room"}})
      and production._room_sound({"world": {"preset": "cave"}}) != production._room_sound({"world": {"preset": "room"}})
      and production._room_sound({"world": {"preset": "park"}}) == "")
from studio import tts  # noqa: E402
check("a robot sounds like a robot (the line's length unchanged)", "robot" in tts.VOICE_FX and "atempo" not in tts.VOICE_FX["robot"])
dawn = director._time_events([{"text": "Next morning the sun rose over the hills.", "s": 0.5, "e": 3.0}],
                             [{"w": "the", "s": 1.6, "e": 1.8}], 8.0)
lsp = talk_spec("later", said=[("Narrator", "A few days later, everyone met at the park again.", ""),
                               ("Meera", "Hello Raju, how are you today?", "happy")])
check("morning comes through the colours of dawn; 'a few days later' goes up into the sky and back, never a fade to black",
      [e3["to"] for e3 in dawn][:1] in (["dawn"], ["later"]) and any(e3["to"] == "day" for e3 in dawn)
      and "DAWN" in rt and "out to black" not in rt
      and any(x["kind"] == "sky_up" for x in lsp["shots"]) and any(x["kind"] == "sky_down" for x in lsp["shots"]))
check("rooms by day are lit all round (faces never in gloom)", "roomLit" in rt)

# ---------------------------------------------------------------- O and P. facing each other; the episode's own opening and ending
check("people in a talk face each other and stay turned to whoever spoke last (no swinging back after every line)",
      "turnTo(before), turnTo(cur)" in rt)
head, cards = production._cards_ass({"_title": {"show": "Metro City", "ep": 2, "title": "The Space Trip", "before": "First Day"},
                                     "_ending": {"next": "The Lost Robot"}}, "en", 1280, 720, 14.0)
check("the first scene opens with the show's title card (and last time's story), the last ends with 'see you next time'; "
      "they pop in and out, never fade",
      "Style: Card" in head and any("Metro City" in c3 for c3 in cards) and any("Episode 2: The Space Trip" in c3 for c3 in cards)
      and any("Last time: First Day" in c3 for c3 in cards) and any("Next time: The Lost Robot" in c3 for c3 in cards)
      and not any("\\fad" in c3 for c3 in cards)
      and production._cards_ass({"_title": {"show": "मेट्रो", "ep": 1, "title": "सैर", "before": ""}}, "hi", 1280, 720, 9.0)[1][0].count("Noto Sans Devanagari") == 1)

# ---------------------------------------------------------------- J and Q. YouTube-safe; the checks after making
from studio import storyteller  # noqa: E402
fm = formats.get("village_heroes")
check("no format copies another show (its name, look and story are our own); every story is told the safety rules",
      not re.search(r"bheem|dholakpur|chutki|kalia|jaggu", " ".join(str(v) for v in (fm["name"], fm.get("description"),
                                                                                   fm.get("visual"), fm.get("story"))), re.I)
      and "imitate another show" in " ".join(storyteller.SAFE_RULE.split())
      and Path("studio/storyteller.py").read_text(encoding="utf-8").count("{SAFE_RULE}") == 3)
pr = Path("studio/production.py").read_text(encoding="utf-8")
check("scenes of a 3D episode are joined straight (their own camera moves carry over): no crossfade, whatever the count",
      'trans = "cut" if anim3d.enabled_for(fmt)' in pr)
check("after making, the episode is looked through for still pictures, black pictures and long silences",
      all(k in pr for k in ("freezedetect", "blackdetect", "silencedetect", "_picture_checks(master")))
# ---------------------------------------------------------------- H. music by place and feeling
from studio import soundtrack  # noqa: E402
kth = soundtrack.theme_for(formats.get("kids_3d"))
said1 = lambda e3: [{"emotion": e3}]  # noqa: E731
check("the place gives a scene its music: a temple devotional, a bazaar folk, a space station synths, a festival "
      "upbeat, night soft; fear and sadness still win; horror shows keep their own sound",
      soundtrack.scene_mood(said1("happy"), kth, place="temple courtyard")[0] == "devotional"
      and soundtrack.scene_mood(said1("calm"), kth, place="village bazaar")[0] == "world"
      and soundtrack.scene_mood(said1("excited"), kth, place="space station")[0] == "synth"
      and soundtrack.scene_mood(said1("happy"), kth, place="birthday party")[0] == "upbeat"
      and soundtrack.scene_mood(said1(""), kth, place="park at night")[0] == "lullaby"
      and soundtrack.scene_mood(said1("sad"), kth, place="temple")[0] == "emotional"
      and soundtrack.scene_mood(said1("calm"), soundtrack.theme_for(formats.get("horror")), place="temple")[0] != "devotional")
check("a feeling varies between a few moods from scene to scene (a happy kids scene: upbeat, playful or quirky)",
      {soundtrack.scene_mood(said1("happy"), kth, place="park", seed=k3)[0] for k3 in range(20)} == {"upbeat", "playful", "quirky"})
reach = {m3 for th3 in soundtrack.THEMES.values() for k3 in ("calm", "tense", "sad", "happy", "wonder")
         for m3 in ([th3[k3]] if isinstance(th3[k3], str) else th3[k3])} | {m3 for m3, _ in soundtrack.PLACE_MOODS}
check("every mood folder can be chosen (none of the 16 sits unused)", set(soundtrack.MOODS) <= reach)
lib = Path(os.environ["PEAKCUT_DATA"]) / "music"
for f3 in ("playful/Holiday Weasel.mp3", "quirky/Holiday Weasel.mp3", "quirky/Other.mp3"):
    (lib / f3).parent.mkdir(parents=True, exist_ok=True); (lib / f3).write_bytes(b"x")
old_lib, soundtrack.MUSIC_DIR = soundtrack.MUSIC_DIR, lib
seen3: set = set()
picks = [soundtrack.music_track("playful", 1, seen3).name, soundtrack.music_track("quirky", 1, seen3).name]
soundtrack.MUSIC_DIR = old_lib
check("a track in two mood folders is still never used twice in one episode", picks == ["Holiday Weasel.mp3", "Other.mp3"])
# ---------------------------------------------------------------- no two episodes alike, not talking heads
st_ = storyteller
kids3 = st_.shapes_for("kids", [], "show:1")
check("each episode's three ideas get three different story shapes", len(set(kids3)) == 3 and all(s in st_.EPISODE_SHAPES for s in kids3))
lately = ["chase", "mix_up", "journey", "competition", "the_plan", "rescue"]
check("a shape the show used lately is not offered again while others are left",
      not set(st_.shapes_for("kids", lately, "show:7")) & set(lately))
light = [s for s, (_d, t) in st_.EPISODE_SHAPES.items() if "light" in t.split()]
check("once every shape has been used, the one used longest ago comes back first",
      st_.shapes_for("kids", light, "show:30", 1) == [light[0]])
check("a horror show never gets a comedy shape; explainers and news keep their own format",
      not {"mix_up", "competition", "big_day", "role_swap"} & set(st_.shapes_for("horror", [], "h:1", 9))
      and st_.shapes_for("doc", [], "d:1") == [] and st_.shapes_for("motivation", [], "m:1") == [])
past = {"past_episodes": [{"shape": "chase"}, {"pitch": {"shape": "secret"}}, {"shape": "not_a_shape"}]}
check("the shapes of past episodes are read from the episode or the pitch it was made from",
      st_.recent_shapes(past) == ["chase", "secret"])
rule = st_.variety_rule(12)
check("the script is told: at most a third talk scenes, never two in a row, never opening on talk, every scene doing something",
      "At most 4" in rule and "never two" in rule and "scene 1 is never" in rule and '"activity"' in rule
      and all(k in rule for k in st_.SCENE_KINDS))
vc = st_.variety_check([{"scene_kind": "talk"}, {"scene_kind": "talk", "activity": "x"}, {"scene_kind": "chase", "activity": "y"}])
check("a written script's variety is measured (talk in a row, missing kinds, scenes with nothing done)",
      vc["talk_in_a_row"] == 2 and vc["missing"] == ["travel", "discovery or reveal"] and vc["no_activity"] == [1])
src_ = Path("studio/storyteller.py").read_text(encoding="utf-8")
check("the script and its ideas carry the shape and the scene kinds, and the acting is told what the scene is",
      "{_shape_rule(shape)}{variety_rule(target_scenes)" in src_ and '"scene_kind": {"type": "STRING"}' in src_
      and "WHAT THIS SCENE IS" in src_ and "STORY SHAPES" in src_)


def kind_spec(kind, kit, text):
    wd, spans, lines_, t = [], [], [], 0.5   # the same narration twice: the first line opens the scene
    for _ in range(2):
        s0 = t
        for w in text.split():
            wd.append({"w": w, "s": round(t, 2), "e": round(t + 0.3, 2)}); t += 0.36
        spans.append((s0, t)); t += 0.45
        lines_.append({"speaker": "Narrator", "text": text, "emotion": "calm"})
    sc = {"setting": kit, "set": {"kit": kit, "time": "morning"}, "characters": ["Meera", "Raju"], "scene_kind": kind,
          "activity": "walking to the temple on the hill", "lines": lines_}
    return director.build_spec(sc, series, formats.get("kids_3d"), "en", spans, wd, t + 2.0, 2, "16:9",
                               f"kind:{kind}", size=(320, 180), fps=12)


calm_text = "The morning was bright and the little lane was quiet and full of colour and light today."
check("a montage scene's narration becomes quick moving views of the place",
      any(s.get("montage") for s in kind_spec("montage", "village", calm_text)["shots"])
      and not any(s.get("montage") for s in kind_spec("quiet", "village", calm_text)["shots"]))
check("a travel scene puts the cast on the road from its first line, the camera travelling with them",
      (kind_spec("travel", "village", calm_text)["world"] or {}).get("road")
      and not (kind_spec("quiet", "village", calm_text)["world"] or {}).get("road"))
page_ = Path("web/index.html").read_text(encoding="utf-8")
jobs_src = Path("studio/acting_jobs.py").read_text(encoding="utf-8")
check("each scene's acting gets 150 s, written on the server two scenes at a time, a failed scene tried up to 3 times",
      'Studio: scene acting", s.get("title", ""), timeout=150' in src_ and "TRIES = 3" in jobs_src and "AT_ONCE = 2" in jobs_src
      and "/draft/acting" in page_ and "function serDraftPoll" in page_)
check("each kept script's card counts its acting, lines and prompts; Approve and Queue wait until it is ready",
      "function serKeptHealth(" in page_ and 'class="ser-kept-counts"' in page_ and 'class="ser-kept-bottom"' in page_
      and "function serScriptHealth" in page_ and 'id="ser_gate"' in page_
      and "if (!h.ready) return toast(" in page_)
check("while an episode is made, every progress bar shows a moving band (even at 0%) and the spinners keep turning",
      ".pp-bar.live::after" in page_ and "@keyframes pp-sweep" in page_ and "const serSweep = () =>" in page_
      and page_.count("${serSpin()}") >= 3)
check("the series tabs: AI Pitches -> Script Review & Approval -> Production -> Episodes; Production follows what is made",
      '{ t: "prod", icon: "🎬", label: "Production"' in page_ and 'else if (S.serTab === "prod") {' in page_
      and page_.index('{ t: "script", icon: "📝"') < page_.index('{ t: "prod", icon: "🎬"') < page_.index('{ t: "episodes"')
      and 'S.serTab = "prod";   // straight to the Production tab' in page_ and 'id="ser_tab_prod_sub"' in page_
      and 'S.serTab !== "prod" ? serProdBannerHtml' in page_)
init_src = Path("studio/anim3d/__init__.py").read_text(encoding="utf-8")
check("Things is a tab after Character Vault and Locations (not a header button; no second Show settings button); its "
      "delete sits on the picture's corner and asks first; a thing's picture is the thing alone on a plain studio",
      '{ t: "things", icon: "📦"' in page_ and page_.index('{ t: "places"') < page_.index('{ t: "things"')
      and 'data-act="th-open" style=' not in page_ and "✏️ Show settings</button>" not in page_
      and 'class="btn sm icon th-del"' in page_ and 'ask(`Delete “${d.name}”?`' in page_
      and 'world["preset"] = "studio_plain"' in init_src and 'c["hide"] = 0.0' in init_src
      and "studio_plain:" in Path("web/studio3d/sets.js").read_text(encoding="utf-8"))
import subprocess as _sp  # noqa: E402
fp_code = ("import sys; sys.path.insert(0, '.'); from studio import production, formats\n"
           "s = {'characters': [{'name': n, 'species': 'Kid', 'visual_anchor': n} for n in ('Chotu', 'Bhooton', 'Dadi Ji')]}\n"
           "fmt = formats.get('kids_3d')\n"
           "sc = production.normalize_scene({'setting': 'kitchen', 'characters': ['Bhooton', 'Chotu', 'Dadi Ji'], 'lines': "
           "[{'speaker': 'Chotu', 'text': 'Hello'}, {'speaker': 'Dadi Ji', 'text': 'Come'}]}, s, fmt, 'en')\n"
           "print(production._content_hash(sc, fmt, fmt['aspect_ratio']), [c['name'] for c in sc['cast']])\n")
fps = {_sp.run([sys.executable, "-c", fp_code], capture_output=True, text=True, env={**os.environ, "PYTHONHASHSEED": str(k)}).stdout.strip()
       for k in (1, 2, 3, 4, 5)}
check("a scene's fingerprint is the same at every start of PeakCut (its cast in a fixed order): a finished scene is "
      "never drawn again after a restart", len(fps) == 1 and "['Bhooton', 'Chotu', 'Dadi Ji']" in next(iter(fps)))
from studio import production as _prod  # noqa: E402
_s3 = {"characters": [{"name": n, "species": "Kid", "visual_anchor": n} for n in ("Chotu", "Bhooton", "Dadi Ji")]}
_f3 = formats.get("kids_3d")
_sc3 = _prod.normalize_scene({"setting": "kitchen", "characters": ["Bhooton", "Chotu", "Dadi Ji"],
                              "lines": [{"speaker": "Chotu", "text": "Hello"}]}, _s3, _f3, "en")
import itertools as _it  # noqa: E402
_old = _prod._content_hash(_sc3, _f3, _f3["aspect_ratio"], [_prod.anim3d.characters.design_for(c, _f3) for c in reversed(_sc3["cast"])])
check("a scene finished before this fix (its cast then in a random order) is still recognised as unchanged",
      _prod._same_content(_old, _prod._content_hash(_sc3, _f3, _f3["aspect_ratio"]), _sc3, _f3, _f3["aspect_ratio"])
      and not _prod._same_content("0123456789abcdef", _prod._content_hash(_sc3, _f3, _f3["aspect_ratio"]), _sc3, _f3, _f3["aspect_ratio"]))
from unittest.mock import patch as _patch  # noqa: E402
from studio import series as _series, memory as _mem  # noqa: E402
_epd = _mem.SERIES_DIR / "resume-show" / "episodes" / "ep_001"
_epd.mkdir(parents=True, exist_ok=True)
(_epd / "script.json").write_text('{"title": "T", "scenes": [{"lines": []}]}', encoding="utf-8")
_seen = {}
with _patch.object(_series, "start_episode_production", side_effect=lambda sid, n, sc, keep_finished=False, **k: _seen.update(k=keep_finished, sc=sc) or {"ok": True}):
    _series.resume_episode_production("resume-show", 1)
    plain = _seen["k"]
    _series.save_episode_script("resume-show", 1, {"title": "T, changed", "scenes": [{"lines": []}], "_draft_id": "x", "_resume": {}})
    _series.resume_episode_production("resume-show", 1)
check("a stopped episode resumes keeping every finished scene; once its script is changed in Script Review, the "
      "changes are saved into it and only the changed scenes are made again",
      plain is True and _seen["k"] == "unchanged" and _seen["sc"]["title"] == "T, changed" and "_draft_id" not in _seen["sc"])
check("no queue buttons beside Approve or Resume (every approved episode is in the common queue already); a reopened "
      "episode's script says to resume it from the banner or Production",
      'data-act="ser-approve-queue"' not in page_ and 'data-act="ser-prod-queue"' not in page_
      and "Resume it with <b>▶ Resume production</b> in the banner above" in page_)
check("several episodes at once: Production lists each with its own buttons (the followed one marked); the banner "
      "resumes the only one by number, or opens the queue when there are several; Approve names the episode it makes",
      "function serProdBannerHtml" in page_ and "🌙 Open the queue" in page_ and "Resume Episode ${n}" in page_
      and "👁 Following (below)" in page_ and "Approve & Start Full Production${S.draftNextEp ? ` · Episode ${S.draftNextEp}`" in page_)
check("whatever is being loaded shows a turning loader, never the words alone (queue, movements, things, settings…)",
      ".ldr::before" in page_ and '<div class="ldr">Loading the queue…</div>' in page_
      and '<div class="ldr">Loading the movements…</div>' in page_ and '<div class="ldr">Loading the things…</div>' in page_
      and '<p class="sub">Loading the queue…</p>' not in page_)
srv_ = Path("studio/server.py").read_text(encoding="utf-8")
check("a new thing's picture arrives without a reload (the stand-in is never cached; it is asked again for up to 3 "
      "minutes, on the picture as drawn now); every small spinner exists and keeps turning in the sidebar",
      'media_type="image/svg+xml", headers={"Cache-Control": "no-store"}' in srv_ and 'cache: n > 0 ? "reload"' in page_
      and "n < 30" in page_ and re.search(r"\n\s+\.spin \{", page_) and '<div class="ldr" style="padding:60px 20px">Loading Series Studio' in page_)
check("an open show has no language picker in its header (chosen in New Show, changed in ✏️ Edit); the button is "
      "'New Show' (a show can be a picture, a video or a series), with no '3D series' left in its labels",
      'searchPicker("ser_lang_select"' not in page_ and "New 3D Series" not in page_ and '➕ New Show</button>' in page_
      and 'modalPick("ss_lang", "Language"' in page_)
# ---------------------------------------------------------------- 2 December: what the first two episodes of a show showed
from studio.anim3d import props as _pr  # noqa: E402
check("times, places, the set's walls and floor, body parts and worn clothes never become things; real things do",
      all(_pr.not_a_thing(w) for w in ("night", "graveyard", "old wooden floor", "wind", "nose", "hat", "sunlight", "forest"))
      and not any(_pr.not_a_thing(w) for w in ("magic lamp", "ticket", "biscuit", "cart", "magnifying glass", "halwa")))
check("the weather a line mentions is never made into a thing",
      _pr.script_things({"scenes": [{"mentions": [{"what": "wind", "kind": "weather"}, {"what": "night", "kind": "thing"},
                                                  {"what": "golden key", "kind": "thing"}]}]}) == ["golden key"])
_w = [{"w": w, "s": 0.4 + k * 0.4, "e": 0.7 + k * 0.4} for k, w in enumerate("अरे यह गाड़ी तो बहुत तेजी से डोल रही है".split())]
_cues = story.find_cues([{"speaker": "Bhooton", "text": "अरे यह गाड़ी तो बहुत तेजी से डोल रही है"}], [(0.4, 5.0)], _w, 6.0)
check("'यह गाड़ी तो बहुत तेजी से' (this cart, very fast) is one vehicle, not 'many': a number counts only before its thing",
      [c.get("count") for c in _cues if c["name"] == "car"] == [None])
check("several of one thing stand on spots of their own (the first two used to share one)",
      len(set(director.SPREAD)) == len(director.SPREAD) == 5)
_props_t = {"story": {"props": [{"id": "p1", "name": "vault:ticket", "size": 0.2}, {"id": "p2", "name": "vault:ghost"},
                                {"id": "p3", "name": "lantern"}]}}
_sh = director._tidy_shots([{"kind": "wide", "t0": 0, "t1": 0.3}, {"kind": "two", "t0": 0.3, "t1": 6},
                            {"kind": "insert", "t0": 6, "t1": 9, "target": "p1"}, {"kind": "insert", "t0": 9, "t1": 12, "target": "p2"},
                            {"kind": "insert", "t0": 12, "t1": 14, "target": "p3"}, {"kind": "scenic", "t0": 14, "t1": 28},
                            {"kind": "crane_up", "t0": 28, "t1": 29}], _props_t["story"], 29)
check("shots tidied: no 0.3 s flash at the start, no cut to a tiny or shapeless thing, a place shot of 14 s becomes 5 s "
      "and then the characters; the scene-joining move stays",
      [s["kind"] for s in _sh] == ["two", "insert", "scenic", "wide", "crane_up"] and _sh[0]["t0"] == 0
      and _sh[2]["t1"] - _sh[2]["t0"] == 5.0 and all(a["t1"] == b["t0"] for a, b in zip(_sh, _sh[1:])))
_blk = Path("studio/anim3d/blocking.py").read_text(encoding="utf-8")
_rt = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
check("calm movement: automatic steps rest 14 s, never lurch, do not hop out and straight back; people keep apart; "
      "the view is never blocked and the fog never whites out a high shot",
      "AUTO_REST = 14.0" in _blk and "(_half(c) + _half(o)) * 0.9" in _blk and _blk.count("auto=True") >= 7
      and "function clearView()" in _rt and "function fogForCamera()" in _rt and "const hidden = clearView();" in _rt)
check("the word being said is yellow in episode captions",
      'EPISODE_WORD_COLOUR = "FFD21F"' in Path("studio/production.py").read_text(encoding="utf-8"))
check("deleting a kept script asks first, naming its set, option and take",
      'ask("Delete this script?", `${which}' in page_)
check("any button stays busy until its request has finished, even when the page draws itself again meanwhile",
      "const BUSY = new Map();" in page_ and "busyRefresh(true)" in page_ and "if (key) BUSY.delete(key);" in page_)
check("a long script shows a running clock on its button and every other Write button waits",
      "function writeScriptBtn" in page_ and 'id="ser_write_clock"' in page_ and "S.writingScript" in page_
      and "writeScriptBtn(`p:${cur?.id" in page_ and "writeScript(`p:${set?.id" in page_)   # (the set and option: no other set looks busy)
said_n = "Look at the big tree over there now"
wn = [{"w": w, "s": round(0.5 + i * 0.36, 2), "e": round(0.8 + i * 0.36, 2)} for i, w in enumerate(said_n.split())]
noisy = {"setting": "village", "set": {"kit": "village"}, "characters": ["Meera", "Raju"],
         "lines": [{"speaker": "Meera", "text": said_n, "emotion": "calm",
                    "do": [{"who": "Meera", "act": "None"}, {"who": "Narrator", "act": "null"},
                           {"who": "Meera and Raju (implied group setup via narrator context or just Meera)", "act": "wave"},
                           {"who": "Meera", "act": "point", "target": "tree", "at": "tree"}]}]}
sp_n = director.build_spec(noisy, series, formats.get("kids_3d"), "en", [(0.5, 0.5 + len(wn) * 0.36)], wn, 6.0, 1,
                           "16:9", "noisy", size=(320, 180), fps=12)
dropped_n = " ".join((sp_n.get("acting") or {}).get("dropped") or [])
check("'None' actions and the AI's own reasoning never show up as things that could not be done",
      "None" not in dropped_n and "null" not in dropped_n and "implied" not in dropped_n)
fx_c, fz_c = director._footprint({"name": "cart", "scale": 1.45})
mv = director._with_things_moves({"things": [{"who": "k", "act": "walk_to", "thing": "cart", "line": 0, "t": 1.0}]},
                                 [{"id": "k", "x": -1.9, "z": -0.2, "design": {}}], [{"moves": []}],
                                 [{"id": "c1", "name": "cart", "how": "set", "x": 0.24, "z": -2.6, "scale": 1.45}], {})
import inspect as _insp
check("walking to a big thing stops clear of it (Kallu stood inside a 4 m cart)",
      fx_c > 3.5 and "VEHICLE_BOX" in _insp.getsource(director._footprint)
      and "fx > 1.2" in _insp.getsource(director._with_things_moves))
check("nobody walks into a thing standing in the place, and sitting on a cart is sitting on its seat",
      "set_things = [(float(p[\"x\"]), float(p[\"z\"]), *_footprint(p))" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "things=set_things + pops" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "for tx, tz, rx, rz in things or []" in _blk
      and 'p.get("name") in SEAT_THINGS or p.get("name") in VEHICLES' in Path("studio/anim3d/director.py").read_text(encoding="utf-8"))
check("a long skirt (gown, saree) folds up over the lap when sitting, and its steps stay small",
      "function drapeSkirts(c)" in _rt and "drapeSkirts(S.cast[id]); restOnGround" in _rt and "c.skirt || c.drapes" in _rt
      and "g.userData.drape" in Path("web/studio3d/parts.js").read_text(encoding="utf-8"))
_rt2 = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
check("a feeling never shakes where a character stands (the camera aims there: 'scared' shook the whole picture)",
      "c.root.position.x += Math.sin(t * 40)" not in _rt2 and "Math.sin(u * 38)" not in _rt2
      and "const emotionSpan" in _rt2 and "c.body.position.x += Math.sin(since * Math.PI * 2 * 4) * 0.012 * shiver" in _rt2)
_pg = Path("web/index.html").read_text(encoding="utf-8")
check("Resume and Stop stop looking busy once accepted (a stopped episode never shows 'Resuming…' after a restart)",
      re.search(r"/resume`, \{\}\);\s*done\(\);", _pg) is not None and re.search(r"/stop`, \{\}\);\s*done\(\);", _pg) is not None)
_rt3 = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
_life3 = Path("web/studio3d/life.js").read_text(encoding="utf-8")
_post3 = Path("web/studio3d/post.js").read_text(encoding="utf-8")
check("the camera eases after a walking character (their walk averaged a moment either side), never jerking",
      "function steadyCamera(c, t)" in _rt3 and "steadyCamera(S.cast[id], t)" in _rt3 and "c.camX ?? c.root.position.x" in _rt3)
check("feelings (face and body) come on and go off over about half a second, one stretch across lines",
      "function feelK(t, who)" in _rt3 and "const k = emo ? feelK(t, c.id) : 0;" in _rt3 and "c._feelK ?? 1" in _life3)
check("walks pick up speed, curve round corners and turn into the walk; tails and hair never switch in one frame",
      "function roundCorners(pts)" in _rt3 and "V * u * u / (2 * a)" in _rt3 and "(t - P.last.t0) / 0.35" in _rt3
      and "const mix = (a, b) => a + (b - a) * m;" in _life3 and "walkK = clamp01(amt);" in _rt3)
check("blinks are uneven (now and then twice) and the eyes glance away now and then",
      "function oneBlink(ph)" in _rt3 and "a double blink" in _rt3 and "a glance now and then" in _life3)
check("motion blur: three moments of a moving frame blended, never across a cut, and only when something moves",
      "const SHUTTER = 1 / 48;" in _rt3 and "never blend two shots" in _rt3 and "moments.forEach(m =>" in _post3
      and "BLUR_MIN" in _rt3)
from studio import smoothness as _sm  # noqa: E402
import inspect as _i2  # noqa: E402
check("every finished episode is checked for a shaking or stop-go picture (in What's on screen)",
      "smoothness.problems(master" in Path("studio/production.py").read_text(encoding="utf-8")
      and 'tr.step("checks", "running", f)' in Path("studio/production.py").read_text(encoding="utf-8")
      and "on_frac" in _i2.getsource(_sm.measure)
      and "irfft2" in _i2.getsource(_sm._shift) and "SUSTAIN" in _i2.getsource(_sm.measure))
import subprocess as _sp  # noqa: E402
with tempfile.TemporaryDirectory() as _td:
    _shake, _pan = Path(_td) / "shake.mp4", Path(_td) / "pan.mp4"
    for _out, _x in ((_shake, r"100+if(mod(n\,2)\,10\,0)"), (_pan, "40+n*1.5")):
        _sp.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=3",
                 "-vf", f"crop=320:180:{_x}:90,scale=640:360", "-pix_fmt", "yuv420p", str(_out)], check=True)
    _m1, _m2 = _sm.measure(_shake), _sm.measure(_pan)
    check("the smoothness check finds a picture shaking back and forth, and leaves a smooth pan alone",
          len(_m1["shakes"]) == 1 and not _m2["shakes"] and len(_m2["hitches"]) == 0)
from studio import originality as _orig  # noqa: E402
_sa = {"title": "मीरा का खोया तोता", "synopsis": "मीरा और राजू बगीचे में खोया तोता ढूँढते हैं",
       "cast": ["Meera", "Raju"], "scenes": [{"setting": "garden", "lines": [
           {"speaker": "Meera", "text": "राजू देखो पेड़ के ऊपर कुछ चमक रहा है शायद वही तोता है"},
           {"speaker": "Raju", "text": "चलो सीढ़ी लेकर आते हैं और धीरे से उसे नीचे बुलाते हैं"}]}]}
_sb = {"title": "टीना का खोया तोता", "synopsis": "टीना और मोनू बगीचे में खोया तोता ढूँढते हैं", "cast": ["Tina", "Monu"],
       "scenes": [{"setting": "garden", "lines": [
           {"speaker": "Tina", "text": "मोनू देखो पेड़ के ऊपर कुछ चमक रहा है शायद वही तोता है"},
           {"speaker": "Monu", "text": "चलो सीढ़ी लेकर आते हैं और धीरे से उसे नीचे बुलाते हैं"}]}]}
_sc = {"title": "समुद्र किनारे रेत का किला", "synopsis": "दोस्त समुद्र किनारे सबसे ऊँचा रेत का किला बनाते हैं",
       "cast": ["Meera"], "scenes": [{"setting": "beach", "lines": [
           {"speaker": "Meera", "text": "लहरें आने से पहले हमें दीवार ऊँची करनी होगी जल्दी करो"}]}]}
_cab, _cac = _orig.compare(_sa, _sb), _orig.compare(_sa, _sc)
check("a story told again with other names is found as a near-copy; a different story is not",
      _cab["story"] >= _orig.STORY_SAME and _cac["story"] < 0.1 and _cac["title"] < _orig.TITLE_SAME)
check("every kept script shows whether it is like an episode already made, before approving (a warning only)",
      '"copies": copies' in Path("studio/drafts.py").read_text(encoding="utf-8") and "function serCopiesText(copies)" in page_
      and 'row("🔁", "Original"' in page_ and "Very like ${esc(serCopiesText(copies))}" in page_)
from studio import production as _prod, tts as _tts  # noqa: E402
_fxs = {"name": "t", "characters": [{"name": "Raka", "species": "monster", "visual_anchor": "big green monster"},
                                     {"name": "Meera"}], "default_language": "hi"}
_fxn = _prod.normalize_scene({"setting": "village", "lines": [
    {"speaker": "Meera", "text": "(फ़ोन पर बात करते हुए) हाँ माँ, मैं आ रही हूँ"}, {"speaker": "Raka", "text": "मैं बहुत भूखा हूँ"},
    {"speaker": "Meera", "text": "(लाउडस्पीकर पर) सब लोग सुनो!"}, {"speaker": "Meera", "text": "(comic face) चलो चलें"}]},
    _fxs, formats.get("kids_3d"), "hi")
check("voices fit the moment: on the phone, through a loudspeaker, a monster's deep voice (the same length)",
      [ln.get("voice_fx") for ln in _fxn["lines"]] == ["phone", "monster", "megaphone", None]
      and {"phone", "megaphone", "monster", "robot"} <= set(_tts.VOICE_FX) and "atempo=1.25" in _tts.VOICE_FX["monster"])
_ctl = {i for i in range(32)} - {9, 10, 13}   # a hidden control character in code ("\b" written as a backspace)
_ctl_in = [str(f) for f in list(Path("studio").rglob("*.py")) + list(Path("web/studio3d").glob("*.js")) + [Path("web/index.html")]
           if "__pycache__" not in f.parts and any(ord(ch) in _ctl for ch in f.read_text(encoding="utf-8", errors="ignore"))]
check("no hidden control characters in the code (they broke the words 'mall' and 'flight' in the place finder)",
      not _ctl_in)
from studio.anim3d import sets as _sets3  # noqa: E402
check("a scene in a mall gets the mall, a flight the airport", _sets3._first(_sets3.__dict__[next(
    k for k, v in vars(_sets3).items() if isinstance(v, list) and v and isinstance(v[0], tuple) and len(v[0]) == 2
    and isinstance(v[0][0], str))], "we walk around a mall") == "mall")
with tempfile.TemporaryDirectory() as _td2:
    _ff = Path(_td2) / "x_3d.faces.json"
    _fd = {f"{i / 24:.3f}": ([[0.70, 0.92]] if 48 <= i < 120 else [[0.3, 0.5]]) for i in range(0, 192)}
    _fd.update({f"{i / 24:.3f}": [[0.75, 0.9]] for i in range(150, 154)})   # a face passing for a moment: ignored
    _ff.write_text(json.dumps(_fd), encoding="utf-8")
    _pl = _prod._caption_places(_ff, int(1080 * 0.89), 1080, 8.0)
    check("captions go up to the top while a face is under them, and come back after (a moment's pass is ignored)",
          _pl is not None and len(_pl) == 3 and _pl[0][2] == int(1080 * 0.89) and _pl[1][2] == int(1080 * 0.13)
          and abs(_pl[1][0] - 2.0) < 0.05 and abs(_pl[1][1] - 5.0) < 0.1 and _pl[2][2] == int(1080 * 0.89))
check("the faces in every frame are noted while drawing, kept with each piece and used for the captions",
      "function faceSpans()" in _rt3 or "function faceSpans()" in Path("web/studio3d/runtime.js").read_text(encoding="utf-8"))
_pl2 = [{"speaker": "Narrator", "text": "रात गहरी थी…"}, {"speaker": "Meera", "text": "कौन है वहाँ?"},
        {"speaker": "Raju", "text": "(डरते हुए) मुझे नहीं पता!", "emotion": "scared"},
        {"speaker": "Meera", "text": "भागो!", "emotion": "scared"}, {"speaker": "Meera", "text": "जल्दी चलो"},
        {"speaker": "Narrator", "text": "और वे भाग गए"}]
check("pauses are acted: long after '…', a beat after a question, quick when scared, short when the same one goes on",
      [_tts.pause_after(_pl2, i) for i in range(len(_pl2))] == [0.75, 0.5, 0.2, 0.25, 0.45, 0.35])
_cs = {"name": "t", "characters": [{"name": n, "species": "human"} for n in ("Meera", "Raju", "Tara")], "default_language": "en"}
def _cmk(setting, set_=None, vp=""):
    sc = {"setting": setting, "characters": ["Meera", "Raju", "Tara"], "visual_prompt": vp, "lines": [
        {"speaker": "Meera", "text": "Look at the old well near the big tree"}, {"speaker": "Raju", "text": "Yes let us go there now"},
        {"speaker": "Tara", "text": "I am coming too"}]}
    if set_:
        sc["set"] = set_
    return _prod.normalize_scene(sc, _cs, formats.get("kids_3d"), "en")
_cw = [{"w": w, "s": i * 0.4, "e": i * 0.4 + 0.3} for i, w in enumerate("Look at the old well near the big tree Yes let us go there now I am coming too".split())]
_csp = [(0, 3.6), (3.8, 6.4), (6.6, 8.0)]
_ca = director.build_spec(_cmk("village square", {"kit": "village", "time": "dusk", "weather": "rain"}), _cs, formats.get("kids_3d"),
                          "en", _csp, _cw, 9.0, 1, "16:9", "c:1", size=(320, 180), fps=12)
_carry = _prod._carry_from(_ca)
def _cnext(setting, vp, idx):
    sc = _cmk(setting, vp=vp)
    sc["_after"] = _carry
    return director.build_spec(sc, _cs, formats.get("kids_3d"), "en", _csp, _cw, 9.0, idx, "16:9", "c:1", size=(320, 180), fps=12)
_cb, _cc, _cd = _cnext("village square", "", 2), _cnext("village square", "the next morning at the square", 3), _cnext("forest clearing", "", 4)
_order = lambda sp: [c["id"] for c in sorted(sp["cast"], key=lambda c: c["x"])]  # noqa: E731
check("the next scene in the same place goes on from where the last ended: time, weather, who stands where",
      (_cb["world"]["time"], _cb["world"]["weather"]) == ("dusk", "rain") and _order(_cb) == sorted(_carry["spots"], key=lambda k: _carry["spots"][k][0])
      and _cc["world"]["time"] == "morning" and (_cd["world"]["time"], _cd["world"]["weather"]) == ("morning", "clear"))
from studio.anim3d import onscreen as _ons  # noqa: E402
_ms = _ons.measures({"duration": 60, "shots": [{"kind": "wide", "t0": 0, "t1": 10, "target": "a"},
                                                 {"kind": "close", "t0": 10, "t1": 10.5, "target": "a"},
                                                 {"kind": "medium", "t0": 10.5, "t1": 60, "target": "a"}],
                     "cast": [{"walk": [{"kind": "in"}]}], "actions": []})
check("each scene's numbers: shots and their lengths, wide-to-close jumps, moves a minute, with warnings",
      _ms["shots"] == 3 and _ms["shortest"] == 0.5 and _ms["size_jumps"] == 1 and _ms["moves_per_min"] == 1.0
      and len(_ms["warnings"]) == 3 and "sc.measures.moves_per_min" in Path("web/index.html").read_text(encoding="utf-8"))
_pp = Path("studio/production.py").read_text(encoding="utf-8")
check("a show can have its captions in Roman letters (Hinglish) instead of its own script, chosen in Show settings",
      "cap_words = roman.words(words)" in _pp and "all_words = roman.words(all_words)" in _pp
      and '"caption_script"' in Path("studio/memory.py").read_text(encoding="utf-8") and 'id="ss_capscript"' not in page_
      and '"ss_capscript"' in Path("web/index.html").read_text(encoding="utf-8"))
from studio import soundtrack as _st  # noqa: E402
from unittest.mock import patch as _patch  # noqa: E402
_seen = []
_real_motif = _st._motif
with _patch.object(_st, "_motif", side_effect=lambda th, sd, tune="": (_seen.append(sd), _real_motif(th, sd, tune))[1]):
    _th = _st.theme_for(formats.get("kids_3d"))
    _st.build_score([(0, 40, "calm", 2)], 40, 111, _th, show_seed=7)
    _st.build_score([(0, 40, "calm", 2)], 40, 222, _th, show_seed=7)
check("the show's own tune is the same in every episode (from the show, not the episode) and closes it too",
      _seen == [7, 7] and "show_seed=providers.stable_seed(series.get(\"id\", \"\"), 0)" in _pp)
_setsjs = Path("web/studio3d/sets.js").read_text(encoding="utf-8")
check("Britain looks British: phone and post boxes, lamps, brick terraces in town; stone walls and hedges in the country",
      _sets3._first(_sets3.CULTURE_RULES, "a pub in the uk") == "british" and _sets3._first(_sets3.CULTURE_RULES, "duke street") is None
      and _sets3._first(_sets3.CULTURE_RULES, "a street in London") == "british"
      and "export function dressBritish(K, name)" in _setsjs and "function terraces(K" in _setsjs
      and 'if (cult === "british") dressBritish(K, name);' in _setsjs and "dressBritish({ scene, w, R" in _rt3)
check("motion blur starts from black (the sky colour added in washed day scenes white)",
      "renderer.setClearColor(0x000000, 1); renderer.setRenderTarget(accum)" in _post3 or
      "renderer.setClearColor(0x000000, 1); renderer.setRenderTarget(accum)" in Path("web/studio3d/post.js").read_text(encoding="utf-8"))
from studio import lipsync as _ls, fetch_assets as _fa  # noqa: E402
check("Rhubarb mouth shapes: in the full download, read once per scene voice, into the 3D mouths",
      "lipsync" in _fa.EVERYTHING and "lipsync" in _fa.status() and _ls.download_url().endswith(".zip")
      and "sc[\"_mouth\"] = _mouth_shapes(audio" in _pp and "function mouthAt(t, who)" in Path("web/studio3d/runtime.js").read_text(encoding="utf-8"))
with tempfile.TemporaryDirectory() as _td3:
    _ed = Path(_td3)
    (_ed / "episode_001_master.mp4").write_bytes(b"x" * 20000)
    _gone = ["scene_01_final.mp4", "scene_01_3d.mp4", "scene_01_3d.faces.json", "scene_01_shot00.mp4", "scene_01_l03.mp3",
             "scene_01.lipsync.wav", "scene_01.json", "scene_01.scene.json", "scene_01.voice.json", "scene_01.mp3",
             "scene_01.ass", "scene_01.mouth.json", "scene_01_shot00.jpg", "scene_01_shot00.prompt",
             "scene_01_shot00.provider", "scene_01_shot00_ai.mp4", "scene_01_shot00_ai.made", "scene_01_raw.mp4",
             "episode_001_score.wav"]
    _kept = ["episode_001_master.mp4", "episode_001_short.mp4", "script.json", "onscreen.json", "progress.json",
             "episode_001_narrative_77ea85b40e.mp3"]
    for _n in _gone + _kept[1:]:
        (_ed / _n).write_bytes(b"x")
    (_ed / ".scene_01_3d_chunks").mkdir()
    _prod.cleanup_episode_intermediates(_ed, 1)
    check("a finished episode keeps only what PeakCut reads afterwards (videos, script, What's on screen, progress, narrator)",
          all((_ed / n).is_file() for n in _kept) and not any((_ed / n).exists() for n in _gone)
          and not (_ed / ".scene_01_3d_chunks").exists())
with tempfile.TemporaryDirectory() as _td4:   # no master: nothing is deleted
    (Path(_td4) / "scene_01.mp3").write_bytes(b"x")
    _prod.cleanup_episode_intermediates(Path(_td4), 1)
    check("an episode without its master keeps every file (it can be resumed)", (Path(_td4) / "scene_01.mp3").is_file())
check("an AI video clip already made for the same picture, words and length is used again, not paid for again",
      'made = raw.with_suffix(".made")' in Path("studio/production.py").read_text(encoding="utf-8"))
from studio import episode_queue as _eq  # noqa: E402
_pg2 = Path("web/index.html").read_text(encoding="utf-8")
_qf = Path(tempfile.mkdtemp()) / "q.json"
with _patch.object(_eq, "_file", return_value=_qf), _patch.object(_eq.memory, "get_series", return_value={"title": "Show"}):
    _eq.note_finished("s1", 1, {"status": "completed", "render_seconds": 60}, {"title": "A", "scenes": [{}]})
    _eq.note_finished("s1", 2, {"status": "failed", "error": "boom"}, {"title": "B"})
    _eq.note_finished("s1", 3, {"status": "interrupted"}, {"title": "C"})
    _eq.note_finished("s1", 1, {"status": "completed"}, {"title": "A again"})
    _f1 = _eq.finished()
    _eq.clear_finished("done")
    _f2 = _eq.finished()
check("Completed and Failed hold only the episodes that finished while being made (a stop is neither), each cleared on its own",
      [x["title"] for x in _f1["done"]] == ["A again"] and [x["title"] for x in _f1["failed"]] == ["B"]
      and not _f2["done"] and len(_f2["failed"]) == 1
      and "episode_queue.note_finished(series_id, ep_num" in Path("studio/series.py").read_text(encoding="utf-8")
      and 'data-do="clear" data-which="${curTab}"' in Path("web/index.html").read_text(encoding="utf-8")
      and 'data-act="q-open-ep"' in _pg2)
_vis = Path("studio/visuals.py").read_text(encoding="utf-8")
check("no drawing copies another show's characters or village (Bheem, Chutki, Raju, Kalia, Dholakpur), and its old id still opens",
      not re.search(r"bheem|chutki|kalia|dholakpur|ढोलकपुर|भीम|चुटकी|कालिया", _vis, re.I)
      and formats.get("chhota_bheem")["id"] == "village_heroes" and "cocomelon" not in Path("studio/formats.py").read_text(encoding="utf-8").lower())
check("Rhubarb is given full paths (it runs in its own folder: a short name was looked for there and not found)",
      "Path(audio).resolve().with_suffix" in Path("studio/lipsync.py").read_text(encoding="utf-8"))
from studio import pitch_store as _ps  # noqa: E402
_pd = {"sets": [{"id": "s1", "pitches": [{"title": "घड़ी का राज़"}, {"title": "नक्शा"}]},
                {"id": "s2", "pitches": [{"title": "घड़ी का राज़ (The Watch)"}, {"title": "रसोई", "made_ep": 1}]}], "chosen": {}}
with tempfile.TemporaryDirectory() as _td4, _patch.object(_ps.memory, "SERIES_DIR", Path(_td4)),         _patch.object(_ps.memory, "get_series", return_value={"episodes": [
            {"episode_num": 1, "status": "completed", "title": "रसोई"},
            {"episode_num": 2, "status": "completed", "title": "घड़ी का राज़", "pitch": None}]}):
    _ps._mark_made("x", _pd)
check("a finished episode marks the pitch it came from even when the link was lost (by its title), the right one",
      _pd["sets"][0]["pitches"][0].get("made_ep") == 2 and not _pd["sets"][1]["pitches"][0].get("made_ep")
      and _pd["sets"][1]["pitches"][1]["made_ep"] == 1)
from studio import hindi_names as _hn  # noqa: E402
_hs = {"scenes": [{"lines": [{"speaker": "Chotu", "text": "बिलkul सही! Kallu, रास्ता रोको। (Kallu looks at Dadi Ji) DADI JI, OK?"}],
                   "dialogue": "x"}]}
_hc = _hn.fix_script(_hs, {"Kallu": "कल्लू", "Dadi Ji": "दादी जी", "Chotu": "छोटू"})
_ht = _hs["scenes"][0]["lines"][0]["text"]
check("Hindi shows: names and stray English words are written in Hindi letters (directions in brackets stay)",
      _ht == "बिलकुल सही! कल्लू, रास्ता रोको। (Kallu looks at Dadi Ji) दादी जी, ओके?" and _hc == 4
      and "कल्लू" in _hs["scenes"][0]["dialogue"]
      and [_hn.to_devanagari(w) for w in ("Kallu", "Chotu", "Chintoo", "Priya", "Halwai")] == ["कल्लू", "छोटू", "चिंटू", "प्रिया", "हलवाई"]
      and _hn.name_hindi({"name": "Dadi Ji"}) == "दादी जी" and _hn.name_hindi({"name": "X", "name_hi": "एक्स"}) == "एक्स")
from studio import storyteller as _stl  # noqa: E402
check("the script writer is told how each name is written in Hindi; the voice preview and captions use Hindi letters",
      "[in the Hindi lines always written: कल्लू]" in _stl._hi_name({"name": "Kallu"}, "hi") and _stl._hi_name({"name": "Kallu"}, "en") == ""
      and "hindi_names.fix_script(script, names)" in Path("studio/series.py").read_text(encoding="utf-8")
      and "hindi_names.fix_script(script, names)" in Path("studio/server.py").read_text(encoding="utf-8")
      and "hindi_names.to_devanagari(m.group(0))" in Path("studio/production.py").read_text(encoding="utf-8")
      and 'id="char_name_hi"' in Path("web/index.html").read_text(encoding="utf-8"))
from studio.anim3d import photoreal as _pr  # noqa: E402
_sk0, _su0 = _pr.skies, _pr.surfaces
_pr.skies = lambda: {i: {"file": i + ".jpg", "sun_u": 0.5, "sun_v": 0.2, "lum": 0.3, "horizon": "#aabbcc", "top": "#5588cc"}
                     for i in _pr.all_skies()}
_pr.surfaces = lambda: {i: {"size": 2.0, "avg": [0.2, 0.2, 0.2]} for i in _pr.all_surfaces()}
try:
    _w1 = _pr.pick({"preset": "village", "time": "dusk", "weather": "clear", "seed": 11, "mood": "sunset"})
    _w2 = _pr.pick({"preset": "village", "time": "dusk", "weather": "clear", "seed": 11, "mood": "sunset"})
    _wr = _pr.pick({"preset": "village", "time": "noon", "weather": "rain", "seed": 11})
    _wi = _pr.pick({"preset": "kitchen", "time": "noon", "weather": "clear", "seed": 3})
    _wd = _pr.pick({"preset": "graveyard", "time": "night", "weather": "fog", "seed": 3, "mood": "dark"})
    _ws = _pr.pick({"preset": "studio_plain", "seed": 3})
    check("real skies and ground: the same place gets the same sky; by time and weather; rooms a real floor, no sky; "
          "the studio and horror's dark scenes stay as they were",
          _w1 == _w2 and _w1["sky"]["id"] in _pr.SKIES["dusk"] and _w1["ground"]["id"] in _pr.SURFACES["grass"]
          and _wr["sky"]["id"] in _pr.SKIES["overcast"] and "sky" not in _wi and _wi["floor"]["id"] in _pr.SURFACES["tiles"]
          and "sky" not in _wd and _ws == {})
finally:
    _pr.skies, _pr.surfaces = _sk0, _su0
_pjs = Path("web/studio3d/photo.js").read_text(encoding="utf-8")
from studio import fetch_assets as _fa2  # noqa: E402
check("the photo sky and surfaces: only in the film look, in the scene's own colours, fading as the light changes; "
      "in the full download",
      '=== "toon"' in _pjs and "lk * pow(ck, vec3(uGrade))" in _pjs and "c / Math.max(0.01, avg[i])" in _pjs
      and "photo *= 1 - u" in Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
      and "photoreal" in _fa2.EVERYTHING and "photoreal" in _fa2.status()
      and '("/skies/", photoreal.SKY_DIR)' in Path("studio/anim3d/worker.py").read_text(encoding="utf-8"))
from studio.anim3d import animals as _an, story as _sty, props as _prp  # noqa: E402
_fs0 = _an.for_story
try:
    _an.for_story = lambda n: None   # without the download: the new animal words mean nothing, a dog is the old shape
    _no = (_sty._match("गाय"), _sty._match("कुत्ता"), _prp.look_of(None, "dog"))
    _an.for_story = lambda n: {"url": f"/animals/{n}.fbx", "height": 1.0} if n in _an.ANIMALS else None
    _yes = (_sty._match("गाय"), _sty._match("भेड़ें"), _prp.look_of(None, "dog"))
finally:
    _an.for_story = _fs0
_ajs = Path("web/studio3d/animals.js").read_text(encoding="utf-8")
check("animals that really move: only with the download (else as before); idle, walk or run worked out from the time; "
      "two things never put in one spot; in the full download",
      _no[0] is None and _no[1] and _no[1][0] == "dog" and "animal" not in _no[2]
      and _yes[0] and _yes[0][0] == "cow" and _yes[1] and _yes[1][0] == "sheep" and _yes[2].get("animal")
      and "want.time = ((t % d) + d) % d" in _ajs and "cloneSkinned(src)" in _ajs
      and "if not any(abs(x - tx) < half + th for tx, th in taken)" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "animals" in _fa2.EVERYTHING and "animals" in _fa2.status()
      and '("/animals/", animals.DIR)' in Path("studio/anim3d/worker.py").read_text(encoding="utf-8"))
from studio import render as _rd  # noqa: E402
_w3 = [{"w": "चलो", "s": 0.1, "e": 0.4}, {"w": "दादी", "s": 0.45, "e": 0.8}]
_a_noto = _rd.build_ass(_w3, 0, 2, "", "bounce", [], 0, 600, show_hook=False, script="hi")
_a_odd = _rd.build_ass(_w3, 0, 2, "", "bounce", [], 0, 600, show_hook=False, script="hi", script_font="no-such-font")
_rd_has = lambda k: _rd.hindi_font(k)[0] == _rd.HINDI_FONTS[k][0]  # noqa: E731
check("a Hindi show's caption font from Show settings (Noto when not chosen, unknown or not downloaded); "
      "emoji drawn from the downloaded Noto Color Emoji on any computer; in the full download",
      "Noto Sans Devanagari" in _a_noto and "Noto Sans Devanagari" in _a_odd
      and all((_rd_has(k) or _rd.hindi_font(k)[0] == "Noto Sans Devanagari") for k in _rd.HINDI_FONTS)
      and any("NotoColorEmoji.ttf" in f for f in _rd.EMOJI_FONTS) and "fonts" in _fa2.EVERYTHING
      and "caption_font" in Path("studio/memory.py").read_text(encoding="utf-8")
      and 'script_font=str(series.get("caption_font") or "")' in Path("studio/production.py").read_text(encoding="utf-8")
      and 'modalPick("ss_capfont"' in Path("web/index.html").read_text(encoding="utf-8"))
from studio import instruments as _ins, soundtrack as _snd, music_library as _ml  # noqa: E402
_m0 = _ins._meta
try:
    _ins._meta = lambda: {}   # without the download: the tune is the old synth, every instrument "not there"
    _t_none = _snd._motif({"base": "calm", "name": "kids"}, 7, "piano")
finally:
    _ins._meta = _m0
_t_synth = _snd._motif({"base": "calm", "name": "kids"}, 7, "synth")
check("each show's tune on a real instrument (the show's choice, else one fitting its music; the old synth without "
      "the download or when chosen); the same notes either way; tracks turned off on the Music page are never picked; "
      "in the full download",
      len(_t_none) == len(_t_synth) and abs(float(abs(_t_none - _t_synth).max())) < 1e-6
      and _ins.tune_for("lullaby") == "glock" and _ins.tune_for("synth") == "" and _ins.tune_for("calm", "noir") == "piano"
      and _ins.tune_for("xyz", "noir") == "vibes" and _ml.track_file("calm", "../x.mp3") is None
      and _ml.track_file("nope", "a.mp3") is None and _ml.safe_name("a/b?c*.MP3").endswith(".mp3")
      and "music_library.off()" in Path("studio/soundtrack.py").read_text(encoding="utf-8")
      and "tune_instrument" in Path("studio/memory.py").read_text(encoding="utf-8")
      and 'tune=str(series.get("tune_instrument") or "")' in Path("studio/production.py").read_text(encoding="utf-8")
      and "function serMusicPage()" in Path("web/index.html").read_text(encoding="utf-8")
      and "instruments" in _fa2.EVERYTHING and "instruments" in _fa2.status())
from studio.anim3d import walks as _wk  # noqa: E402
_hum = {"type": "human", "age": "adult"}
check("walking styles from real people: who they are first (a king proud, a guard marching, a robot a robot), then "
      "how they feel (sad, happy, angry, scared; a happy child skips), a hurry rushes; animals keep their walk; "
      "only with the download (else the cartoon walk); a narrated run keeps its run; in the full download",
      _wk.style_for("the king of the village", _hum) == "Proud" and _wk.style_for("a police officer", _hum, "sad") == "March"
      and _wk.style_for("Robo", {"type": "robot"}, "happy") == "Robot" and _wk.style_for("Raju", _hum, "sad") == "Depressed"
      and _wk.style_for("Meera", {"type": "human", "age": "child"}, "happy") == "Skip"
      and _wk.style_for("Dadaji", {"type": "human", "age": "old"}, "happy") == "Old"
      and _wk.style_for("Raju", _hum, "", 2.5) == "Rushed" and _wk.style_for("a thief", _hum) == "Tiptoe"
      and _wk.style_for("Chiki the monkey", {"type": "animal"}, "sad") == "" and _wk.style_for("Raju", _hum) == "Neutral"
      and "if not _walks.have():" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "P.last.run || P.last.len < 1.5 ? null : P.last.style" in Path("web/studio3d/runtime.js").read_text(encoding="utf-8")   # (a step or two: a plain step)
      and "export function styledWalk" in Path("web/studio3d/motion.js").read_text(encoding="utf-8")
      and "walks" in _fa2.EVERYTHING and "walks" in _fa2.status() and "CC BY 4.0" in _wk.CREDIT)
from studio import drafts as _dr  # noqa: E402
_page = {"scenes": [{"lines": [{"speaker": "Meera", "text": "(runs) चलो!"}]}]}   # the page's copy, before the acting
_srv = {"scenes": [{"lines": [{"speaker": "Meera", "text": "चलो!", "do": [{"act": "run"}]}], "_acting": "done",
                    "_acting_for": "(runs) चलो!", "setup": {"things": ["ball"]}}]}   # the acting tidied the line
_saved = {"scenes": [dict(_page["scenes"][0])]}
_dr._keep_server_acting(_srv, _saved)
_edited = {"scenes": [{"lines": [{"speaker": "Meera", "text": "चलो, घर चलें!"}]}]}   # really rewritten on the page
_dr._keep_server_acting(_srv, _edited)
_ix = Path("web/index.html").read_text(encoding="utf-8")
check("acting written while a script is open reaches the page even when it tidied the lines (the words it was written "
      "for count as the same scene), and the page's next save never wipes it; a scene really rewritten keeps the page's",
      _dr.has_acting(_saved["scenes"][0]) and _saved["scenes"][0]["lines"][0]["text"] == "चलो!"
      and not _dr.has_acting(_edited["scenes"][0]) and "_acting_for" in _dr.ACTING_KEYS
      and 'sc["_acting_for"] = _said(sc)' in Path("studio/drafts.py").read_text(encoding="utf-8")
      and "serSaid(sn) !== srv._acting_for" in _ix)
_hs = {"cast": ["Kabeer", "Rustam Bhai", "Meera"], "scenes": [{"lines": [{"speaker": "कबीर", "text": "चलो!"},
       {"speaker": "रुस्तम भाई", "text": "शाबाश!"}], "visual_prompt": "x"}]}
_st_src = Path("studio/storyteller.py").read_text(encoding="utf-8")
check("a Hindi show's cast counts in either spelling (Kabeer speaks as कबीर: not 'missing'); a scene added with "
      "Generate Next Scene gets its lines (one per speaker) and so its acting, also when retried",
      _dr.health(_hs)["cast_missing"] == ["Meera"] and "_parse_dialogue" not in _st_src
      and "scene = dict(scene, lines=lines_from_dialogue(series_id, scene))" in _st_src
      and "hiOf(n)" in Path("web/index.html").read_text(encoding="utf-8"))
import inspect as _insp  # noqa: E402
from studio import progress as _pg, tts as _tts2  # noqa: E402
check("a scene's timer on the production panel counts from when it began (server clock), never back to 0 between "
      "updates; recording voices shows line by line (4 / 15) with its bar",
      "since" in _insp.getsource(_pg) and "serTick(x.since)" in Path("web/index.html").read_text(encoding="utf-8")
      and "on_line" in _insp.signature(_tts2.synthesize_lines).parameters
      and 'on_line=lambda k, n: at("voice", frac=k / max(1, n), done=k, total=n)' in Path("studio/production.py").read_text(encoding="utf-8"))
from studio.anim3d import director as _dir5, blocking as _blk5  # noqa: E402
_ser5 = {"characters": [{"name": "Kabeer", "name_hi": "कबीर", "visual_anchor": "a boy batsman"},
                        {"name": "Pappu", "species": "dog", "visual_anchor": "a puppy"}]}
_sc5 = {"lines": [{"speaker": "कबीर", "text": "चलो!"}, {"speaker": "Narrator", "text": "x"}],
        "characters": ["Kabeer", "कबीर", "पप्पू", "Pappu"]}
_c5 = _dir5._cast_for(_sc5, _ser5, {"id": "kids_3d"})
_rt5 = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
check("one person once, in their own look, whatever spelling the script uses (कबीर is Kabeer, पप्पू is Pappu the dog), "
      "and their lines are theirs (not the narrator's), in their own voice",
      [c["name"] for c in _c5] == ["Kabeer", "Pappu"] and _dir5._canon_name("कबीर", _ser5) == "Kabeer"
      and "_canon_name(ln.get(\"speaker\"), series)" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "_same_name(sp, str(x.get(\"name\") or \"\"))" in Path("studio/production.py").read_text(encoding="utf-8"))
check("the shot's character is the one in focus (a medium shot of the dog had the street behind him sharp); a batsman "
      "with the story's bat shows one bat; PeakCut's own small steps rest 14 s and do not step back and forth; "
      "a long narration shows the people, not only the place",
      "else if (tgt && tgt.root.visible) fp = headPos(tgt);" in _rt5
      and "own.holdName === p.name" in Path("web/studio3d/story.js").read_text(encoding="utf-8")
      and _blk5.AUTO_REST >= 14 and "or not flinch" in Path("studio/anim3d/blocking.py").read_text(encoding="utf-8")
      and "a long narration: the place first, then the story's people" in Path("studio/anim3d/director.py").read_text(encoding="utf-8"))
from studio import tts as _tts6  # noqa: E402
_kids6 = [{"name": n, "species": "Little Boy", "visual_anchor": "a little boy"} for n in ("A", "B", "C", "D", "E", "F")]
_tts6.spread_voices(_kids6, "hi", "hi-IN-MadhurNeural")
_all6 = [{"voice_id": "hi-IN-MadhurNeural", "voice_rate": "+0%", "voice_pitch": "+0Hz"}] + _kids6
_br6 = _dir5._break_long([{"kind": "two", "target": "a", "other": "b", "t0": 0.0, "t1": 20.0},
                          {"kind": "scenic", "t0": 20.0, "t1": 40.0}])
check("every character's voice is clearly different from the others and from the narrator (six boys in Hindi, which "
      "has two voices: pitched 12 Hz or more apart, then the offline voices); kept apart whenever an episode starts "
      "fresh, and a voice the AI suggests is only used when it is clearly different",
      not any(_tts6.voices_close(a, b) for i, a in enumerate(_all6) for b in _all6[i + 1:])
      and "tts.spread_voices(chars, lang" in Path("studio/series.py").read_text(encoding="utf-8")
      and "if not any(tts.voices_close(tried, u) for u in used):" in Path("studio/series.py").read_text(encoding="utf-8"))
check("a long speech is cut into views of about 6 s (a two-shot is not held 15 s; places stay as they are); a first "
      "line under the opening gets its own shot; the holding hand gestures little (no pot before the face); a ball "
      "is a play ball, not a beach ball",
      len(_br6) == 4 and max(x["t1"] - x["t0"] for x in _br6[:3]) <= 7.0 and _br6[-1]["kind"] == "scenic"
      and "if len(shots) == 1 and shots[0].get(\"t1\")" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "(c.holding ? 0.3 : 1)" in _rt5 and "SphereGeometry(0.17, 24, 16)" in Path("web/studio3d/story.js").read_text(encoding="utf-8"))
# ---------------------------------------------------------------- 3 December: vanishing, things in hands, scene links
_rt7 = Path("web/studio3d/runtime.js").read_text(encoding="utf-8")
_st7 = Path("web/studio3d/story.js").read_text(encoding="utf-8")
from studio.anim3d import blocking as _blk7  # noqa: E402
check("nobody blinks out mid-shot: whoever is in the camera's way is left out of the whole shot (decided once, from "
      "poses through the shot); walking off they go far past the edge of the set before they are gone",
      "function shotBlockers(sh)" in _rt7 and "for (const o of shotBlockers(sh))" in _rt7 and _blk7.OFF_SET >= 20)
_L7 = [{"who": "meera", "text": "Raju, did you see the old lamp near the window today?"},
       {"who": "kabeer", "text": "देखो, मेरी नई गेंद!"},
       {"who": None, "text": "मीरा के हाथ में गेंद है।"},
       {"who": "meera", "text": "(गेंद हाथ में घुमाते हुए) अब मेरी बारी है!"}]
check("a small thing shown as one's own is in the hand (not on the ground beside them); one said to be somewhere "
      "else is not; the narrator's goes to who talks next when their direction names it",
      director._carrier(_L7, 0, "meera", "lamp") is None and director._carrier(_L7, 1, "kabeer", "ball") == "kabeer"
      and director._carrier(_L7, 2, None, "ball") == "meera")
check("a thing in a hand is hand-sized (a ball a fist, not a head), in the free hand when the right holds the "
      "character's own thing; its close-up stands back with the place and who is near it; the bubble's puffs are small "
      "and flat; people in front of the focus are blurred less",
      "export const HELD" in _st7 and "ball: 0.2," in _st7 and "function freeHand(c, name)" in _st7
      and "Math.max(1.1, ly + 0.5)" in _st7 and "s.scale.z = 0.45; g.add(s); }" in _st7
      and "if (front) S.look.aperture *= 0.4;" in _rt7)
from studio import production as _prod7  # noqa: E402
_dup7 = _prod7.normalize_scene({"lines": [{"speaker": "Meera", "text": "Hello there!"},
                                          {"speaker": "Meera", "text": "Hello there!"},
                                          {"speaker": "Raju", "text": "Hi!"}]}, series, formats.get("kids_3d"), "en")
check("scene changes are told: a new place opens with them arriving (who works there is already there), a card "
      "names the place or the later time, the script writer must link scenes, and a line written twice is said once",
      len(_dup7["lines"]) == 2
      and _prod7._place_card({"set": {"place": "market"}}, "hi", "place") == "बाज़ार"
      and _prod7._place_card({"set": {"time": "dusk"}}, "en", "time") == "Evening, a little later"
      and "elif carry and not same_place and len(cast):" in Path("studio/anim3d/director.py").read_text(encoding="utf-8")
      and "SCENES CONNECT" in Path("studio/storyteller.py").read_text(encoding="utf-8"))
print("ALL PASS")
