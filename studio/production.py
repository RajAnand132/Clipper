"""Production engine: turns an approved script into finished video, for any format.

    script scene ──normalize_scene──> {lines: [who says what, in which voice], shots: [what the camera sees]}
                                   │
        lines ──tts.synthesize_lines──> scene voice track + word times + where each line starts/ends
        shots ──providers.generate_image──> still  ──providers.animate_image | ken_burns──> moving shot
                                   │
        render_scene: shots joined + format colour grade + captions + voice  ->  scene_XX_final.mp4
        (cached by content hash: re-rolling one scene re-renders only that scene)
                                   │
        build_episode: scenes stitched (format transition) -> soundtrack.mix_video (music, ambience, ducking,
        -14 LUFS) -> master.mp4  -> make_short (9:16 teaser)

Old scripts (one `speaker` + `dialogue` + `visual_prompt` per scene) are converted on the fly, and an edit of
those old fields in the script editor wins over the AI's `lines` / `shots`.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import shutil
import subprocess
import threading
from pathlib import Path

from studio import anim3d, concat, formats, media, providers, render, sfx, soundtrack, templates, tts
from studio import progress as prog

log = logging.getLogger("peakcut.production")
NO_WINDOW = concat.NO_WINDOW
FPS = 30
FONTS_DIR = Path(__file__).resolve().parent / "fonts"
ENGINE_VERSION = 4  # bump to invalidate every cached scene
# the most a finished 1080p video may use: keeps file sizes normal even with film grain in the grade
MAX_RATE = ["-maxrate", "8M", "-bufsize", "16M"]

MOVE_ALIASES = {"zoom_in": "dolly_in", "zoom_out": "dolly_out", "depth_zoom": "dolly_in", "orbit": "pan_right",
                "pan": "pan_right", "tilt": "tilt_up", "push_in": "dolly_in", "pull_out": "dolly_out",
                "zoom": "dolly_in", "none": "static", "hold": "static"}
MOVES = ["dolly_in", "dolly_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "zoom_punch", "creep_in",
         "creep_out", "drift_left", "drift_right", "shake", "static"]
FRAMINGS = ["wide establishing shot", "medium shot", "close-up shot", "over-the-shoulder shot",
            "low angle dramatic shot", "detail insert shot"]


# ====================================================================== script -> lines + shots

def _char_index(series: dict) -> dict:
    return {c.get("name", "").strip().lower(): c for c in series.get("characters", []) if c.get("name")}


def _voice_for(speaker: str, chars: dict, fmt: dict, lang: str, fallback: str = "") -> dict:
    c = chars.get((speaker or "").strip().lower())
    if not c and (speaker or "").strip():   # "कबीर" for Kabeer: his saved Hindi spelling, or the same name in Hindi
        from studio.anim3d.director import _same_name   # letters (it fell to the narrator's voice; 2 December)
        sp = speaker.strip()
        c = next((x for x in chars.values() if str(x.get("name_hi") or "").strip() == sp), None) or \
            next((x for x in chars.values() if sp.lower() in {str(a).strip().lower() for a in x.get("aka") or []}), None) or \
            next((x for x in chars.values() if _same_name(sp, str(x.get("name") or ""))), None)
    if not c and (speaker or "").strip():   # "गुल्लू और चिंकी" said together: the first one's voice, not the narrator's
        from studio.anim3d.director import _joint
        both = _joint(speaker, {"characters": list(chars.values())})
        c = chars.get(both[0].strip().lower()) if both else None
    if c and c.get("voice_id"):
        return {"voice_id": c["voice_id"], "rate": c.get("voice_rate", "+0%"), "pitch": c.get("voice_pitch", "+0Hz")}
    v = fmt["voice"]
    return {"voice_id": fallback or formats.narrator_voice(fmt, lang), "rate": v.get("rate", "+0%"),
            "pitch": v.get("pitch", "+0Hz")}


_LINE_RE = re.compile(r"^\s*([^\s:][^:\n]{0,40}?)\s*:\s*(.+)$")

# the narrator, however a script writes it (4 December: "नाररेटर" was taken for a new character, got a body and a voice)
NARRATOR_NAMES = {"", "narrator", "the narrator", "कथावाचक", "sutradhar", "सूत्रधार", "नैरेटर", "नाररेटर", "नरेटर",
                  "नेरेटर", "नारेटर", "नैरेटर", "कथाकार", "वाचक"}


def is_narrator(name) -> bool:
    return str(name or "").strip().lower() in NARRATOR_NAMES


def _split_dialogue(dialogue: str, speaker: str, chars: dict) -> list[tuple[str, str]]:
    """'Roo: Look!\\nBarnaby: Where?' -> [('Roo','Look!'), ('Barnaby','Where?')]. Plain text -> one line."""
    out = []
    for raw in (dialogue or "").splitlines():
        m = _LINE_RE.match(raw)
        if m and (m.group(1).strip().lower() in chars or is_narrator(m.group(1))):
            out.append(("Narrator" if is_narrator(m.group(1)) else m.group(1).strip(), m.group(2).strip()))
        elif raw.strip():
            if out and not m:
                out[-1] = (out[-1][0], f"{out[-1][1]} {raw.strip()}")
            else:
                out.append((speaker or "Narrator", raw.strip()))
    return out or ([(speaker or "Narrator", dialogue.strip())] if (dialogue or "").strip() else [])


def normalize_scene(sc: dict, series: dict, fmt: dict, lang: str = "en") -> dict:
    chars = _char_index(series)
    sc = dict(sc)
    dialogue = (sc.get("dialogue") or "").strip()
    lines = [dict(x) for x in (sc.get("lines") or []) if (x.get("text") or "").strip()]
    joined = " ".join(x["text"].strip() for x in lines)
    # the old editor edits `dialogue`; when it no longer matches the AI's lines, the editor's text wins
    if not lines or (dialogue and re.sub(r"\W+", "", dialogue) != re.sub(r"\W+", "", joined)
                     and re.sub(r"\W+", "", dialogue) != re.sub(r"\W+", "", " ".join(f"{x.get('speaker','')}: {x['text']}" for x in lines))):
        lines = [{"speaker": spk, "text": txt} for spk, txt in _split_dialogue(dialogue, sc.get("speaker", ""), chars)]
        if lines and sc.get("voice_id") and len(lines) == 1:
            lines[0]["voice_id"] = sc["voice_id"]
    # the same line written twice in a row is said once (3 December: Meera's and Pappu's lines were each said twice)
    lines = [x for i, x in enumerate(lines) if i == 0 or not (
        re.sub(r"\W+", "", x["text"]) == re.sub(r"\W+", "", lines[i - 1]["text"])
        and (x.get("speaker") or "").strip().lower() == (lines[i - 1].get("speaker") or "").strip().lower())]
    from studio import animals
    for ln in lines:
        ln["speaker"] = (ln.get("speaker") or "Narrator").strip()
        kind = animals.animal_kind(chars.get(ln["speaker"].lower()))
        if kind:
            ln["animal"] = kind          # its "भौं-भौं!" becomes a real bark (tts.synthesize_lines)
        who = chars.get(ln["speaker"].lower()) or {}
        what = " ".join(str(who.get(f) or "") for f in ("species", "visual_anchor", "role"))
        how = " ".join(a or b for a, b in re.findall(r"\(([^)]*)\)|\[([^\]]*)\]", ln.get("text") or ""))   # its directions
        if not kind and re.search(r"robot|android|cyborg|रोबोट|बॉट", what, re.I):   # a robot sounds like one (plan 20 part I)
            ln["voice_fx"] = "robot"
        elif not kind and re.search(r"monster|demon|ogre|troll|राक्षस|दैत्य|दानव", what, re.I):   # a monster: deep
            ln["voice_fx"] = "monster"
        if re.search(r"phone|\bcall|फ़ोन|फोन|कॉल|मोबाइल", how, re.I):   # said on the phone (the line's direction says so)
            ln["voice_fx"] = "phone"
        elif re.search(r"megaphone|loudspeaker|loud ?hailer|\bmic\b|microphone|announc|लाउडस्पीकर|माइक|भोंपू|घोषणा", how, re.I):
            ln["voice_fx"] = "megaphone"
        v = _voice_for(ln["speaker"], chars, fmt, lang)
        if not ln.get("voice_id"):
            ln["voice_id"] = v["voice_id"]
        ln.setdefault("rate", v["rate"])
        ln.setdefault("pitch", v["pitch"])

    vp = (sc.get("visual_prompt") or "").strip()
    shots = [dict(x) for x in (sc.get("shots") or []) if (x.get("visual_prompt") or "").strip()]
    if not shots or (vp and vp != shots[0]["visual_prompt"].strip()):
        shots = [{"visual_prompt": vp or f"{sc.get('setting', '')}", "camera_motion": sc.get("camera_motion", "")}]
    for i, sh in enumerate(shots):
        mv = MOVE_ALIASES.get(str(sh.get("camera_motion", "")).lower(), str(sh.get("camera_motion", "")).lower())
        sh["camera_motion"] = mv if mv in MOVES else fmt["motion"]["moves"][i % len(fmt["motion"]["moves"])]
    sc["lines"], sc["shots"] = lines, shots
    # in a fixed order: as the scene lists them, then as they first speak. (It was a set: its order changed with every
    # start of PeakCut, so a finished scene looked "changed" after a restart and was drawn again; 1 December.)
    in_scene = list(dict.fromkeys([x.lower() for x in (sc.get("characters") or [])] + [ln["speaker"].lower() for ln in lines]))
    sc["cast"] = [chars[n] for n in in_scene if n in chars]
    return sc


def build_prompt(shot_prompt: str, fmt: dict, cast: list[dict], framing: str = "") -> str:
    """Shot description + who is in it (their fixed look) + the format's style DNA."""
    parts = [f"{framing}, {shot_prompt}" if framing else shot_prompt]
    low = shot_prompt.lower()
    looks = [f"{c['name']}: {c.get('visual_anchor', '')}" for c in cast
             if c.get("visual_anchor") and c["name"].lower() in low and c.get("visual_anchor", "")[:30].lower() not in low]
    if looks:
        parts.append("Characters (keep exactly this look): " + "; ".join(looks))
    style = fmt["visual"]["style"]
    if style[:40].lower() not in low:
        parts.append(style)
    return ". ".join(p.strip(" .") for p in parts if p)[:1400]


