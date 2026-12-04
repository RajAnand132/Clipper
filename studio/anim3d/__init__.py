"""Real 3D animation for generated videos (planning/09_REAL_3D_ANIMATION_ENGINE.md).

    characters.py   Character Vault entry -> toon 3D design (bear, cat, boy, grandma, robot, spirit...)
    director.py     script scene + voice timings -> 3D scene spec (cast, blocking, actions, faces, shots, world)
    worker.py       headless Chrome/Edge plays web/studio3d/runtime.js and records the frames with ffmpeg

production.render_scene uses render_scene_clip() for every format whose `render` is "anim3d" (the default) and
falls back to the picture + camera-motion pipeline when no browser is available or a render fails.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from studio.anim3d import characters, director, worker

log = logging.getLogger("peakcut.anim3d")


class Stopped(Exception):
    """The person pressed Stop: the scene being drawn ends at once (its finished 150-frame pieces are kept)."""


def available() -> bool:
    return worker.available()


def enabled_for(fmt: dict) -> bool:
    """3D animation is the default for every format; PEAKCUT_3D=0 or a format's render='stills' turns it off."""
    if os.environ.get("PEAKCUT_3D", "1").strip() == "0":
        return False
    return fmt.get("render", "anim3d") == "anim3d" and available()


def render_size(aspect: str) -> tuple[int, int]:
    """PEAKCUT_3D_HEIGHT renders smaller (e.g. 720) for speed on slow machines; the video is scaled up after."""
    full = (1920, 1080) if aspect == "16:9" else (1080, 1920)
    try:
        hgt = int(os.environ.get("PEAKCUT_3D_HEIGHT", "0") or 0)
    except ValueError:
        hgt = 0
    if not hgt:
        return full
    short = min(hgt, min(full))
    k = short / min(full)
    return int(full[0] * k) // 2 * 2, int(full[1] * k) // 2 * 2


def render_scene_clip(sc: dict, series: dict, fmt: dict, lang: str, spans: list, words: list, total: float,
                      idx: int, aspect: str, out_mp4: Path, seed_key: str = "", progress=None,
                      on_frame=None) -> dict | None:
    """Render one scene as 3D animation (silent). Returns the spec used, or None when it could not be made."""
    fps = int(os.environ.get("PEAKCUT_3D_FPS", "24") or 24)
    spec = director.build_spec(sc, series, fmt, lang, spans, words, total, idx, aspect, seed_key,
                               size=render_size(aspect), fps=fps)

    def tick(i, n, left):
        if on_frame:
            on_frame(i, n)
        if progress:
            progress(f"Scene {idx}: animating frame {i}/{n} (about {int(left // 60)}m {int(left % 60)}s left)")
    try:
        with worker.Browser() as b:
            ok = b.render(spec, out_mp4, progress=tick)
        if ok and spec.get("motions"):   # how often each learned or recorded movement is used (Movements page)
            try:
                from studio.anim3d import motions
                motions.used([a["name"] for a in spec.get("actions") or [] if a.get("type") == "motion"])
            except Exception as e:  # noqa: BLE001
                log.warning("counting the movements used failed: %s", e)
        return spec if ok else None
    except Stopped:
        raise
    except Exception as e:  # noqa: BLE001
        log.warning("3D render of scene %s failed: %s", idx, e)
        return None


