"""Real 3D animation (studio/anim3d): character designs, the Director, and a real headless render.

    python tests/test_anim3d.py

No AI key and no internet: the voice is a stand-in tone. The render part runs only when Chrome or Edge is
installed (it says so and skips otherwise)."""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
data = Path(tempfile.mkdtemp(prefix="peakcut-3d-"))
os.environ["PEAKCUT_DATA"] = str(data)
os.environ["PEAKCUT_ACCOUNTS"] = "0"   # the Studio pages as the one owner (tests/run.py turns sign-in on for the others)
os.environ["PEAKCUT_IMAGE_PROVIDERS"] = "procedural"
os.environ["PEAKCUT_3D_HEIGHT"] = "360"      # small and quick for the test
os.environ["PEAKCUT_3D_FPS"] = "12"

from studio import ai, anim3d, concat, formats, production, tts  # noqa: E402
from studio.anim3d import characters as toon, director  # noqa: E402

ai.ready = lambda: False   # offline: no AI calls (a new kind of place, a new movement) from a test, on anyone's key


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


# ---------------------------------------------------------------- designs
d = toon.design_for({"name": "Bhalu Bhai", "species": "Brown Bear", "visual_anchor": "big brown bear with a red scarf"})
check("a bear becomes an animal toon with a scarf", d["type"] == "animal" and d["snout"] == "bear" and d.get("accessory") == "scarf")
check("hindi species words work", toon.design_for({"name": "Moti", "species": "बिल्ली"})["ears"] == "pointy")
g = toon.design_for({"name": "Dadi", "species": "grandma", "visual_anchor": "kind old woman"})
check("a grandma is an old woman with glasses", g["type"] == "human" and g["age"] == "old" and g["gender"] == "f" and g["glasses"])
k = toon.design_for({"name": "Kabir", "species": "Human Detective"})
check("a detective wears a fedora", k["type"] == "human" and k.get("hat") == "fedora")
check("robots are robots", toon.design_for({"name": "Zip", "species": "little robot"})["type"] == "robot")
check("a rice ball spirit is a critter with a seaweed band",
      toon.design_for({"name": "Onigiri", "species": "Rice Ball Spirit"}) == {**toon.design_for({"name": "Onigiri", "species": "Rice Ball Spirit"}), "type": "critter", "band": True})
check("'bearded man' is not a bear", toon.design_for({"name": "Raju", "species": "bearded man"})["type"] == "human")
check("designs are stable", toon.design_for({"name": "X", "species": "cat"}) == toon.design_for({"name": "X", "species": "cat"}))
check("a hand-set toon value wins", toon.design_for({"name": "X", "species": "cat", "toon": {"fur": "#000000"}})["fur"] == "#000000")

# ---------------------------------------------------------------- director
series = {"id": "s", "characters": [
    {"name": "Bhalu", "species": "bear", "visual_anchor": "brown bear, red scarf", "voice_id": "hi-IN-MadhurNeural"},
    {"name": "Chintu", "species": "little boy", "visual_anchor": "orange cap, blue shirt", "voice_id": "hi-IN-SwaraNeural"}]}
fmt = formats.get("kids_3d")
sc = production.normalize_scene({"setting": "autumn forest", "lines": [
    {"speaker": "Chintu", "text": "Namaste Bhalu! Look what I found!", "emotion": "excited"},
    {"speaker": "Bhalu", "text": "Wow, a magic stone?", "emotion": "surprised"},
    {"speaker": "Narrator", "text": "And so their adventure began."},
    {"speaker": "Chintu", "text": "Let's go find out!", "emotion": "happy"}]}, series, fmt)
spans = [(0.0, 2.0), (2.4, 4.0), (4.4, 6.2), (6.6, 8.0)]
words = [{"w": "Namaste", "s": 0.1, "e": 0.6}, {"w": "Wow", "s": 2.5, "e": 2.9}]
spec = director.build_spec(sc, series, fmt, "en", spans, words, 9.5, 1, "16:9", "k")
ids = [c["id"] for c in spec["cast"]]
check("the cast is the speakers (the narrator is not on screen)", ids == ["chintu", "bhalu"])
check("the world follows the setting", spec["world"]["preset"] == "forest_autumn")
# (plan 20 part C: a scene opens one of five ways — busy, from the back, from the side, together, a reveal — so an
# arriving opening walks someone in, and the others have everyone already there)
check("the first scene opens its own way: arriving ones walk in, busy and reveal ones are already there",
      spec["staging"] in ("busy", "back", "side", "together", "reveal")
      and (spec["staging"] in ("busy", "reveal") or any(w["kind"] == "in" for c in spec["cast"] for w in c["walk"])))