def plan_shots(sc: dict, fmt: dict, total: float, spans: list[tuple[float, float]]) -> list[dict]:
    """Decide how long each shot lasts. More shots are added (new framings of the same moment) when a long
    scene would otherwise sit on one picture; shot cuts follow line changes when there is one shot per line."""
    shots = [dict(s) for s in sc["shots"]]
    target = float(fmt["motion"].get("shot_sec", 5.0))
    want = max(len(shots), min(10, math.ceil(total / (target * 1.6))))
    base = list(shots)
    k = 0
    while len(shots) < want:
        src = base[k % len(base)]
        framing = FRAMINGS[(len(shots)) % len(FRAMINGS)]
        moves = fmt["motion"]["moves"]
        shots.append({"visual_prompt": src["visual_prompt"], "framing": framing,
                      "camera_motion": moves[len(shots) % len(moves)], "variant": len(shots),
                      "source": k % len(base)})
        k += 1
    n = len(shots)
    if len(spans) == n and n > 1:
        cuts = [0.0] + [spans[i][0] - 0.12 for i in range(1, n)] + [total]
    else:
        cuts = [total * i / n for i in range(n + 1)]
    for i, sh in enumerate(shots):
        sh["start"], sh["dur"] = round(cuts[i], 3), round(max(0.8, cuts[i + 1] - cuts[i]), 3)
    return shots


# ====================================================================== camera motion (local "kenburns")

def _motion_exprs(move: str, n: int) -> tuple[str, str, str]:
    P = f"(on/{max(1, n - 1)})"
    E = f"({P}*{P}*(3-2*{P}))"  # smoothstep easing
    cx, cy = "(iw-iw/zoom)/2", "(ih-ih/zoom)/2"
    rx, ry = "(iw-iw/zoom)", "(ih-ih/zoom)"
    table = {
        "dolly_in": (f"1+0.15*{E}", cx, cy),
        "dolly_out": (f"1.15-0.15*{E}", cx, cy),
        "pan_right": ("1.14", f"{rx}*{E}", cy),
        "pan_left": ("1.14", f"{rx}*(1-{E})", cy),
        "tilt_up": ("1.14", cx, f"{ry}*(1-{E})"),
        "tilt_down": ("1.14", cx, f"{ry}*{E}"),
        "zoom_punch": (f"1.04+0.14*(1-exp(-9*{P}))", cx, cy),
        "creep_in": (f"1.02+0.08*{P}", f"{cx}+{rx}*0.04*sin(on/40)", cy),
        "creep_out": (f"1.10-0.08*{P}", cx, cy),
        "drift_left": ("1.09", f"{rx}*(0.75-0.5*{P})", cy),
        "drift_right": ("1.09", f"{rx}*(0.25+0.5*{P})", cy),
        "shake": ("1.10", f"{cx}+9*sin(on*0.9)+5*sin(on*2.3)", f"{cy}+7*sin(on*1.3)+4*sin(on*3.1)"),
        "static": ("1.03", cx, cy),
    }
    return table.get(move, table["dolly_in"])


# where each extra framing looks inside the original picture: (left, top, width, height) as fractions
VIRTUAL_CROPS = {
    "wide establishing shot": (0.0, 0.0, 1.0, 1.0),
    "medium shot": (0.14, 0.08, 0.72, 0.72),
    "close-up shot": (0.26, 0.12, 0.5, 0.5),
    "over-the-shoulder shot": (0.0, 0.1, 0.7, 0.7),
    "low angle dramatic shot": (0.15, 0.3, 0.7, 0.7),
    "detail insert shot": (0.38, 0.38, 0.4, 0.4),
}


FALLBACK_IMAGES = ("procedural", "none")


def _previous_real_image(ep_dir: Path, idx: int) -> Path | None:
    """The last picture a real image service made in an earlier scene of this episode."""
    for j in range(idx - 1, 0, -1):
        for prov in sorted(ep_dir.glob(f"scene_{j:02d}_shot*.provider"), reverse=True):
            if prov.read_text(encoding="utf-8") not in FALLBACK_IMAGES and prov.with_suffix(".jpg").is_file():
                return prov.with_suffix(".jpg")
    return None


def virtual_framing(src: Path, out: Path, framing: str) -> bool:
    """A new camera angle cut out of a picture we already have: costs no image generation."""
    from PIL import Image
    x, y, fw, fh = VIRTUAL_CROPS.get(framing, VIRTUAL_CROPS["medium shot"])
    with Image.open(src) as im:
        W, H = im.size
        box = (int(x * W), int(y * H), int((x + fw) * W), int((y + fh) * H))
        im.crop(box).resize((W, H), Image.Resampling.LANCZOS).convert("RGB").save(out, "JPEG", quality=92)
    return out.is_file()


def ken_burns(image: Path, out_mp4: Path, duration: float, move: str, aspect_ratio: str) -> bool:
    w, h = providers.size_for(aspect_ratio)
    ss = float(providers._env("PEAKCUT_MOTION_SUPERSAMPLE", "2") or 2)
    sw, sh = int(w * ss) // 2 * 2, int(h * ss) // 2 * 2
    n = max(2, int(round(duration * FPS)))
    z, x, y = _motion_exprs(move, n)
    vf = (f"scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},"
          f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={w}x{h}:fps={FPS},format=yuv420p")
    build = lambda v: ["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-t", f"{duration:.3f}",  # noqa: E731
                       "-i", str(image), "-vf", vf, "-frames:v", str(n), "-an", *v, str(out_mp4)]
    try:
        p = media.encode(build, lambda c: subprocess.run(c, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=600), 18)
        if p.returncode != 0:
            log.warning("ken burns failed: %s", p.stderr[-300:])
        return p.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 1000
    except Exception as e:  # noqa: BLE001
        log.warning("ken burns error: %s", e)
        return False


def _fit_clip(src: Path, out_mp4: Path, duration: float, aspect_ratio: str) -> bool:
    """An AI video clip of any length/size -> exactly `duration` seconds at the output size (last frame held)."""
    w, h = providers.size_for(aspect_ratio)
    vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},"
          f"tpad=stop_mode=clone:stop_duration={duration:.2f},format=yuv420p")
    build = lambda v: ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-vf", vf, "-t", f"{duration:.3f}", "-an", *v, str(out_mp4)]  # noqa: E731
    p = media.encode(build, lambda c: subprocess.run(c, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=300), 18)
    return p.returncode == 0 and out_mp4.is_file()


# ====================================================================== one scene

def _runtime_stamp() -> str:
    """Changes whenever the 3D runtime or the Director changes, so old 3D scenes are made again."""
    parts = [Path(anim3d.__file__).parent / "director.py", Path(anim3d.__file__).parent / "characters.py",
             Path(anim3d.__file__).parent / "story.py", anim3d.worker.RUNTIME_DIR / "runtime.js",
             anim3d.worker.RUNTIME_DIR / "story.js", anim3d.worker.RUNTIME_DIR / "parts.js",
             anim3d.worker.RUNTIME_DIR / "sets.js", Path(anim3d.__file__).parent / "sets.py",
             anim3d.worker.RUNTIME_DIR / "models.js", Path(anim3d.__file__).parent / "models.py",
             anim3d.worker.RUNTIME_DIR / "post.js", Path(anim3d.__file__).parent / "blocking.py",
             anim3d.worker.RUNTIME_DIR / "motion.js", Path(anim3d.__file__).parent / "motions.py",
             anim3d.worker.RUNTIME_DIR / "life.js",
             Path(anim3d.__file__).parent / "acting.py", Path(anim3d.__file__).parent / "places.py"]
    h = hashlib.sha1()
    for p in parts:
        try:
            h.update(p.read_bytes())
        except OSError:
            pass
    return h.hexdigest()[:12]


def _join_kind(a: dict, b: dict) -> str:
    """How scene a hands over to scene b: "same" (the same place, carrying on), "time" (the same place, later, or a
    different time of day), "place" (somewhere else)."""
    ta, tb = str((a.get("set") or {}).get("time") or ""), str((b.get("set") or {}).get("time") or "")
    if _place_key(a) != _place_key(b):
        return "place"
    return "time" if ta and tb and ta != tb else "same"