def motion_preview(name: str, fmt: dict, out_gif: Path, browser=None) -> bool:
    """A small looping picture (GIF) of a plain character doing a learned or recorded movement, for the Movements
    page. Made only when someone presses Preview, then kept. `browser`: an open worker.Browser to use."""
    from PIL import Image
    import io
    from studio.anim3d import motions
    n = motions.canon(name)
    rec = motions.all_motions().get(n) or motions.library().get(n)
    if not rec:
        return False
    secs = float(rec.get("seconds") or 2.0)
    d = characters.design_for({"name": "Meera", "species": "Kid", "visual_anchor": "a cheerful girl"}, fmt)
    spec = {"w": 240, "h": 240, "fps": 12, "duration": secs + 0.8, "seed": 5, "fov": 40, "finish": False,
            "render_style": fmt.get("render_style", "cinematic"), "world": {"preset": "studio_plain", "mood": "day"},
            "cast": [{"id": "c", "name": "Meera", "design": d, "x": 0, "z": 0, "yaw": 0}],
            "lines": [], "words": [], "emotions": [], "motions": {n: rec},
            "actions": [{"who": "c", "type": "motion", "name": n, "t0": 0.2, "t1": round(0.2 + secs, 2)}],
            "shots": [{"kind": "medium", "target": "c", "t0": 0, "t1": secs + 1}]}
    frames = max(8, min(14, int(secs * 4)))
    times = [round(0.2 + secs * k / frames, 3) for k in range(frames)]
    try:
        if browser is None:
            with worker.Browser() as b:
                pics = b.snapshots(spec, times)
        else:
            pics = browser.snapshots(spec, times)
        imgs = [Image.open(io.BytesIO(p)).convert("RGB").quantize(colors=96, dither=Image.Dither.NONE) for p in pics]
        if not imgs:
            return False
        out_gif.parent.mkdir(parents=True, exist_ok=True)
        part = out_gif.with_name(out_gif.name + ".part.gif")
        imgs[0].save(part, save_all=True, append_images=imgs[1:], duration=int(secs * 1000 / frames), loop=0)
        part.replace(out_gif)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("preview of the movement %s failed: %s", n, e)
        return False


# how a hand-made action is shown in its preview: what the script would say (the acting lines, in order), and the place.
# A partner (Raju) where it is done with someone; the thing where it is done with a thing; a step before where needed.
_HAND_DO = {
    "hug": [("hug", "Raju")], "touch": [("touch", "Raju")], "high_five": [("high_five", "Raju")],
    "shake_hands": [("shake_hands", "Raju")], "come_closer": [("come_closer", "Raju")], "walk_to": [("walk_to", "Raju")],
    "point": [("point", "Raju")], "look_at": [("look_at", "Raju")], "run": [("run", "Raju")],
    "give": [("hold", "apple"), ("give", "Raju")], "throw": [("hold", "ball"), ("throw", "Raju")],
    "put": [("hold", "apple"), ("put", "ground")], "hold": [("hold", "apple")], "pick": [("pick", "apple")],
    "eat": [("eat", "banana")], "peel": [("peel", "banana")], "push": [("push", "box")], "kick": [("kick", "ball")],
    "read": [("read", "book")], "cook": [("cook", "pot")], "bat": [("bat", "bat")], "climb": [("climb", "tree")],
    "open": [("open", "door")], "close": [("open", "door"), ("close", "door")],
    "enter_through": [("enter_through", "door")], "exit_through": [("exit_through", "door")],
    "board": [("board", "car")], "drive": [("board", "car"), ("drive", "car")], "row": [("board", "boat"), ("row", "boat")],
    "travel": [("travel", "mountain")],
}
_HAND_PLACE = {"row": "river", "travel": "village", "climb": "garden", "board": "city_street", "drive": "city_street"}