check("a greeting makes the speaker wave", any(a["type"] == "wave" and a["who"] == "chintu" for a in spec["actions"]))
check("listeners share a surprise", any(e["who"] == "chintu" and e["emo"] == "surprised" for e in spec["emotions"]))
# (plan 20 part B: the happy ending varies — a clap, a hop, a wave, a jump or nothing — it used to be a jump every time)
check("a happy ending is one small move at most, never everyone jumping, and short",
      sum(a["type"] == "jump" for a in spec["actions"]) <= 1
      and sum(a["type"] in ("jump", "clap", "bounce") and a["t0"] >= 8.0 for a in spec["actions"]) <= 1
      and all(a["t1"] - a["t0"] <= 1.3 for a in spec["actions"] if a["type"] == "jump"))
sh = spec["shots"]
check("shots cover the whole scene without gaps", sh[0]["t0"] == 0 and sh[-1]["t1"] == 9.5 and
      all(abs(a["t1"] - b["t0"]) < 1e-6 for a, b in zip(sh, sh[1:])))
check("no shot is shorter than 1.5 s (except a closing one)", all(s["t1"] - s["t0"] >= 1.5 for s in sh[:-1]))
check("lip-sync words know who says them", spec["words"][0]["who"] == "chintu" and spec["words"][1]["who"] == "bhalu")
horror = director.pick_world({"setting": "old house"}, formats.get("horror"), {}, 1)
check("horror is dark", horror["mood"] in ("dark", "night"))
check("hindi settings pick worlds", director.pick_world({"setting": "गाँव का बाज़ार"}, fmt, {}, 2)["preset"] == "bazaar"
      and director.pick_world({"setting": "गाँव की गली"}, fmt, {}, 2)["preset"] == "village"
      and director.pick_world({"setting": "शहर की सड़क"}, fmt, {}, 2)["preset"] == "city_street")
check("narrated scenes still show the stars", [c["id"] for c in director.build_spec(
    production.normalize_scene({"dialogue": "Once upon a time."}, series, fmt), series, fmt, "en", [(0, 2)], [], 3, 2, "16:9")["cast"]]
    == ["bhalu", "chintu"])


# ---------------------------------------------------------------- blocking: where people come in from, and moving
from studio.anim3d import blocking  # noqa: E402


def spec_for(setting, lines, idx=2, key="b", d=2.6):
    spans, t = [], 0.3
    for _ in lines:
        spans.append((t, t + d))
        t += d + 0.4
    sc = {"setting": setting, "lines": [{"speaker": w, "emotion": e, "text": x} for w, e, x in lines]}
    return director.build_spec(sc, series, fmt, "hi", spans, [], t + 0.5, idx, "16:9", key)


chat = [("Chintu", "happy", "Bhalu, chalo khelte hain!"), ("Bhalu", "calm", "Haan, kyon nahin."),
        ("Chintu", "excited", "Wah, kitna maza!"), ("Bhalu", "happy", "Bilkul.")]
lefts = set()
for k in range(12):
    sp = spec_for("forest", chat, key=f"left{k}")
    lefts.add(min(sp["cast"], key=lambda c: c["x"])["id"])
check("the first speaker is not always the one on the left", lefts == {"chintu", "bhalu"})
starts = set()
for k in range(30):
    sp = spec_for("ट्रेन के डिब्बे के अंदर", chat, idx=1, key=f"train{k}")
    for c in sp["cast"]:
        for w in c["walk"]:
            if w["kind"] == "in":
                starts.add(tuple(w["pts"][0]))
check("inside a train, people come in by the coach door or from the camera's side, never through the wall",
      starts and all(abs(x) < 5 for x, z in starts) and any(z < -9 for x, z in starts))