def _scene_hash(sc: dict, fmt: dict, aspect: str) -> str:
    keep = {"lines": sc["lines"], "shots": sc["shots"], "grade": fmt["grade"], "style": fmt["visual"]["style"],
            "cap": fmt["captions"], "aspect": aspect, "v": ENGINE_VERSION,
            "providers": [providers.image_chain(), providers.video_provider()]}
    if anim3d.enabled_for(fmt):   # a 3D scene changes when the cast's looks or the setting change
        keep["anim3d"] = {"setting": sc.get("setting", ""), "chars": sc.get("characters", []),
                          "cast": [anim3d.characters.design_for(c, fmt) for c in sc.get("cast", [])],
                          "runtime": _runtime_stamp()}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def _content_hash(sc: dict, fmt: dict, aspect: str, cast_order: list | None = None) -> str:
    """What a scene is: its lines with their acting, its place, setup and cast, its look and captions; but not the
    version of the 3D engine. Approving an episode's saved script again keeps every scene whose content is unchanged
    (its finished video, voices and animation), and makes again only the scenes that were edited.
    The cast counts whoever is in it, in any order (sorted by name). cast_order: the designs in a given order instead
    (only to recognise scenes finished before 1 December, whose fingerprint took the cast in a random order)."""
    lines = [{k: ln.get(k) for k in ("speaker", "text", "voice_id", "do", "camera", "react", "show", "emotion")}
             for ln in sc.get("lines") or []]
    if cast_order is not None:
        cast = cast_order
    elif anim3d.enabled_for(fmt):
        cast = [anim3d.characters.design_for(c, fmt) for c in sorted(sc.get("cast", []), key=lambda c: str(c.get("name") or ""))]
    else:
        cast = []
    keep = {"lines": lines, "setting": sc.get("setting", ""), "set": sc.get("set"), "setup": sc.get("setup"),
            "chars": sc.get("characters", []), "cast": cast, "grade": fmt["grade"], "cap": fmt["captions"], "aspect": aspect}
    return hashlib.sha1(json.dumps(keep, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def _same_content(stored: str | None, content: str, sc: dict, fmt: dict, aspect: str) -> bool:
    """A finished scene's saved fingerprint is this scene's: the same, or (made before 1 December) the same in one of
    the orders its cast could have come in then. Nothing else may differ."""
    if not stored:
        return False
    if stored == content:
        return True
    cast = sc.get("cast") or []
    if not anim3d.enabled_for(fmt) or not 2 <= len(cast) <= 6:
        return False
    import itertools
    designs = [anim3d.characters.design_for(c, fmt) for c in cast]
    return any(_content_hash(sc, fmt, aspect, list(order)) == stored for order in itertools.permutations(designs))


def _voice_hash(sc: dict) -> str:
    """What a scene's voices are: who says what, with which voice. Its voices are reused whenever this is the same,
    whatever else changed (the 3D engine, the acting, the camera)."""
    keep = [[ln.get("speaker"), ln.get("text"), ln.get("voice_id"), ln.get("rate"), ln.get("pitch"), ln.get("emotion")]
            for ln in sc.get("lines") or []]
    return hashlib.sha1(json.dumps(keep, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


_stops: set = set()   # episode folders whose making the person asked to stop (roadmap Step 4: clean cancel)


def ask_stop(ep_dir: Path) -> None:
    """Stop making this episode as soon as it can: within a few seconds while a 3D scene is drawn. Everything
    finished is kept (scenes, voices, the drawn 150-frame pieces of the scene being drawn), so Resume carries on."""
    _stops.add(str(Path(ep_dir).resolve()))


def stop_asked(ep_dir: Path) -> bool:
    return str(Path(ep_dir).resolve()) in _stops


def _halt_if_asked(ep_dir: Path) -> None:
    if stop_asked(ep_dir):
        raise anim3d.Stopped()


_voice_locks: dict = {}
_voice_locks_lock = threading.Lock()


def scene_voices(sc: dict, idx: int, ep_dir: Path, digest: str, keep_finished=False, on_line=None):
    """A scene's voices: (audio file or None, words, spans, length). Made once and kept (scene_XX.mp3 and
    scene_XX.voice.json); asked for twice at the same time (made ahead while the scene before is drawn, and by the
    scene itself), they are made once and the second asker waits for them."""
    tag = f"scene_{idx:02d}"
    with _voice_locks_lock:
        lock = _voice_locks.setdefault(str(ep_dir / tag), threading.Lock())
    with lock:
        audio = ep_dir / f"{tag}.mp3"
        voice_meta = ep_dir / f"{tag}.voice.json"
        words, spans, voice_dur = [], [], 0.0
        if sc["lines"] and audio.is_file() and voice_meta.is_file():
            try:
                vm = json.loads(voice_meta.read_text(encoding="utf-8"))
                if keep_finished is True or vm.get("hash") == digest or vm.get("voice") == _voice_hash(sc):
                    words, spans = vm.get("words", []), [tuple(x) for x in vm.get("spans", [])]
                    voice_dur = float(vm.get("voice_dur") or concat._get_duration(audio) or 0.0)
                    if voice_dur > 0:
                        return audio, words, spans, voice_dur
            except Exception:  # noqa: BLE001
                pass
        words, spans = tts.synthesize_lines(sc["lines"], audio, on_line=on_line) if sc["lines"] else ([], [])
        voice_dur = concat._get_duration(audio) if audio.is_file() and sc["lines"] else 0.0
        if voice_dur > 0:
            voice_meta.write_text(json.dumps({"hash": digest, "voice": _voice_hash(sc), "words": words, "spans": spans,
                                              "voice_dur": voice_dur}, ensure_ascii=False), encoding="utf-8")
        return audio, words, spans, voice_dur


def voices_ahead(sc: dict, idx: int, ep_dir: Path, fmt: dict, keep_finished=False) -> threading.Thread | None:
    """Start making a scene's voices in the background (roadmap Step 4): while one scene is being drawn (minutes),
    the next scene's voices (seconds to a minute, over the internet) are ready when it starts. A finished scene, or
    one whose voices are already made, is left alone; any trouble is left for the scene itself to meet."""
    tag = f"scene_{idx:02d}"
    if not sc.get("lines") or ((ep_dir / f"{tag}_final.mp4").is_file() and (ep_dir / f"{tag}.json").is_file()):
        return None
    digest = _scene_hash(sc, fmt, fmt["aspect_ratio"])

    def run():
        try:
            scene_voices(sc, idx, ep_dir, digest, keep_finished)
        except Exception as e:  # noqa: BLE001
            log.info("voices for scene %s were not made ahead (%s); the scene makes them itself", idx, e)
    t = threading.Thread(target=run, daemon=True, name=f"voices-ahead-{idx}")
    t.start()
    return t


# the voices sit in the place (plan 20 parts I and M): a little room sound indoors, a long echo in a cave, a temple
# or a hall, open air outside (nothing added)
ECHOEY = ("cave", "temple", "palace", "castle", "station", "mall", "stage")


def _room_sound(spec3d: dict) -> str:
    """The ffmpeg filter (ending in ",") that puts the scene's voices in its place, or "" outdoors."""
    from studio.anim3d.sets import INDOOR
    kit = str(((spec3d or {}).get("world") or {}).get("preset") or "")
    if kit in ECHOEY:
        return "aecho=0.85:0.75:90|170|260:0.22|0.14|0.08,"
    if kit in INDOOR:
        return "aecho=0.9:0.8:28|47:0.12|0.07,"
    return ""


def _mouth_shapes(audio, keep: Path) -> list:
    """The mouth shapes of a scene's voice track (studio/lipsync.py), read once and kept beside it (read again when
    the voices change). [] without Rhubarb or without voices: the mouths then move from the words' timings."""
    try:
        if not audio or not Path(audio).is_file():
            return []
        from studio import lipsync
        st = Path(audio).stat()
        key = f"{st.st_size}:{int(st.st_mtime)}"
        if keep.is_file():
            old = json.loads(keep.read_text(encoding="utf-8"))
            if old.get("voice") == key:
                return old.get("cues") or []
        if not lipsync.program():
            return []
        cues = lipsync.cues(Path(audio))
        if cues:
            keep.write_text(json.dumps({"voice": key, "cues": cues}), encoding="utf-8")
        return cues
    except Exception as e:  # noqa: BLE001
        log.info("no mouth shapes: %s", e)
        return []


def _carry_from(prev: dict) -> dict:
    """What the next scene needs from how this one ended (plan 20 part L): its place, time of day and weather, and
    where each character still there stood at the end (the last spot of their walks)."""
    w = prev.get("world") or {}
    spots = {}
    for c in prev.get("cast") or []:
        if c.get("hide") is not None:   # walked off: not there any more
            continue
        walk = c.get("walk") or []
        end = walk[-1]["pts"][-1] if walk and walk[-1].get("pts") else [c.get("x", 0), c.get("z", 0)]
        spots[c["id"]] = [round(float(end[0]), 2), round(float(end[1]), 2)]
    return {"place": w.get("place"), "location_id": w.get("location_id"), "kit": w.get("preset"),
            "time": w.get("time"), "weather": w.get("weather"), "spots": spots, "layout": prev.get("layout")}


def _caption_places(faces_file, cap_y: int, h: int, total: float) -> list | None:
    """Captions never over a face (plan 20 part M): where the 3D scene had a face behind the captions' place for half a
    second or more, the captions go up to the top of the picture for that while. From the faces noted while drawing
    (studio/anim3d/worker.py: [top, bottom] per frame). Returns render.build_ass places [(from, to, height)], or None
    (no faces noted: the captions stay where they always are)."""
    try:
        faces = json.loads(Path(faces_file).read_text(encoding="utf-8")) if faces_file else None
    except Exception:  # noqa: BLE001
        faces = None
    if not faces:
        return None
    band = (cap_y / h - 0.065, cap_y / h + 0.04)   # the captions' line, as parts of the height
    times = sorted((float(t), any(b > band[0] and a < band[1] for a, b in spans)) for t, spans in faces.items())
    runs: list[list] = []   # [from, to, under a face]
    for t, under in times:
        if runs and runs[-1][2] == under:
            runs[-1][1] = t
        else:
            runs.append([t, t, under])
    runs = [r for r in runs if not r[2] or r[1] - r[0] >= 0.5]   # a face passing for a moment: the captions stay
    if not any(r[2] for r in runs):
        return None
    top = int(h * 0.13)
    out: list = []
    for a, b, under in runs:
        y = top if under else cap_y
        if out and out[-1][2] == y:
            out[-1] = (out[-1][0], b, y)
        else:
            out.append((a if out else 0.0, b, y))
    for i in range(len(out) - 1):   # one after the other, no gaps
        out[i] = (out[i][0], out[i + 1][0], out[i][2])
    out[-1] = (out[-1][0], total + 1, out[-1][2])
    return out


PLACE_HI = {"market": "बाज़ार", "bazaar": "बाज़ार", "cafe": "कैफ़े", "café": "कैफ़े", "city street": "गली",
            "city_street": "गली", "street": "गली", "downtown": "शहर", "mall": "मॉल", "school": "स्कूल", "classroom": "कक्षा",
            "home": "घर", "house": "घर", "park": "पार्क", "temple": "मंदिर", "station": "स्टेशन", "village": "गाँव",
            "beach": "समुद्र तट", "forest": "जंगल", "jungle": "जंगल", "river": "नदी किनारे", "farm": "खेत", "office": "दफ़्तर",
            "hospital": "अस्पताल", "rooftop": "छत", "mela": "मेला", "airport": "हवाई अड्डा", "lab": "प्रयोगशाला"}
TIME_CARD = {"dawn": ("सुबह-सुबह", "At dawn"), "morning": ("सुबह", "Morning"), "noon": ("दोपहर", "Noon"),
             "golden": ("शाम होने को", "Late afternoon"), "dusk": ("शाम", "Evening"), "night": ("रात", "Night"),
             "midnight": ("आधी रात", "Midnight")}


def _place_card(sc: dict, lang: str, joined: str) -> str:
    """The words on a scene's place card: where it is (a new place), or when (the same place, later)."""
    st = sc.get("set") if isinstance(sc.get("set"), dict) else {}
    hi = lang == "hi"
    if joined == "time":
        tm = TIME_CARD.get(str(st.get("time") or "").lower())
        return (f"{tm[0]}, थोड़ी देर बाद" if hi else f"{tm[1]}, a little later") if tm else ("थोड़ी देर बाद" if hi else "A little later")
    name = str(st.get("location_name") or st.get("place") or sc.get("setting") or "").strip()
    if not name:
        return ""
    if hi and not any("ऀ" <= ch <= "ॿ" for ch in name):   # an English place name in a Hindi show
        low = name.lower()
        name = PLACE_HI.get(low) or next((v for k2, v in PLACE_HI.items() if k2 in low), name)
    return name


def _cards_ass(sc: dict, lang: str, w: int, h: int, total: float):
    """The title card (first scene) and the ending line (last scene) as subtitle lines: (the file's head with its
    styles, [event lines]), or None. They pop up and shrink away; never a fade (plan 20 decision 5). High in the
    picture, over the opening and closing wide shots, never over a face."""
    t, e = sc.get("_title"), sc.get("_ending")
    # a new place, or later on: a small card says where and when, so the viewer knows why the picture changed
    # (3 December: the story jumped from the street to the market to the café with nothing to say so)
    joined = (sc.get("_join") or {}).get("prev")
    where = _place_card(sc, lang, joined) if joined in ("place", "time") and not t else ""
    if not (t or e or where) or total < 3:
        return None
    hi = lang == "hi"

    def font(s):   # Hindi letters need the Devanagari font
        return "Noto Sans Devanagari" if any("\u0900" <= ch <= "\u097f" for ch in s) else "Lilita One"

    def clean(s, n=60):
        s = " ".join(str(s or "").replace("{", "(").replace("}", ")").replace("\\", " ").split())
        return s if len(s) <= n else s[: n - 1].rstrip() + "…"

    def ts(x):
        return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"

    def pop(t0, t1, text, size, y, colour="&H00FFFFFF"):
        d = int((t1 - t0) * 1000)
        anim = (f"\\an8\\pos({w // 2},{int(y)})\\fs{size}\\fn{font(text)}\\1c{colour}\\fscx60\\fscy60"
                f"\\t(0,260,\\fscx106\\fscy106)\\t(260,420,\\fscx100\\fscy100)\\t({d - 280},{d},\\fscx0\\fscy0)")
        return f"Dialogue: 5,{ts(t0)},{ts(t1)},Card,,0,0,0,,{{{anim}}}{text}"

    k = h / 1080
    lines = []
    if t:
        show, title = clean(t.get("show"), 40), clean(t.get("title"))
        ep = f"{'एपिसोड' if hi else 'Episode'} {t.get('ep')}"
        end = min(total - 0.2, 3.6)
        if show:
            lines.append(pop(0.3, end, show, int(92 * k), h * 0.08, "&H0035C8FF"))
        lines.append(pop(0.55, end, f"{ep}: {title}" if title else ep, int(58 * k), h * 0.08 + 110 * k))
        if t.get("before") and total > 6:   # the story goes on: a line on what happened last time
            lines.append(pop(end + 0.1, min(total - 0.2, end + 2.8),
                             f"{'पिछली बार' if hi else 'Last time'}: {clean(t['before'], 48)}", int(46 * k), h * 0.08))
    if where:
        lines.append(pop(0.35, min(total - 0.2, 3.2), clean(where, 40), int(54 * k), h * 0.07, "&H0035C8FF"))
    if e:
        t0 = max(0.2, total - 3.0)
        lines.append(pop(t0, total - 0.05, "फिर मिलेंगे अगले एपिसोड में!" if hi else "See you in the next episode!",
                         int(64 * k), h * 0.08, "&H0035C8FF"))
        if e.get("next"):
            lines.append(pop(t0 + 0.25, total - 0.05, f"{'अगली बार' if hi else 'Next time'}: {clean(e['next'], 48)}",
                             int(46 * k), h * 0.08 + 96 * k))
    head = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n\n[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
            "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
            "MarginR, MarginV, Encoding\n"
            f"Style: Card,Lilita One,{int(64 * k)},&H00FFFFFF,&H00FFFFFF,&H00301A0A,&H00000000,0,0,0,0,100,100,0,0,1,"
            f"{max(3, int(6 * k))},0,8,40,40,40,1\n\n[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text")
    return head, lines


def _grade_for(fmt: dict, is3d: bool) -> str:
    """The format's colour grade. On 3D animation the film grain is a third as strong: clean 3D shapes with heavy
    moving grain look dirty, and the grain made every scene take minutes to save and hundreds of MB."""
    g = fmt.get("grade", "") or ""
    if not is3d:
        return g
    g = re.sub(r"noise=alls=(\d+)", lambda m: f"noise=alls={max(2, int(m.group(1)) // 3)}", g)
    return re.sub(r"colorbalance=([^,]+)", _tint_from_colorbalance, g)


def _tint_from_colorbalance(m) -> str:
    """colorbalance turns every pixel to RGB and back, which made it most of the finishing time. The same overall
    tint as a shift of the two colour channels (lutyuv) looks nearly the same and costs almost nothing."""
    vals = dict(kv.split("=", 1) for kv in m.group(1).split(":") if "=" in kv)
    f = lambda k: float(vals.get(k, 0) or 0)  # noqa: E731
    d = {c: 0.45 * f(c + "s") + 0.45 * f(c + "m") + 0.2 * f(c + "h") for c in "rgb"}
    du = round((-0.1687 * d["r"] - 0.3313 * d["g"] + 0.5 * d["b"]) * 224)
    dv = round((0.5 * d["r"] - 0.4187 * d["g"] - 0.0813 * d["b"]) * 224)
    if not du and not dv:
        return "null"
    return f"lutyuv=u='clip(val{du:+d},16,240)':v='clip(val{dv:+d},16,240)'"


def _caption_look(fmt: dict, aspect: str) -> tuple[dict, dict | None]:
    tid = fmt["captions"].get("template", "b-hormozi")
    look = next((t["look"] for t in templates.BUILTIN if t["id"] == tid), None) or templates.legacy()
    cap = dict(look.get("cap", look))
    size = int(cap.get("size", 110))
    cap["size"] = int(size * 0.66) if aspect == "16:9" else int(size * 0.9)
    # the word being said lights up yellow in every episode (the owner's choice, 2 December; the clip styles keep
    # their own colours)
    cap["hi"] = EPISODE_WORD_COLOUR
    return cap, look.get("hook")


EPISODE_WORD_COLOUR = "FFD21F"   # warm yellow: clear on the dark caption box and on bright scenes


def render_scene(sc: dict, idx: int, ep_dir: Path, series: dict, fmt: dict, lang: str, *, seed_key: str,
                 progress=None, captions: bool = True, stage=None, keep_finished: bool = False) -> dict | None:
    """Render one normalised scene to ep_dir/scene_XX_final.mp4. Returns {"file", "duration", "words"}.
    progress(message) gets plain messages; stage(name, frac=, done=, total=, length=) gets the stage the scene is in
    (voice, animate, pictures, finish) for the progress panel (studio/progress.py)."""
    def at(name, frac=0.0, done=0, total=0, length=None):
        if stage:
            stage(name, frac=frac, done=done, total=total, length=length)

    aspect = fmt["aspect_ratio"]
    w, h = providers.size_for(aspect)
    tag = f"scene_{idx:02d}"
    final = ep_dir / f"{tag}_final.mp4"
    manifest = ep_dir / f"{tag}.json"
    digest = _scene_hash(sc, fmt, aspect)
    content = _content_hash(sc, fmt, aspect)
    unchanged = lambda m0: keep_finished == "unchanged" and _same_content(m0.get("content"), content, sc, fmt, aspect)   # noqa: E731
    if final.is_file() and manifest.is_file():
        try:
            m = json.loads(manifest.read_text(encoding="utf-8"))
            stand_ins = any(p in FALLBACK_IMAGES or p == "borrowed" for p in m.get("providers", []))
            can_do_better = any(n != "procedural" for n in providers.image_chain())
            # Resume carries on with the same saved script: a scene that was finished is kept as it is, even when
            # PeakCut was updated in between (that alone would otherwise make every scene again)
            if ((keep_finished is True or unchanged(m)) and m.get("duration")) or (m.get("hash") == digest and not (stand_ins and can_do_better)):
                return {"file": final, "duration": m["duration"], "words": m.get("words", []),
                        "spans": m.get("spans", []), "cached": True}
        except Exception:  # noqa: BLE001
            pass

    # 1. voices (cached per scene so Resume never re-synthesizes finished audio; usually made already, while the
    #    scene before was being drawn: voices_ahead)
    at("voice")
    audio, words, spans, voice_dur = scene_voices(sc, idx, ep_dir, digest, keep_finished,   # line by line on the panel
                                                  on_line=lambda k, n: at("voice", frac=k / max(1, n), done=k, total=n))
    if voice_dur <= 0:
        audio = None
        voice_dur = float(sc.get("duration_sec") or fmt["motion"]["shot_sec"])
    total = round(max(2.5, voice_dur + (1.4 if anim3d.enabled_for(fmt) else 0.7)), 3)

    # 2. real 3D animation (studio/anim3d): characters act the scene, the camera cuts between them
    clips, used, spec3d = [], [], {}
    if anim3d.enabled_for(fmt):
        clip3d = ep_dir / f"{tag}_3d.mp4"
        scene_meta = ep_dir / f"{tag}.scene.json"
        prev_meta = ep_dir / f"scene_{idx - 1:02d}.scene.json"
        if idx > 1 and prev_meta.is_file():   # how the scene before ended: the same place goes on from there (part L)
            try:
                sc["_after"] = _carry_from(json.loads(prev_meta.read_text(encoding="utf-8")))
            except Exception:  # noqa: BLE001
                pass
        if clip3d.is_file() and clip3d.stat().st_size > 1000 and scene_meta.is_file():
            try:
                cached_spec = json.loads(scene_meta.read_text(encoding="utf-8"))
                if keep_finished is True or cached_spec.get("_hash") == digest or (keep_finished == "unchanged" and _same_content(cached_spec.get("_content"), content, sc, fmt, aspect)):
                    spec3d, clips, used = cached_spec, [clip3d], ["anim3d"]
            except Exception:  # noqa: BLE001
                pass
        if not clips:
            if progress:
                progress(f"Scene {idx}: setting up the 3D scene")
            sc["_mouth"] = _mouth_shapes(audio, ep_dir / f"{tag}.mouth.json")   # mouths from the voice (Rhubarb)
            at("animate", length=total)
            def drawn(i, n):
                _halt_if_asked(ep_dir)   # Stop pressed: the scene ends here (the finished pieces stay)
                at("animate", i / max(1, n), i, n, total)
            spec3d = anim3d.render_scene_clip(sc, series, fmt, lang, spans, words, total, idx, aspect, clip3d,
                                              seed_key=seed_key, progress=progress, on_frame=drawn) or {}
            if not spec3d and not stop_asked(ep_dir):   # transient Chrome/WebGL hiccup: retry once (150-frame chunks are preserved)
                log.warning("Scene %s: 3D render failed once, retrying from saved chunks", idx)
                spec3d = anim3d.render_scene_clip(sc, series, fmt, lang, spans, words, total, idx, aspect, clip3d,
                                                  seed_key=seed_key, progress=progress, on_frame=drawn) or {}
            if spec3d:
                spec3d["_hash"] = digest
                spec3d["_content"] = content
                clips, used = [clip3d], ["anim3d"]
                scene_meta.write_text(json.dumps(spec3d, ensure_ascii=False), encoding="utf-8")

    if not clips:   # no browser, or the 3D render failed: pictures + camera motion
        # 2. shots: picture -> movement
        shots = plan_shots(sc, fmt, total, spans)
        neg = fmt["visual"].get("negative", "")
        clips, used, prompts, seeds = [], [], [], []
        per_framing = providers._env("PEAKCUT_NEW_IMAGE_PER_FRAMING", "0") == "1"
        # 2a. pictures for the shots the script wrote (extra framings come from these)
        for si, sh in enumerate(shots):
            at("pictures", si / max(1, 2 * len(shots)), si + 1, len(shots), total)
            if progress:
                progress(f"Scene {idx}: picture {si + 1}/{len(shots)}")
            img = ep_dir / f"{tag}_shot{si:02d}.jpg"
            prompt = build_prompt(sh["visual_prompt"], fmt, sc["cast"], sh.get("framing", ""))
            seed = providers.stable_seed(seed_key, idx, si, sh["visual_prompt"][:80])
            prompts.append(prompt)
            seeds.append(seed)
            if "source" in sh and not per_framing:
                used.append("virtual")
                continue
            prompt_file, made_by = img.with_suffix(".prompt"), img.with_suffix(".provider")
            cached = (img.is_file() and prompt_file.is_file() and prompt_file.read_text(encoding="utf-8") == prompt
                      and made_by.is_file() and made_by.read_text(encoding="utf-8") not in FALLBACK_IMAGES)
            if cached:
                used.append(made_by.read_text(encoding="utf-8"))
                continue
            got = providers.generate_image(prompt, img, aspect, negative=neg, seed=seed) or "none"
            used.append(got)
            prompt_file.write_text(prompt, encoding="utf-8")
            made_by.write_text(got, encoding="utf-8")
        # 2b. a shot whose picture only came from the local painter borrows a real picture of this scene (or the
        #     scene before) through the virtual camera: a sunny drawn farm in the middle of a horror film is worse
        real = [si for si, u in enumerate(used) if u not in FALLBACK_IMAGES and u != "virtual"]
        for si, sh in enumerate(shots):
            img = ep_dir / f"{tag}_shot{si:02d}.jpg"
            if used[si] == "virtual":
                base = sh.get("source", 0)
                donor = base if base in real else (real[0] if real else None)
                src = ep_dir / f"{tag}_shot{donor:02d}.jpg" if donor is not None else ep_dir / f"{tag}_shot{base:02d}.jpg"
                if not src.is_file() or (donor is None and used[base] in FALLBACK_IMAGES):
                    src = _previous_real_image(ep_dir, idx) or src
                if src.is_file():
                    virtual_framing(src, img, sh.get("framing", ""))
            elif used[si] in FALLBACK_IMAGES:
                donor = ep_dir / f"{tag}_shot{real[si % len(real)]:02d}.jpg" if real else _previous_real_image(ep_dir, idx)
                if donor and donor.is_file():
                    virtual_framing(donor, img, FRAMINGS[(si + 1) % len(FRAMINGS)])
                    used[si] = "borrowed"
        # 2c. movement
        for si, sh in enumerate(shots):
            at("pictures", 0.5 + si / max(1, 2 * len(shots)), si + 1, len(shots), total)
            if progress:
                progress(f"Scene {idx}: shot {si + 1}/{len(shots)}")
            img = ep_dir / f"{tag}_shot{si:02d}.jpg"
            prompt, seed = prompts[si], seeds[si]
            clip = ep_dir / f"{tag}_shot{si:02d}.mp4"
            raw = ep_dir / f"{tag}_shot{si:02d}_ai.mp4"
            # an AI video clip already made for this very picture, words and length is used again, not paid for again
            made = raw.with_suffix(".made")
            key = json.dumps({"prompt": prompt, "img": img.stat().st_size if img.is_file() else 0,
                              "dur": round(float(sh["dur"]), 2), "seed": seed, "aspect": aspect}, ensure_ascii=False)
            again = raw.is_file() and raw.stat().st_size > 1000 and made.is_file() and made.read_text(encoding="utf-8") == key
            animated = again or (img.is_file() and providers.animate_image(img, prompt, raw, sh["dur"], aspect, negative=neg, seed=seed))
            if animated and not again:
                made.write_text(key, encoding="utf-8")
            ok = img.is_file() and animated and _fit_clip(raw, clip, sh["dur"], aspect)
            if not ok and not anim3d.enabled_for(fmt):
                fmt_id = fmt.get("id", "")
                is_cartoon = fmt_id in ("village_heroes", "chhota_bheem", "cartoon_2d", "kids_3d") or any(k in fmt.get("visual", {}).get("style", "").lower() for k in ["cartoon", "2d"])
                if is_cartoon:
                    try:
                        from studio import visuals
                        cast_list = sc.get("cast") or series.get("characters") or []
                        spk = sc["lines"][0].get("speaker", "Hero") if sc.get("lines") else "Hero"
                        ok = visuals.render_3d_animated_scene(
                            characters=cast_list,
                            speaker_name=spk,
                            setting=sh.get("visual_prompt", "Indian Village"),
                            visual_style=fmt["visual"]["style"],
                            audio_path=audio,
                            out_mp4=clip,
                            duration=sh["dur"],
                            motion=sh["camera_motion"],
                            aspect_ratio=aspect
                        )
                    except Exception as ce:
                        log.warning("Animated cartoon scene render: %s", ce)
                        ok = False
                if not ok and img.is_file():
                    ok = ken_burns(img, clip, sh["dur"], sh["camera_motion"], aspect)
            if ok:
                clips.append(clip)
    if not clips:
        log.error("scene %s: no shot could be rendered", idx)
        return None

    # 3. captions (and the title card on the first scene, the ending on the last: plan 20 part P)
    ass_name = ""
    cards = _cards_ass(sc, lang, w, h, total)
    if cards and not (captions and words):
        ass_name = f"{tag}.ass"
        (ep_dir / ass_name).write_text(cards[0] + "\n" + "\n".join(cards[1]) + "\n", encoding="utf-8")
    if captions and words:
        cap, hook_look = _caption_look(fmt, aspect)
        cap_words = words   # the show's captions in Roman letters (Hinglish), the words themselves unchanged
        if (series.get("caption_script") or "") == "roman":
            from studio import roman
            cap_words = roman.words(words)
        elif lang == "hi":   # Hindi captions are all in Hindi letters: a word still in English letters is spelled in Hindi
            from studio import hindi_names
            cap_words = [dict(x, w=hindi_names.LATIN_RUN.sub(lambda m: hindi_names.to_devanagari(m.group(0)), x["w"]))
                         if hindi_names.LATIN_RUN.search(str(x.get("w") or "")) else x for x in words]
        script = "hi" if lang == "hi" and any("ऀ" <= ch <= "ॿ" for ch in "".join(x["w"] for x in cap_words)) else ""
        cap_y = int(h * float(fmt["captions"].get("position", 0.89)))
        places = _caption_places(clip3d.with_suffix(".faces.json") if "anim3d" in used else None, cap_y, h, total)
        try:
            ass = render.build_ass(cap_words, 0.0, total, "", cap, [], 0, cap_y, show_hook=False, hook_look=hook_look,
                                   script=script, play_res=(w, h), places=places,
                                   script_font=str(series.get("caption_font") or ""))
            if cards:   # the card's style beside the captions' styles, its lines after theirs
                ass = ass.replace("\n\n[Events]", "\n" + cards[0].split("Encoding\n", 1)[1].split("\n\n[Events]")[0]
                                  + "\n\n[Events]", 1).rstrip("\n") + "\n" + "\n".join(cards[1]) + "\n"
            ass_name = f"{tag}.ass"
            (ep_dir / ass_name).write_text(ass, encoding="utf-8")
        except Exception as e:  # noqa: BLE001
            log.warning("captions for scene %s failed: %s", idx, e)

    # 4. one pass: join shots + grade + captions + voice
    at("finish", length=total)
    if progress:
        progress(f"Scene {idx}: adding grade, captions and voice")
    is3d = used == ["anim3d"]
    out_fps = int(spec3d.get("fps") or FPS) if is3d else FPS   # 3D keeps its own frame rate (no copied frames)
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for c in clips:
        cmd += ["-i", c.name]
    if audio:
        cmd += ["-i", audio.name]
    else:
        cmd += ["-f", "lavfi", "-t", f"{total:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
    chain = "".join(f"[{i}:v]" for i in range(len(clips))) + f"concat=n={len(clips)}:v=1:a=0[vc];[vc]scale={w}:{h}:flags=lanczos:out_range=tv,"
    post = [f for f in [_grade_for(fmt, is3d), "format=yuv420p"] if f]
    if ass_name:
        fdir = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")
        post.insert(len(post) - 1, f"ass={ass_name}:fontsdir='{fdir}'")
    chain += ",".join(post) + "[v]"
    room = _room_sound(spec3d) if audio else ""
    chain += f";[{len(clips)}:a]aresample=48000,{room}aformat=channel_layouts=stereo,apad=whole_dur={total:.3f}[a]"
    head = list(cmd)
    build = lambda v: head + ["-filter_complex", chain, "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-r", str(out_fps),  # noqa: E731
                              *v, "-color_range", "tv", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(final.name)]
    fin = lambda f: at("finish", f, length=total)  # noqa: E731
    p = media.encode(build, lambda c: prog.ffmpeg(c, total, fin, cwd=ep_dir, timeout=900), 20, maxrate=True)
    cmd = build(media.venc(20, maxrate=True))   # (the command as made, for the tries below)
    if p.returncode != 0 and ass_name:  # a font or caption problem never loses the scene
        log.warning("scene %s with captions failed (%s); trying without", idx, p.stderr[-300:])
        cmd = [c.replace(f",ass={ass_name}:fontsdir='{fdir}'", "") if isinstance(c, str) else c for c in cmd]
        p = prog.ffmpeg(cmd, total, fin, cwd=ep_dir, timeout=900)
    if p.returncode != 0 or not final.is_file():
        log.error("scene %s render failed: %s", idx, p.stderr[-500:])
        return None
    dur = concat._get_duration(final) or total
    manifest.write_text(json.dumps({"hash": digest, "content": content, "duration": dur, "words": words, "spans": [list(x) for x in spans],
                                    "shots": len(clips),
                                    "providers": used}, ensure_ascii=False), encoding="utf-8")
    for c in clips:
        c.unlink(missing_ok=True)
        c.with_suffix(".faces.json").unlink(missing_ok=True)   # (used for the captions above)
    return {"file": final, "duration": dur, "words": words, "spans": [list(x) for x in spans], "cached": False}


# ====================================================================== the whole episode

def make_short(master: Path, out_mp4: Path, start: float = 0.0, max_dur: float = 58.0, source_aspect: str = "16:9",
               title: str = "", on_frac=None, captions: dict | None = None) -> bool:
    """A 9:16 teaser. From a 16:9 master: the picture in the middle over a blurred fill, the title on top.

    captions = {"words": episode word times, "look": caption settings, "hook": heading look, "script": "hi" or "",
    "pos": where the master's captions sit (0..1 of the height)}. With them, the master's own small captions are
    cut off the picture and the captions are drawn again, big, in the space under the picture: inside the picture
    they were tiny and half lost in the blurred fill."""
    total = concat._get_duration(master)
    if total <= 1:
        return False
    start = max(0.0, min(start, max(0.0, total - 5)))
    dur = min(max_dur, total - start)
    ass_name, fdir = "", ""
    if source_aspect == "9:16":
        vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    else:
        cut = 1.0
        if captions and captions.get("words"):
            # keep the picture above the master's captions (they sit around `pos`, up to two lines high)
            cut = max(0.6, min(1.0, float(captions.get("pos", 0.89)) - 0.13))
            fg_h = round(1080 * 9 / 16 * cut)
            fg_bottom = (1920 + fg_h) // 2
            cap_y = min(1700, fg_bottom + 150)
            try:
                ass = render.build_ass(captions["words"], start, start + dur, "", dict(captions["look"]), [], 0, cap_y,
                                       show_hook=False, hook_look=captions.get("hook"),
                                       script=captions.get("script", ""), play_res=(1080, 1920),
                                       script_font=captions.get("font", ""))
                ass_name = out_mp4.stem + "_captions.ass"
                (out_mp4.parent / ass_name).write_text(ass, encoding="utf-8")
                fdir = str(FONTS_DIR).replace("\\", "/").replace(":", "\\:")
            except Exception as e:  # noqa: BLE001
                log.warning("short captions failed: %s", e)
                ass_name, cut = "", 1.0
        top = f"crop=iw:ih*{cut:.3f}:0:0," if cut < 1.0 else ""
        vf = (f"{top}split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
              "gblur=sigma=28,eq=brightness=-0.12[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2")
        if ass_name:
            vf += f",ass={ass_name}:fontsdir='{fdir}'"
        hindi = any("ऀ" <= ch <= "ॿ" for ch in title)
        font = FONTS_DIR / ("NotoSansDevanagari-Bold.ttf" if hindi else "Anton-Regular.ttf")
        if title and font.is_file():
            tf = out_mp4.with_suffix(".title.txt")
            tf.write_text(title.strip()[:60], encoding="utf-8")
            fpath = str(font).replace("\\", "/").replace(":", "\\:")
            tpath = str(tf).replace("\\", "/").replace(":", "\\:")
            vf += (f",drawtext=fontfile='{fpath}':textfile='{tpath}':fontsize=74:fontcolor=white:"
                   f"borderw=5:bordercolor=black:x=(w-text_w)/2:y=h*0.17")

    def run(filters):
        build = lambda v: ["ffmpeg", "-y", "-v", "error", "-ss", f"{start:.2f}", "-t", f"{dur:.2f}", "-i", str(master),  # noqa: E731
                           "-filter_complex", f"[0:v]{filters}[v]", "-map", "[v]", "-map", "0:a?", *v,
                           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_mp4.name]
        return media.encode(build, lambda c: prog.ffmpeg(c, dur, on_frac, cwd=out_mp4.parent, timeout=600), 21, "fast", maxrate=True)
    p = run(vf)
    if p.returncode != 0 and ass_name:   # a caption problem never loses the short: the plain version instead
        log.warning("short with captions failed (%s); making it without", p.stderr[-300:])
        plain = vf.replace(f",ass={ass_name}:fontsdir='{fdir}'", "")
        plain = plain.split("split[a][b]", 1)
        p = run("split[a][b]" + plain[1])
    if p.returncode != 0:
        log.warning("short failed: %s", p.stderr[-300:])
    out_mp4.with_suffix(".title.txt").unlink(missing_ok=True)
    if ass_name:
        (out_mp4.parent / ass_name).unlink(missing_ok=True)
    return p.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 1000


def _episode_sound(made: list, offsets: list, fmt: dict, script: dict, seed: int, ep_dir: Path, total: float,
                   score_f: Path, fx_f: Path, amb_f: Path | None = None, show_seed: int | None = None,
                   tune: str = "") -> dict:
    """The theme music (a mood per scene, cross-faded, series tune, dips before scares) and the sound effects
    (footsteps, jumps, things named in the dialogue, stingers) for the whole episode, as two WAV files."""
    import soundfile
    theme = soundtrack.theme_for(fmt, str(script.get("music_mood") or ""))
    if not tune:   # the show's tune keeps one instrument in every episode: the one its own music asks for (Music page)
        from studio import instruments
        home = soundtrack.theme_for(fmt)
        tune = instruments.tune_for(home["base"], home["name"]) or "synth"
    segments, events, dips, moods, beds = [], [], [], [], []
    fallback = str((fmt.get("sound") or {}).get("ambience") or "")
    for k, ((idx, sc, res), off) in enumerate(zip(made, offsets)):
        st = sc.get("set") or {}
        place = " ".join(str(x or "") for x in (sc.get("setting"), st.get("kit"), st.get("place"), st.get("time")))
        mood, level = soundtrack.scene_mood(sc.get("lines") or [], theme, str(sc.get("music") or ""), place=place,
                                            seed=seed * 31 + k)
        end = offsets[k + 1] if k + 1 < len(offsets) else total
        segments.append((off, end, mood, level))
        moods.append(mood)
        spec_f = ep_dir / f"scene_{idx:02d}.scene.json"
        try:
            spec = json.loads(spec_f.read_text(encoding="utf-8")) if spec_f.is_file() else None
        except Exception:  # noqa: BLE001
            spec = None
        beds.append((off, end, sfx.scene_beds((spec or {}).get("world"), fallback)))
        for t, name, g in sfx.plan_scene(spec, res.get("words") or [], sc.get("lines") or [], res.get("spans") or [],
                                         theme, res["duration"], last_scene=k == len(made) - 1):
            events.append((off + t, name, g))
            if name == theme.get("stings", {}).get("surprise") and theme.get("dip"):
                dips.append(off + t)
    score = soundtrack.build_score(segments, total, seed, theme, dips=dips, show_seed=show_seed, tune=tune)
    if score is not None:
        soundfile.write(str(score_f), score, soundtrack.SR, subtype="PCM_16")
    if events:
        soundfile.write(str(fx_f), sfx.render_track(events, total), sfx.SR, subtype="PCM_16")
    if amb_f is not None:
        bed = soundtrack.build_ambience(beds, total, seed)
        if bed is not None:
            soundfile.write(str(amb_f), bed, soundtrack.SR, subtype="PCM_16")
    names = sorted({n for _t, n, _g in events if not n.startswith("step_")})
    return {"theme": theme["name"], "moods": moods, "effects": len(events), "effect_names": names,
            "ambience": [[k for k, _l, _m in b] for _s, _e, b in beds]}


def _remember_places(scenes: list, series: dict, fmt: dict) -> dict:
    """Every place the episode uses goes into the series' Location Vault (once), so it looks the same every time
    the story comes back to it, and the user can see and fix it. Returns the series as saved."""
    from studio import memory
    from studio.anim3d import sets as _sets
    sid = series.get("id")
    if not sid or not memory.get_series(sid):
        return series
    import hashlib as _h
    for sc in scenes:
        st = sc.get("set") if isinstance(sc.get("set"), dict) else {}
        name = str(st.get("location_name") or sc.get("setting") or "").strip()
        if not name:
            continue
        w = _sets.scene_set(sc, fmt, series, 1)
        memory.register_location(sid, {"name": name, "kit": w["preset"], "era": w.get("era", ""), "culture": w.get("culture", ""),
                                       "seed": w.get("seed") or int(_h.md5(name.lower().encode("utf-8")).hexdigest()[:8], 16),
                                       "landmarks": w.get("landmarks", [])})
    return memory.get_series(sid) or series


def _episode_cast_on_screen(scenes: list, script: dict, series: dict) -> None:
    """A scene only the narrator speaks shows this episode's characters (the cast chosen for it, else the ones who
    talk most in it), not always the first two of the Vault."""
    vault = {c.get("name", "").strip().lower(): c for c in series.get("characters", []) if c.get("name")}
    cast = [n for n in (script.get("cast") or []) if str(n).strip().lower() in vault]
    if not cast:
        count: dict = {}
        for sc in scenes:
            for ln in sc.get("lines", []):
                n = ln.get("speaker", "").strip()
                if n.lower() in vault:
                    count[n] = count.get(n, 0) + 1
        cast = [n for n, _ in sorted(count.items(), key=lambda kv: -kv[1])]
    if not cast:
        return
    for sc in scenes:
        talkers = [ln for ln in sc.get("lines", []) if ln.get("speaker", "").strip().lower() in vault]
        if not talkers and not sc.get("characters"):
            sc["characters"] = cast[:3]


def _place_key(sc: dict) -> str:
    """Which place a scene is in, so two scenes in the same place share what stands there."""
    st = sc.get("set") if isinstance(sc.get("set"), dict) else {}
    return str(st.get("location_name") or st.get("place") or sc.get("setting") or "").strip().lower()


def _left_in_place(spec_file: Path) -> list | None:
    """The things a made scene left standing in its place (not thought bubbles, far-off places or things that flew
    off), as they should stand at the start of the next scene there."""
    try:
        spec = json.loads(spec_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out = []
    for p in (spec.get("story") or {}).get("props") or []:
        if p.get("how") in ("bubble", "far") or any(e.get("do") in ("fly_off",) for e in p.get("events") or []):
            continue
        keep = {k: p[k] for k in ("name", "x", "z", "color", "scale", "model", "recipe", "size") if k in p}
        keep["how"] = "hang" if p.get("how") == "hang" else "set"
        out.append(keep)
    return out[:8]


def prep_memo(ep_dir: Path) -> dict:
    """What getting an episode ready has already done (prep.json in its folder), so a resume does not do it again:
      "rows":      the finished "Getting ready" steps, shown as ♻️ Reused when a resume does not need them
      "no_thing" / "no_move" / "no_place": names the AI could not give a look (or a movement) for this episode;
                   asked once, not on every resume (the scene then uses its stand-in, as the first time)"""
    try:
        d = json.loads((Path(ep_dir) / "prep.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def prep_memo_save(ep_dir: Path, **parts) -> None:
    """Parts of prep.json written (the others kept)."""
    try:
        d = prep_memo(ep_dir)
        d.update(parts)
        f = Path(ep_dir) / "prep.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".json.part")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        tmp.replace(f)
    except OSError as e:
        log.warning("prep.json not saved: %s", e)


def build_episode(series: dict, ep_num: int, script: dict, ep_dir: Path, progress=None, on_status=None,
                  started_at: float | None = None, keep_finished: bool = False, prep=None) -> dict:
    """Render every scene, stitch, score and cut the short.
    progress(pct, message) gets a percentage and a line of text; on_status(status) gets the full status from
    studio/progress.py (every scene's stage, time taken, time left) for the progress panel.
    prep(label, detail="", frac=0) is told each step of getting ready before the first scene (things, movements and
    places designed), so the panel says what is happening; prep(None) when it is done."""
    def say(label, detail="", frac=0.0):
        if prep:
            try:
                prep(label, detail, frac)
            except Exception:  # noqa: BLE001
                pass
    fmt = formats.resolve(series)
    lang = (series.get("default_language") or "en").lower()
    aspect = fmt["aspect_ratio"]
    ep_dir.mkdir(parents=True, exist_ok=True)
    say("Checking the scenes and their places")
    _stops.discard(str(Path(ep_dir).resolve()))   # a Stop pressed for an earlier run is forgotten
    scenes = [normalize_scene(s, series, fmt, lang) for s in script.get("scenes", [])]
    _episode_cast_on_screen(scenes, script, series)
    series = _remember_places(scenes, series, fmt)
    memo = prep_memo(ep_dir)   # (what a run before already tried: a resume does not ask the AI for it again)
    no_look = {k: set(memo.get(k) or []) for k in ("no_thing", "no_move", "no_place")}
    if anim3d.enabled_for(fmt) and series.get("id"):   # every thing the script names gets its look first (Prop Vault)
        try:
            from studio import memory
            from studio.anim3d import props as _props
            if _props.prepare(series["id"], {"scenes": scenes}, tried=no_look["no_thing"],
                              say=lambda d, f: say("Designing the things in the scenes", d, f)):
                series = memory.get_series(series["id"]) or series
        except Exception as e:  # noqa: BLE001
            log.warning("preparing the episode's things failed: %s", e)
        prep_memo_save(ep_dir, no_thing=sorted(no_look["no_thing"]))
        try:   # actions the lines mention that nobody was given: acted by who does them (when the studio can)
            from studio.anim3d import motions as _motions
            for _sc in scenes:
                _motions.act_mentions(_sc)
        except Exception as e:  # noqa: BLE001
            log.warning("acting the mentioned actions failed: %s", e)
        try:   # actions the acting asks for that are not hand-made: learned once (the Motion Vault), then kept
            from studio.anim3d import motions as _motions
            learned = _motions.prepare({"scenes": scenes}, (series.get("default_language") or "en").lower(),
                                       series.get("title", ""), tried=no_look["no_move"],
                                       say=lambda d, f: say("Learning new movements", d, f))
            if learned:
                log.info("learned new movements: %s", ", ".join(learned))
                for _sc in scenes:   # the ones just learned can now be acted where a line mentions them
                    _motions.act_mentions(_sc)
        except Exception as e:  # noqa: BLE001
            log.warning("learning the episode's new movements failed: %s", e)
        prep_memo_save(ep_dir, no_move=sorted(no_look["no_move"]))
        try:   # places no set kit fits (a volcano lab, an ice palace): designed once and kept in the Location Vault
            from studio import memory
            from studio.anim3d import places as _places
            if _places.prepare(series["id"], scenes, (series.get("default_language") or "en").lower(),
                               tried=no_look["no_place"], say=lambda d, f: say("Designing new places", d, f)):
                series = memory.get_series(series["id"]) or series
        except Exception as e:  # noqa: BLE001
            log.warning("designing the episode's new places failed: %s", e)
        prep_memo_save(ep_dir, no_place=sorted(no_look["no_place"]))
    carried: dict[str, list] = {}   # the things left standing in each place, for the next scene there
    onscreen: list = []   # what each scene really shows (studio/anim3d/onscreen.py)

    def changed(st):
        if on_status:
            on_status(st)
        if progress:
            progress(st["progress"], st["message"])
    if anim3d.enabled_for(fmt):   # the speeds of this kind of episode: format, look and drawing height
        look = "toon" if series.get("look") == "toon" else "cinematic" if series.get("look") == "real" \
            else fmt.get("render_style", "cinematic")
        speeds = prog.speed_key("anim3d", fmt.get("id", ""), look, min(anim3d.render_size(aspect)))
    else:
        speeds = prog.speed_key("pictures", fmt.get("id", ""))
    say(None)   # ready: the scenes take over the panel
    tr = prog.Tracker(scenes, ep_dir, changed, started_at=started_at, kind=speeds,
                      ep_num=ep_num, title=str(script.get("title") or ""))
    tr.push(force=True)

    def stopped():   # Stop pressed: everything made so far is kept, and the episode can be resumed
        _stops.discard(str(Path(ep_dir).resolve()))
        tr.end(False, stopped=True)
        return {"ok": False, "stopped": True, "can_resume": True, "progress": tr.status(),
                "error": "Stopped by you. Press Resume to carry on: everything finished is kept."}

    rendered, starts, t = [], [], 0.0
    scene_words = []   # (words, duration) per made scene, for the short's captions
    made = []          # (scene index, scene, result) per made scene, for the music and the sound effects
    for i, sc in enumerate(scenes):   # how each scene joins the next (plan 20 part L): the same place, a new place, later
        nxt = scenes[i + 1] if i + 1 < len(scenes) else None
        sc["_join"] = {"prev": scenes[i - 1].get("_join", {}).get("next") if i else None,
                       "next": _join_kind(sc, nxt) if nxt else "end"}
    if scenes:   # the episode's own opening and ending (plan 20 part P)
        from studio import memory
        before = memory.get_episode(series.get("id", ""), ep_num - 1) if ep_num > 1 and series.get("id") else None
        after = memory.get_episode(series.get("id", ""), ep_num + 1) if series.get("id") else None
        scenes[0]["_title"] = {"show": str(series.get("title") or ""), "ep": ep_num, "title": str(script.get("title") or ""),
                               "before": str((before or {}).get("title") or "")}
        scenes[-1]["_ending"] = {"next": str((after or {}).get("title") or "")}
    for i, sc in enumerate(scenes):
        idx = i + 1
        if stop_asked(ep_dir):
            return stopped()
        place = _place_key(sc)
        if place in carried:
            sc["_carry"] = carried[place]   # what the last scene here left in the place is still there
        if i + 1 < len(scenes):   # the next scene's voices, made while this one is drawn
            voices_ahead(scenes[i + 1], idx + 1, ep_dir, fmt, keep_finished)
        try:
            res = render_scene(sc, idx, ep_dir, series, fmt, lang, seed_key=f"{series.get('id')}:{ep_num}",
                               stage=lambda name, i=idx, **k: tr.scene(i, name, **k), keep_finished=keep_finished)
        except tts.VoiceServiceError as e:
            # no internet for the voices: every next scene would fail too. Stop; Resume carries on later and
            # keeps the scenes already made.
            log.warning("voice service unreachable at scene %s: %s", idx, e)
            msg = ("Could not reach Microsoft's voice service (check the internet connection). "
                   "Press Resume to carry on: the finished scenes are kept.")
            tr.scene(idx, "failed", error=msg)
            tr.end(False)
            return {"ok": False, "error": msg, "progress": tr.status(), "can_resume": True}
        except anim3d.Stopped:
            return stopped()
        except Exception as e:  # noqa: BLE001
            log.exception("scene %s failed", idx)
            res = None
            tr.scene(idx, "failed", error=str(e))
        if res:
            tr.scene(idx, "cached" if res.get("cached") else "done", 1.0, length=res["duration"])
            starts.append(t)
            t += res["duration"]
            rendered.append(res["file"])
            scene_words.append((res.get("words") or [], res["duration"]))
            made.append((idx, sc, res))
            onscreen.append(_onscreen(ep_dir / f"scene_{idx:02d}.scene.json", series, idx, sc))   # what is in the picture
            left = _left_in_place(ep_dir / f"scene_{idx:02d}.scene.json")   # what it left standing in its place
            if left is not None:
                carried[place] = left
        elif tr.scenes[i]["stage"] != "failed":
            tr.scene(idx, "failed", error="This scene could not be made")

    if stop_asked(ep_dir):
        return stopped()
    if not rendered:
        tr.end(False)
        return {"ok": False, "error": "No scene could be rendered", "progress": tr.status()}
    try:   # "What's on screen" for every scene (kept after the scene files are cleaned up)
        (ep_dir / "onscreen.json").write_text(json.dumps({"scenes": [r for r in onscreen if r]}, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    except OSError as e:
        log.warning("could not save what's on screen: %s", e)

    tr.step("stitch", "running")
    # scenes are joined straight: each scene already ends and begins with a camera movement that carries over
    # (rising away, coming down into the next place: plan 20 part L, decision 5 — never a fade or a dissolve)
    trans = "cut" if anim3d.enabled_for(fmt) else fmt["motion"].get("transition", "fade")
    stitched = ep_dir / f"episode_{ep_num:03d}_voice.mp4"
    ok = concat.stitch_scenes(rendered, stitched, transition="none" if trans == "cut" else trans, transition_dur=0.5,
                              on_frac=lambda f: tr.step("stitch", "running", f))
    tr.step("stitch", "done" if ok else "failed")
    master = ep_dir / f"episode_{ep_num:03d}_master.mp4"
    # where each scene sits in the joined video (scenes overlap by the fade when they are joined with one)
    overlap = 0.0 if (len(rendered) >= 5 or trans == "cut" or len(rendered) == 1) else 0.5
    offsets, off = [], 0.0
    for _i, _sc, r in made:
        offsets.append(off)
        off += r["duration"] - overlap
    sound = {}
    if stop_asked(ep_dir):
        return stopped()
    if ok:
        tr.step("music", "running", 0.02)
        snd = fmt["sound"]
        mood = script.get("music_mood") or snd.get("music", "calm")
        seed = providers.stable_seed(series.get("id", ""), ep_num)   # each episode its own music, not the series'
        score_f, fx_f = ep_dir / f"episode_{ep_num:03d}_score.wav", ep_dir / f"episode_{ep_num:03d}_sfx.wav"
        amb_f = ep_dir / f"episode_{ep_num:03d}_ambience.wav"
        try:
            sound = _episode_sound(made, offsets, fmt, script, seed, ep_dir, concat._get_duration(stitched),
                                   score_f, fx_f, amb_f,
                                   show_seed=providers.stable_seed(series.get("id", ""), 0),   # (the show's own tune)
                                   tune=str(series.get("tune_instrument") or ""))   # its instrument (Step 6 A4)
        except Exception as e:  # noqa: BLE001  (the episode still gets the plain music loop)
            log.warning("theme music / sound effects failed: %s", e)
        tr.step("music", "running", 0.12)
        if not soundtrack.mix_video(stitched, master, mood=mood, ambience=snd.get("ambience", ""),
                                    music_db=float(snd.get("music_db", -12)), seed=seed,
                                    on_frac=lambda f: tr.step("music", "running", 0.12 + 0.88 * f),
                                    music_file=score_f if score_f.is_file() else None,
                                    sfx_file=fx_f if fx_f.is_file() else None,
                                    ambience_file=amb_f if amb_f.is_file() else None,
                                    ambience_db=-15 if amb_f.is_file() else -30):
            stitched.replace(master)
            tr.step("music", "skipped")
        else:
            stitched.unlink(missing_ok=True)
            tr.step("music", "done")
        score_f.unlink(missing_ok=True)
        fx_f.unlink(missing_ok=True)
        amb_f.unlink(missing_ok=True)
    else:
        tr.step("music", "skipped")

    if ok and master.is_file():   # the checks after making (plan 20 part Q), into "What's on screen"
        tr.step("checks", "running")   # (its own row: on a long episode it takes minutes, 2 December)
        try:
            _picture_checks(master, made, offsets, ep_dir / "onscreen.json",
                            on_frac=lambda f: tr.step("checks", "running", f))
            tr.step("checks", "done")
        except Exception as e:  # noqa: BLE001  (a check never stops the episode)
            log.warning("the checks after making could not run: %s", e)
            tr.step("checks", "skipped")
    else:
        tr.step("checks", "skipped")

    short = ep_dir / f"episode_{ep_num:03d}_short.mp4"
    if stop_asked(ep_dir):
        return stopped()
    if ok and master.is_file():
        tr.step("short", "running")
        pick = next((i for i, s in enumerate(scenes) if s.get("teaser")), 0)
        start = starts[pick] if pick < len(starts) else 0.0
        # the words at their time in the master
        all_words, off = [], 0.0
        for ws, d in scene_words:
            all_words += [dict(w, s=w["s"] + off, e=w["e"] + off) for w in ws]
            off += d - overlap
        cap_look, hook_look = _caption_look(fmt, "9:16")
        if (series.get("caption_script") or "") == "roman":   # (as in the episode)
            from studio import roman
            all_words = roman.words(all_words)
        hi = lang == "hi" and any("ऀ" <= ch <= "ॿ" for ch in "".join(w["w"] for w in all_words))
        made = make_short(master, short, start=start, source_aspect=aspect, title=script.get("title", ""),
                          on_frac=lambda f: tr.step("short", "running", f),
                          captions={"words": all_words, "look": cap_look, "hook": hook_look, "script": "hi" if hi else "",
                                    "font": str(series.get("caption_font") or ""),
                                    "pos": float(fmt["captions"].get("position", 0.89))} if all_words else None)
        tr.step("short", "done" if made else "failed")
    else:
        tr.step("short", "skipped")

    done_ok = ok and master.is_file()
    tr.end(done_ok)
    return {"ok": done_ok, "master": master if master.is_file() else None,
            "short": short if short.is_file() else None,
            "duration": concat._get_duration(master) if master.is_file() else 0,
            "scenes": scenes, "format": fmt["id"], "progress": tr.status(), "sound": sound}


def _picture_checks(master: Path, made: list, offsets: list, onscreen_file: Path, on_frac=None) -> list:
    """Look through the finished episode for what a viewer would notice (plan 20 part Q): a picture that does not
    change for more than 3 seconds, a black picture, a long silence, a shaking or stop-go picture. Each is added to its scene's "not shown" list in
    "What's on screen", with what to do. Returns the problems found as (scene, what, why).
    on_frac(0..1) hears how far along it is: the first pass (still, black, silent) is the first 40%, the shaking
    check the rest."""
    tell = on_frac or (lambda f: None)
    cmd = ["ffmpeg", "-v", "info", "-i", str(master),
           "-vf", "scale=320:-2,freezedetect=n=0.003:d=3,blackdetect=d=0.4:pix_th=0.08",
           "-af", "silencedetect=n=-45dB:d=4", "-f", "null", "-"]
    p = prog.ffmpeg(cmd, concat._get_duration(master), on_frac=lambda f: tell(0.4 * f), timeout=1800)
    log_text = p.stderr or ""
    tell(0.4)
    found = []

    def spans(start_key, end_key):
        starts = [float(m) for m in re.findall(start_key + r":\s*([0-9.]+)", log_text)]
        ends = [float(m) for m in re.findall(end_key + r":\s*([0-9.]+)", log_text)]
        return [(a, ends[k] if k < len(ends) else None) for k, a in enumerate(starts)]

    def scene_at(t):
        k = 0
        for j, off in enumerate(offsets):
            if t >= off - 0.01:
                k = j
        return made[k][0] if made else 1, t - (offsets[k] if offsets else 0)

    for a, b in [(a, b) for a, b in spans("freeze_start", "freeze_end")]:
        idx, at = scene_at(a)
        long_ = f"{(b - a):.1f} s" if b else "to the end"
        found.append((idx, f"a still picture at {at:.1f} s ({long_})",
                      "nothing on screen moved for that long; make this scene again"))
    for a, b in spans("black_start", "black_end"):
        idx, at = scene_at(a)
        found.append((idx, f"a black picture at {at:.1f} s", "the picture went black; make this scene again"))
    for a, b in spans("silence_start", "silence_end"):
        idx, at = scene_at(a)
        long_ = f"{(b - a):.1f} s" if b else "to the end"
        found.append((idx, f"silence at {at:.1f} s ({long_})", "no voice, music or sound for that long"))
    try:   # is the picture smooth: no shaking, no stop-go (studio/smoothness.py; plan 20 part K)
        from studio import smoothness
        for t, what, why in smoothness.problems(master, on_frac=lambda f: tell(0.4 + 0.6 * f)):
            idx, at = scene_at(t)
            found.append((idx, re.sub(r"at [0-9.]+ s", f"at {at:.1f} s", what, count=1), why))
    except Exception as e:  # noqa: BLE001  (a check never stops the episode)
        log.warning("the smoothness check could not run: %s", e)
    if found and onscreen_file.is_file():
        data = json.loads(onscreen_file.read_text(encoding="utf-8"))
        for sc in data.get("scenes", []):
            sc["not_shown"] = [x for x in sc.get("not_shown", []) if not x.get("check")]   # the last check's results go
            for idx, what, why in found:
                if sc.get("scene") == idx:
                    sc["not_shown"].append({"kind": "check", "what": what, "why": why, "check": True})
        onscreen_file.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return found


def _onscreen(scene_file: Path, series: dict, idx: int, sc: dict) -> dict | None:
    """One scene's "What's on screen" (studio/anim3d/onscreen.py), from the 3D scene it was made from."""
    try:
        from studio.anim3d import onscreen as _os
        return _os.report(json.loads(scene_file.read_text(encoding="utf-8")), series, idx,
                          [ln.get("text", "") for ln in sc.get("lines") or []], sc.get("mentions"))
    except Exception as e:  # noqa: BLE001  (a scene made without 3D has no scene description)
        log.info("no 'What's on screen' for scene %s: %s", idx, e)
        return None


# what an episode's folder keeps once it is finished: only what PeakCut still reads after that (2 December, the
# owner's choice: a finished episode is never made again, so its working files only confuse). Everything else in the
# folder goes: every scene_* file (voices, captions, mouth shapes, 3D descriptions, AI pictures and clips, scene
# videos), the sound pieces and the 3D drawing's piece folders.
KEEP_AFTER_FINISH = (
    re.compile(r"^episode_\d+_master\.mp4$"),         # the episode
    re.compile(r"^episode_\d+_short\.mp4$"),          # the 9:16 short
    re.compile(r"^episode_\d+_narrative_\w+\.mp3$"),  # the narrator's telling of the episode (made when asked for)
    re.compile(r"^script\.json$"),                     # the script: Script Review, the pitches, the originality check
    re.compile(r"^onscreen\.json$"),                   # What's on screen
    re.compile(r"^progress\.json$"),                   # how the making went (the production view)
)


def cleanup_episode_intermediates(ep_dir: Path, ep_num: int) -> dict:
    """Once the master and short are made: keep only KEEP_AFTER_FINISH, delete every other file in the episode's
    folder and the 3D drawing's piece folders. Nothing is deleted when the master is missing."""
    master = ep_dir / f"episode_{ep_num:03d}_master.mp4"
    if not master.is_file() or master.stat().st_size < 10_000:
        return {"removed": 0, "freed_bytes": 0}
    removed, freed = 0, 0
    for p in list(ep_dir.iterdir()):
        if p.is_file() and not any(r.search(p.name) for r in KEEP_AFTER_FINISH):
            try:
                sz = p.stat().st_size
                p.unlink()
                removed += 1
                freed += sz
            except OSError:
                pass
    for d in list(ep_dir.glob(".scene_*_3d_chunks")):
        if d.is_dir():
            shutil.rmtree(d, ignore_errors=True)
    log.info("Cleaned %d working files in %s (freed %.1f MB)", removed, ep_dir.name, freed / (1024 * 1024))
    return {"removed": removed, "freed_bytes": freed}