def handmade_preview(act: str, fmt: dict, out_gif: Path, browser=None) -> bool:
    """A small looping picture (GIF) of a hand-made action, for the Movements page: a one-line scene played through the
    Director, exactly as an episode would show it (with a partner or the thing when it needs one). Made only when
    someone presses Preview, then kept."""
    from PIL import Image
    import io
    from studio.anim3d import acting
    if act not in acting.ACTS:
        return False
    steps = _HAND_DO.get(act, [(act, None)])
    text = "मीरा यह करती है और फिर देखती है"
    words_ = text.split()
    total, n = 3.6 * len(steps), len(steps)
    dos, spans, words = [], [], []
    for k, (a, tgt) in enumerate(steps):
        d = {"who": "Meera", "act": a, "at": words_[2] if k == 0 else words_[min(len(words_) - 1, 5)]}
        if tgt:
            d["target"] = tgt
        dos.append(d)
    line_t = (0.4, total - 0.4)
    spans.append(line_t)
    words = [{"w": w, "s": round(line_t[0] + i * (line_t[1] - line_t[0]) / len(words_), 2),
              "e": round(line_t[0] + (i + 1) * (line_t[1] - line_t[0]) / len(words_), 2)} for i, w in enumerate(words_)]
    if n > 1:   # two steps: the first early, the second later in the line
        dos[0]["at"], dos[1]["at"] = words_[1], words_[5]
    who = [{"name": "Meera", "species": "Kid", "visual_anchor": "a cheerful girl"}]
    if any(t == "Raju" for _a, t in steps):
        who.append({"name": "Raju", "species": "Kid", "visual_anchor": "a boy in a green shirt"})
    place = _HAND_PLACE.get(act, "studio_plain")
    sc = {"setting": place, "set": {"kit": place}, "characters": [w["name"] for w in who],
          "lines": [{"speaker": "Narrator", "text": text, "do": dos}]}
    try:
        spec = director.build_spec(sc, {"default_language": "hi", "characters": who}, fmt, "hi", spans, words,
                                   total + 1.6, 1, "16:9", f"hand-{act}", size=(320, 240), fps=12)
        spec["finish"] = False
        for c in spec["cast"]:   # a preview starts with everyone already there (no walking in from the side)
            first = next((w for w in c.get("walk") or [] if w["kind"] == "in"), None)
            if first:
                c["x"], c["z"] = first["pts"][-1][0], first["pts"][-1][1]
                c["walk"] = [w for w in c["walk"] if w is not first]
            c["show"] = None
            c.pop("enter", None)
        if act not in ("board", "drive", "row", "travel", "enter_through", "exit_through"):   # (those keep their own camera)
            two = len(spec["cast"]) > 1
            ground = act in ("kick", "push", "climb", "pick", "put", "cook", "sit", "sleep", "fall", "hide")
            spec["shots"] = [{"kind": "two" if two else "wide" if ground else "medium", "target": spec["cast"][0]["id"],
                              "t0": 0, "t1": spec["duration"]}]
        frames = 16
        times = [round(0.3 + (total + 1.2) * k / frames, 3) for k in range(frames)]
        if browser is None:
            with worker.Browser() as b:
                pics = b.snapshots(spec, times)
        else:
            pics = browser.snapshots(spec, times)
        imgs = [Image.open(io.BytesIO(p)).convert("RGB").quantize(colors=96, dither=Image.Dither.NONE) for p in pics]
        if not imgs:
            return False
        out_gif.parent.mkdir(parents=True, exist_ok=True)
        part = out_gif.with_name(out_gif.name + ".part.gif")
        imgs[0].save(part, save_all=True, append_images=imgs[1:], duration=int((total + 1.2) * 1000 / frames), loop=0)
        part.replace(out_gif)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("preview of the hand-made action %s failed: %s", act, e)
        return False