rooms = set()
for k in range(30):
    sp = spec_for("school classroom", chat, idx=1, key=f"room{k}")
    rooms |= {tuple(w["pts"][0]) for c in sp["cast"] for w in c["walk"] if w["kind"] == "in"}
check("in a room, people come in by a side door (or from the camera's side)",
      rooms and all((abs(abs(x) - 10.3) < 0.01 and z == 3.3) or z == 10.5 for x, z in rooms))
sides = set()
for k in range(40):
    sp = spec_for("village", chat, idx=1, key=f"out{k}")
    sides |= {("left" if w["pts"][0][0] < 0 else "right") if w["pts"][0][1] < 10 else "front"
              for c in sp["cast"] for w in c["walk"] if w["kind"] == "in"}
check("outdoors, people come in from the left, the right and the front", sides == {"left", "right", "front"})
arrive = spec_for("village", [("Chintu", "calm", "Bhalu kahan hai?"), ("Chintu", "worried", "Bahut der ho gayi."),
                              ("Bhalu", "happy", "(पास आकर) Main aa gaya!")])
b = next(c for c in arrive["cast"] if c["id"] == "bhalu")
check("'(पास आकर)' on a first line: they walk in as they start to speak", b["show"] and 1.0 <= b["show"] < 6.3 and b["walk"][0]["kind"] == "in")
check("no shot points at someone before they have walked in",
      all(not (s.get("target") == "bhalu" or s.get("other") == "bhalu") or s["t0"] + 0.3 >= b["show"] for s in arrive["shots"]))
check("their arrival gets a wide shot", any(s["kind"] == "wide" and b["show"] <= s["t0"] <= b["walk"][0]["t1"] for s in arrive["shots"]))
back = spec_for("village", [("Chintu", "calm", "Dekho!"), ("Chintu", "calm", "Wahan dekho!"), ("Bhalu", "scared", "(पीछे हटते हुए) Arre baap re!"), ("Chintu", "calm", "Darro mat.")])
bb = next(c for c in back["cast"] if c["id"] == "bhalu")
check("'(पीछे हटते हुए)' steps back", any(w["kind"] == "move" and w["pts"][1][1] < w["pts"][0][1] for w in bb["walk"]))
bye = spec_for("village", [("Chintu", "happy", "Aaj bahut maza aaya."), ("Bhalu", "happy", "Achha, ab main chalta hoon, alvida!")])
gone = next(c for c in bye["cast"] if c["id"] == "bhalu")
check("saying goodbye in the last line, they walk off", gone["hide"] and gone["walk"][-1]["kind"] == "out")
long = spec_for("forest", [("Chintu", "calm", "Ek baat batao.")] + [("Narrator", "calm", "Dher saari baatein hui.")] * 8, d=4.0)
check("nobody stands frozen: someone moves in a long scene", sum(len(c["walk"]) for c in long["cast"]) >= 3)
ok = True
for sp in [arrive, back, bye, long] + [spec_for("village", chat, idx=1, key=f"x{k}") for k in range(10)]:
    for c in sp["cast"]:
        ws = c["walk"]
        ok &= all(a["t1"] <= b2["t0"] + 1e-6 for a, b2 in zip(ws, ws[1:]))      # one walk at a time
        ok &= all(abs(a["pts"][-1][0] - b2["pts"][0][0]) < 0.02 and abs(a["pts"][-1][1] - b2["pts"][0][1]) < 0.02
                  for a, b2 in zip(ws, ws[1:]))                                    # no jumps between walks
check("walks never overlap and never jump", ok)
rain = spec_for("ट्रेन के डिब्बे के अंदर", [("Chintu", "scared", "Dekho, kitni tez baarish ho rahi hai!")])
check("rain named inside a train is not falling inside the coach", not any(f["name"] == "rain" for f in rain["story"]["fx"]))
check("'बस के अंदर' is inside a bus", director.pick_world({"setting": "स्कूल बस के अंदर"}, fmt, {}, 1)["preset"] == "bus_interior")
check("stage directions are read from brackets only", blocking.directions("(पास आकर) Hello [waves] *smiles*") == "पास आकर waves smiles")


