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
            "render_style": fmt.get("render_style", "cinematic"), "world": {"preset": "forest_green", "mood": "day"},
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


def portrait(character: dict, fmt: dict, out_jpg: Path) -> bool:
    """A close-up picture of a character's 3D design, for the Character Vault card."""
    d = characters.design_for(character, fmt)
    spec = {"w": 1024, "h": 1024, "fps": 30, "duration": 1, "seed": 5, "fov": 30,
            "render_style": fmt.get("render_style", "cinematic"),
            "world": {"preset": "forest_green", "mood": "day"},
            "cast": [{"id": "c", "name": character.get("name", ""), "design": d, "x": 0, "z": 0, "yaw": 0}],
            "lines": [], "words": [], "actions": [], "emotions": [{"who": "c", "t0": 0, "t1": 5, "emo": "happy"}],
            "shots": [{"kind": "close", "t0": 0, "t1": 5, "target": "c"}]}
    try:
        with worker.Browser() as b:
            return b.snapshot(spec, 0.5, out_jpg)
    except Exception as e:  # noqa: BLE001
        log.warning("3D portrait failed: %s", e)
        return False