def thing_preview(series: dict, prop: dict, fmt: dict, out_jpg: Path, browser=None) -> bool:
    """A still of one of the series' own things (the Things page): the thing alone, on a plain studio floor in
    front of a plain backdrop (no character, no garden), the camera close on it. (The scene is still built the
    way a story shows a thing, a line naming it, so the thing is made exactly as in an episode.)"""
    name = prop.get("name") or ""
    who = {"name": "Meera", "species": "Kid", "visual_anchor": "a cheerful girl"}
    text = f"Look {name} here"
    ws = text.split()
    words = [{"w": w, "s": round(0.4 + k * 0.35, 2), "e": round(0.7 + k * 0.35, 2)} for k, w in enumerate(ws)]
    sc = {"setting": "garden", "set": {"kit": "garden"}, "characters": ["Meera"],
          "lines": [{"speaker": "Meera", "text": text, "show": [{"thing": name}]}]}
    try:
        spec = director.build_spec(sc, {"default_language": "en", "characters": [who], "props": [prop]}, fmt, "en",
                                   [(0.4, 0.4 + len(ws) * 0.35)], words, 4.0, 1, "16:9", f"thing-{prop.get('id')}",
                                   size=(480, 360), fps=12)
        spec["finish"] = False
        for c in spec["cast"]:   # the character who named it is never seen: the picture is the thing alone
            c["walk"] = []; c["show"] = None; c["hide"] = 0.0; c["x"] = -30.0
        made = [p for p in spec["story"]["props"] if str(p.get("name", "")).startswith("vault:")]
        if not made:
            return False
        spec["story"]["props"] = made[:1]   # only the thing (no other things of the place)
        size = float(prop.get("size") or made[0].get("size") or 0.6)
        made[0]["scale"] = round(max(1.0, min(6.0, 1.6 / max(0.1, size))) * float(made[0].get("scale") or 1.0), 2)   # (fills the picture)
        for k in ("fx", "bubbles", "places"):
            if isinstance(spec["story"].get(k), list):
                spec["story"][k] = []
        world = spec.setdefault("world", {})
        world["preset"] = "studio_plain"   # a plain studio (web/studio3d/sets.js): no garden, no grass, no sky
        world["time"], world["weather"] = "noon", "clear"
        for k in ("lib", "landmarks", "paths", "road", "set_things"):
            world.pop(k, None)
        made[0]["how"] = "set"
        made[0]["t0"] = 0.0
        made[0]["x"] = 0.0
        made[0]["z"] = 1.2
        spec["shots"] = [{"kind": "insert", "t0": 0, "t1": spec["duration"], "target": made[0]["id"]}]
        out_jpg.parent.mkdir(parents=True, exist_ok=True)
        if browser is None:
            with worker.Browser() as b:
                return b.snapshot(spec, 2.0, out_jpg)
        return browser.snapshot(spec, 2.0, out_jpg)
    except Exception as e:  # noqa: BLE001
        log.warning("preview of the thing %s failed: %s", name, e)
        return False


def portrait_place(series: dict | None) -> str:
    """The place a character's portrait is taken in: the show's own world, not always a forest. The first place in
    its Location Vault, else the first place of its recipe's world, else a forest."""
    from studio import recipes
    from studio.anim3d import sets as _sets
    for loc in (series or {}).get("locations") or []:
        if loc.get("kit") in _sets.KITS:
            return loc["kit"]
    if series:
        r = recipes.of_series(series)
        if "mixed" not in r["worlds"]:
            pool = [k for k in recipes.place_pool(r) if k in _sets.KITS]
            if pool:
                return pool[0]
    return "forest_green"


def portrait(character: dict, fmt: dict, out_jpg: Path, series: dict | None = None) -> bool:
    """A close-up picture of a character's 3D design, for the Character Vault card, in the show's own world."""
    from studio.anim3d import models as _models, sets as _sets
    d = characters.design_in_show(character, fmt, (series or {}).get("characters"))   # (as in the scenes: no two alike)
    kit = portrait_place(series)
    world = {"preset": kit, "mood": "day"}
    lib = _models.world_set(kit, kit in _sets.INDOOR)   # a place built from library models needs them loaded
    if lib:
        world["lib"] = lib
    spec = {"w": 1024, "h": 1024, "fps": 30, "duration": 1, "seed": 5, "fov": 30,
            "render_style": fmt.get("render_style", "cinematic"),
            "world": world, "models": _models.spec_models([i for ids in lib.values() for i in ids]) if lib else [],
            "cast": [{"id": "c", "name": character.get("name", ""), "design": d, "x": 0, "z": 0, "yaw": 0}],
            "lines": [], "words": [], "actions": [], "emotions": [{"who": "c", "t0": 0, "t1": 5, "emo": "happy"}],
            "shots": [{"kind": "close", "t0": 0, "t1": 5, "target": "c"}]}
    try:
        with worker.Browser() as b:
            return b.snapshot(spec, 0.5, out_jpg)
    except Exception as e:  # noqa: BLE001
        log.warning("3D portrait failed: %s", e)
        return False