# ---------------------------------------------------------------- a real render
def fake_lines(lines, out_audio, gap=0.35, on_line=None):
    t, words, spans = 0.0, [], []
    for ln in lines:
        d = max(0.8, min(2.5, len(ln["text"]) * 0.05))
        ws = ln["text"].split()
        for i, w in enumerate(ws):
            words.append({"w": w, "s": round(t + d * i / len(ws), 3), "e": round(t + d * (i + 1) / len(ws), 3)})
        spans.append((t, t + d))
        t += d + gap
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=300:duration={t:.2f}",
                    "-c:a", "libmp3lame", str(out_audio)], check=True, creationflags=concat.NO_WINDOW)
    return words, spans


if not anim3d.available():
    print("SKIP the render: no Chrome or Edge on this machine")
else:
    for fid in ("kids_3d", "horror"):
        s2 = dict(series, format=fid, id=f"t-{fid}")
        script = {"title": "Test", "scenes": [
            {"setting": "village market" if fid == "kids_3d" else "old house at night", "lines": [
                {"speaker": "Chintu", "text": "Hello Bhalu!", "emotion": "happy"},
                {"speaker": "Bhalu", "text": "What is that sound?", "emotion": "scared"}]}]}
        ep_dir = data / fid
        with patch.object(tts, "synthesize_lines", side_effect=fake_lines):
            res = production.build_episode(s2, 1, script, ep_dir)
        m = json.loads((ep_dir / "scene_01.json").read_text())
        check(f"{fid}: the scene was rendered in 3D", m["providers"] == ["anim3d"])
        check(f"{fid}: the master video is made", res["ok"] and res["master"].is_file())
        spec = json.loads((ep_dir / "scene_01.scene.json").read_text())
        check(f"{fid}: the 3D scene spec is saved next to it", spec["cast"] and spec["shots"])
        probe = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(res["master"])],
                                          capture_output=True, text=True, creationflags=concat.NO_WINDOW).stdout)
        v = next(x for x in probe["streams"] if x["codec_type"] == "video")
        check(f"{fid}: the small test render is scaled to 1920x1080", (v["width"], v["height"]) == (1920, 1080))
    pj = data / "portrait.jpg"
    check("a character portrait renders for the vault", anim3d.portrait(series["characters"][0], fmt, pj) and pj.stat().st_size > 5000)
    with patch.dict(os.environ, {"PEAKCUT_3D": "0"}):
        check("PEAKCUT_3D=0 turns 3D off", not anim3d.enabled_for(fmt))

if anim3d.available():   # mouths from the voice's own shapes (studio/lipsync.py): closed, wide open, rounded
    import asyncio as _aio
    from studio.anim3d import director as _dir, worker as _wk
    _sc = production.normalize_scene({"setting": "village", "characters": ["Chintu"], "lines": [
        {"speaker": "Chintu", "text": "Hello Bhalu"}]}, series, fmt, "en")
    _sc["_mouth"] = [[0.0, 0.5, "A"], [0.5, 1.0, "D"], [1.0, 1.6, "E"]]
    _sp = _dir.build_spec(_sc, series, fmt, "en", [(0.0, 1.6)], [{"w": "Hello", "s": 0.0, "e": 0.8}, {"w": "Bhalu", "s": 0.8, "e": 1.6}],
                          3.0, 1, "16:9", "m", size=(320, 180), fps=12)

    async def _mouths(b):
        ws_, ev = await b._session()
        await ev("window.setup(" + json.dumps(_sp, ensure_ascii=False) + ")", timeout=180)
        out = []
        for t in (0.3, 0.8, 1.3):
            await ev(f"window.renderAt({t})", timeout=90)
            out.append(json.loads(await ev("JSON.stringify(Object.values(window.peakcutScene().cast)[0].mouth.scale.toArray())", timeout=30)))
        await ws_.close()
        return out
    with _wk.Browser() as _b:
        _m = _aio.run(_mouths(_b))
    check("the mouth follows the voice's shapes: closed, then wide open, then rounded (narrower)",
          _sp["mouth"] and _m[1][1] > _m[0][1] + 0.3 and _m[2][0] < _m[1][0])

print("ALL PASS")

