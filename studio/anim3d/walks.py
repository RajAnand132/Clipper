"""Walking styles from real people (Step 6 part A5, 2 December): each character's walk fits who they are and how
they feel.

Until now every character walked with the same made-up swing of the arms and legs (runtime.js walkPose). With the
100STYLE download (Mason, Starke and Komura, 2022; CC BY 4.0: free to use with a credit line, see CREDIT) a walking
character uses one of 18 recorded walks instead:

    an old person walks like an old person (Old), a king or a proud boss walks proudly (Proud), a soldier or a guard
    marches (March), a monk or a sage walks calmly (Monk), a robot walks like a robot (Robot), a zombie like a zombie,
    a thief tiptoes (Tiptoe), a big person walks heavily (Heavyset), a penguin or a duck waddles (Penguin), a hen
    walks like a chicken (Chicken), a cool teenager walks with hands in pockets (HandsInPockets);
    and anyone else walks the way they feel at that moment: sad (Depressed), happy (Elated; a happy child skips),
    angry (Angry), scared or creeping in the dark (InTheDark), in a hurry (Rushed); otherwise a plain walk (Neutral).

How a recording becomes a walk: from each style's forward walk, the straight, steady stretches are cut into single
steps (left foot forward to left foot forward); each step is measured in our characters' joints the same way the
Motion Vault measures recordings (motion_library._measure: legs, knees, arms, elbows, lean, body turn and tilt, head
nod, how high the hips are) at 24 points, and the middle (median) step of all of them is kept. The swing of the arms
and legs is made as big as our cartoon walk's (our characters have short legs and big heads: a real person's swing
looks stiff on them), around each style's own way of holding them (a zombie's arms stay up, a sad walk's head down).
The step's speed is the style's own (an old walk is slower, a hurried one quicker).

Only the 18 forward walks are taken from the 1.5 GB collection (read straight out of the zip on Zenodo: about 45 MB
downloaded), and only the measured steps are kept (data/assets/motions/walks.json, about 100 KB).
Without the download every character walks as before.
"""
from __future__ import annotations

import io
import json
import logging
import math
import re
from pathlib import Path

import numpy as np

from studio import config
from studio.anim3d import motion_library as ml

log = logging.getLogger("peakcut.walks")

FILE = config.DATA_DIR / "assets" / "motions" / "walks.json"
ZIP_URL = "https://zenodo.org/api/records/8127870/files/100STYLE.zip/content"
CREDIT = ("Walking styles: the 100STYLE dataset by Ian Mason, Sebastian Starke and Taku Komura (2022), "
          "CC BY 4.0, https://doi.org/10.5281/zenodo.8127870")
PHASES = 24
JOINTS = ["leg_l", "leg_r", "knee_l", "knee_r", "arm_l_raise", "arm_r_raise", "arm_l_out", "arm_r_out",
          "elbow_l", "elbow_r", "lean", "turn", "tilt", "head_nod", "lift"]
CARTOON_LEG, CARTOON_ARM = 0.75, 0.7   # how far the old cartoon walk swings legs and arms (runtime.js walkPose)

# the walks taken, and what each is for
STYLES = {
    "Neutral": "a plain walk", "Old": "an old person", "Proud": "a king, queen or proud boss",
    "Depressed": "feeling sad", "Elated": "feeling happy", "Angry": "feeling angry",
    "InTheDark": "scared, creeping in the dark", "Rushed": "in a hurry", "Heavyset": "a big, heavy person",
    "Robot": "a robot", "Zombie": "a zombie or a mummy", "March": "a soldier, guard or police officer",
    "Monk": "a monk, sage or priest", "HandsInPockets": "a cool teenager", "Skip": "a happy child",
    "Tiptoe": "a thief or someone sneaking", "Penguin": "a penguin or a duck", "Chicken": "a hen or a rooster",
}
# who walks how, from what they are (their species, look and name); the first match wins
WHO = [
    ("Zombie", r"zombie|mummy|ज़ॉम्बी|ममी"),
    ("Robot", r"robot|android|रोबोट"),
    ("Penguin", r"penguin|duck|पेंगुइन|बत्तख"),
    ("Chicken", r"\bhen\b|chicken|rooster|मुर्गी|मुर्गा"),
    ("March", r"soldier|guard|police|army|cadet|सिपाही|सैनिक|पुलिस|दरोगा|पहरेदार"),
    ("Monk", r"monk|sage|saint|priest|pandit|rishi|guru|hermit|साधु|ऋषि|पंडित|गुरु|पुजारी|संत|मुनि"),
    ("Proud", r"\bking\b|queen|emperor|maharaja|minister|boss|राजा|रानी|महाराज|मंत्री|सम्राट"),
    ("Tiptoe", r"thief|robber|burglar|spy|sneaky|चोर|डाकू|जासूस"),
    ("Heavyset", r"\bfat\b|chubby|plump|heavy|stout|big[- ]bellied|मोटा|मोटी|मोटू"),
    ("HandsInPockets", r"teen|teenager|cool dude|rebel|किशोर"),
]
FEEL = {"sad": "Depressed", "crying": "Depressed", "lonely": "Depressed", "hurt": "Depressed",
        "happy": "Elated", "excited": "Elated", "joy": "Elated", "proud": "Proud",
        "angry": "Angry", "scared": "InTheDark", "afraid": "InTheDark", "fear": "InTheDark", "terrified": "InTheDark",
        "mysterious": "InTheDark", "whisper": "InTheDark", "worried": "InTheDark"}
# kinds whose walk comes from who they are, whatever they feel (a robot does not walk sadly like a person)
FIXED = {"Zombie", "Robot", "Penguin", "Chicken", "March", "Monk"}
HURRY = 1.9   # metres a second: faster than this is a hurried walk (the narrated runs have their own run)


def _data() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8")) if FILE.is_file() else {}
    except (OSError, ValueError):
        return {}


def have() -> bool:
    d = _data().get("styles") or {}
    return all(s in d for s in STYLES)


def missing() -> list[str]:
    d = _data().get("styles") or {}
    return [s for s in STYLES if s not in d]


def style_for(text: str, design: dict | None, feel: str = "", speed: float = 0.0) -> str:
    """The walk for a character ("" = the old cartoon walk: not a person, or no download)."""
    d = design or {}
    if d.get("type") not in ("human", "robot", None):
        return ""   # animals and creatures keep their own walk
    t = (text or "").lower()
    who = "Robot" if d.get("type") == "robot" else next((s for s, rx in WHO if re.search(rx, t, re.I)), "")
    if who in FIXED:
        return who
    if speed > HURRY:
        return "Rushed"
    by_feel = FEEL.get((feel or "").lower(), "")
    if by_feel == "Elated" and d.get("age") == "child":
        by_feel = "Skip"
    if by_feel and not (d.get("age") == "old" and by_feel in ("Elated", "Skip")):
        return by_feel
    if who:
        return who
    if d.get("age") == "old":
        return "Old"
    return "Neutral"


def walk_for(name: str) -> dict | None:
    """One style's step for the runtime: {name, rate, keys: {joint: [PHASES values]}} (None without the download)."""
    d = _data()
    s = (d.get("styles") or {}).get(name)
    if not s:
        return None
    return {"name": name, "rate": s["rate"], "keys": s["keys"]}


# ---------------------------------------------------------------- measuring the recordings
class _Style(ml._Bvh):
    """A 100STYLE recording: CMU-like BVH, its own bone names."""
    NAMES = {"hips": "Hips", "neck": "Neck", "head": "Head", "arm_l": "LeftShoulder", "elbow_l": "LeftElbow",
             "hand_l": "LeftWrist", "arm_r": "RightShoulder", "elbow_r": "RightElbow", "hand_r": "RightWrist",
             "leg_l": "LeftHip", "knee_l": "LeftKnee", "foot_l": "LeftAnkle", "leg_r": "RightHip",
             "knee_r": "RightKnee", "foot_r": "RightAnkle"}

    def __init__(self, text: str):   # (read from text: the file never has to be kept)
        p = Path(config.TMP_DIR) / "_walk.bvh"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        try:
            super().__init__(p)
        finally:
            p.unlink(missing_ok=True)

    def bone(self, key: str):
        return self.index.get(self.NAMES[key])


def measure(text: str) -> dict | None:
    """A recording's walk: the median step of its straight, steady stretches, and how long a step takes."""
    sk = _Style(text)
    b = {k: sk.bone(k) for k in _Style.NAMES}
    if any(v is None for v in b.values()):
        return None
    rest = sk.world(None)
    rp = lambda k: rest[b[k]][:3, 3]   # noqa: E731
    left0 = ml._flat(rp("leg_l") - rp("leg_r"))
    ctx = {"head_rest": rest[b["head"]][:3, :3], "fwd_rest": ml._unit(np.cross(left0, ml.UP)),
           "stand": max(1e-3, float(rp("hips")[1] - min(rp("foot_l")[1], rp("foot_r")[1])))}
    step = 2   # every second frame (30 a second) is plenty for a step
    frames = [sk.world(i * sk.dt) for i in range(0, sk.frames, step)]
    dt = sk.dt * step
    ctx["floor"] = float(np.percentile([min(w[b["foot_l"]][1, 3], w[b["foot_r"]][1, 3]) for w in frames], 2))
    keys = [ml._measure(sk, b, w, ctx) for w in frames]
    hips = np.array([w[b["hips"]][:3, 3] for w in frames])
    sig = np.array([k["leg_l"] - k["leg_r"] for k in keys])
    sig = np.convolve(sig, np.ones(3) / 3, mode="same")
    ups = [i for i in range(1, len(sig)) if sig[i - 1] < 0 <= sig[i]]   # the left foot passing forward
    cycles = []
    for a, c in zip(ups, ups[1:]):
        dur = (c - a) * dt
        if not 0.55 <= dur <= 2.2:
            continue
        move = hips[c, [0, 2]] - hips[a, [0, 2]]
        dist = float(np.hypot(*move))
        speed = dist / dur / 100.0   # (centimetres)
        # straight: where the hips head at the start of the step and at its end, within 20 degrees
        h0 = hips[min(len(hips) - 1, a + 3), [0, 2]] - hips[a, [0, 2]]
        h1 = hips[c, [0, 2]] - hips[max(0, c - 3), [0, 2]]
        cosang = float(h0 @ h1) / (np.linalg.norm(h0) * np.linalg.norm(h1) + 1e-9)
        if speed < 0.25 or cosang < math.cos(math.radians(20)):
            continue
        u = np.linspace(0, c - a, PHASES, endpoint=False)
        cyc = {j: np.interp(u, np.arange(c - a + 1), [keys[i][j] for i in range(a, c + 1)]) for j in JOINTS}
        cycles.append((dur, cyc))
    if len(cycles) < 4:
        return None
    period = float(np.median([d for d, _ in cycles]))
    med = {j: np.median(np.array([cy[j] for _, cy in cycles]), axis=0) for j in JOINTS}
    return {"period": period, "cycles": len(cycles), "keys": med}


def _finish(raw: dict) -> dict:
    """The measured steps made ready for our characters: swings as big as the cartoon walk's (by the plain walk's
    swing), around each style's own way of holding the limbs; the hips' bob around their middle; step speed against
    the plain walk's."""
    n = raw["Neutral"]
    amp = lambda v: float(np.max(v) - np.min(v)) / 2   # noqa: E731
    leg_gain = CARTOON_LEG / max(0.05, (amp(n["keys"]["leg_l"]) + amp(n["keys"]["leg_r"])) / 2)
    arm_gain = CARTOON_ARM / max(0.05, (amp(n["keys"]["arm_l_raise"]) + amp(n["keys"]["arm_r_raise"])) / 2)
    leg_gain, arm_gain = min(2.2, leg_gain), min(2.5, arm_gain)
    out_base = float(np.mean(np.concatenate([n["keys"]["arm_l_out"], n["keys"]["arm_r_out"]])))
    # a real person's thighs and head sit a little forward and down of our characters' rest (legs straight down,
    # face to the front): each style is held against the plain walk's, so only its own difference shows
    leg_base = float(np.mean(np.concatenate([n["keys"]["leg_l"], n["keys"]["leg_r"]])))
    nod_base = float(np.mean(n["keys"]["head_nod"]))
    lean_base = float(np.mean(n["keys"]["lean"]))
    styles = {}
    for name, r in raw.items():
        k = {}
        for j, v in r["keys"].items():
            v = np.asarray(v, float)
            m = float(np.mean(v))
            if j in ("leg_l", "leg_r"):
                v = (m - leg_base) + (v - m) * leg_gain
            elif j in ("knee_l", "knee_r"):
                v = v * 0.85
            elif j == "head_nod":
                v = np.clip(v - nod_base, -0.35, 0.3)
            elif j == "lean":
                v = np.clip(v - lean_base, -0.15, 0.12)   # (a big head on a short body: a full lean looks like a fall)
            elif j in ("arm_l_raise", "arm_r_raise"):
                v = m + (v - m) * arm_gain
            elif j in ("arm_l_out", "arm_r_out"):
                v = np.maximum(0.0, v - out_base)   # only how much further out than a plain walk holds them
            elif j == "lift":
                v = np.clip(v - m, -0.06, 0.06)
            k[j] = [round(float(x), 4) for x in v]
        styles[name] = {"rate": round(float(np.clip(n["period"] / r["period"], 0.6, 1.5)), 3),
                        "period": round(r["period"], 3), "steps": r["cycles"], "keys": k}
    return styles


def _remote_zip():
    import zipfile

    import httpx

    class Remote(io.RawIOBase):   # the zip read in pieces straight from Zenodo: only the files asked for travel
        def __init__(self, url):
            self.url, self.pos = url, 0
            r = httpx.get(url, headers={"Range": "bytes=0-0", "User-Agent": "PeakCut-assets"}, follow_redirects=True, timeout=60)
            r.raise_for_status()
            self.size = int(r.headers["content-range"].split("/")[1])

        def seekable(self):
            return True

        def readable(self):
            return True

        def seek(self, off, whence=0):
            self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
            return self.pos

        def tell(self):
            return self.pos

        def readinto(self, buf):
            if self.pos >= self.size:
                return 0
            end = min(self.size, self.pos + len(buf)) - 1
            for _ in range(3):
                try:
                    d = httpx.get(self.url, headers={"Range": f"bytes={self.pos}-{end}", "User-Agent": "PeakCut-assets"},
                                  follow_redirects=True, timeout=180).content
                    break
                except httpx.HTTPError:
                    d = b""
            buf[:len(d)] = d
            self.pos += len(d)
            return len(d)

    return zipfile.ZipFile(io.BufferedReader(Remote(ZIP_URL), buffer_size=1 << 20))


def fetch(read=None) -> None:
    """Read the 18 forward walks out of 100STYLE's zip on Zenodo, measure them, keep only the steps.
    read(name) -> the BVH text can be given instead (tests, or files already on disk)."""
    z = None if read else _remote_zip()
    raw = {}
    for name in STYLES:
        print(f"  walk {name} ({STYLES[name]})", flush=True)
        text = read(name) if read else z.read(f"100STYLE/{name}/{name}_FW.bvh").decode("utf-8", "replace")
        r = measure(text)
        if r:
            raw[name] = r
        else:
            log.warning("walk %s: no clean steps found", name)
    if "Neutral" not in raw:
        raise RuntimeError("the plain walk could not be measured")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps({"credit": CREDIT, "styles": _finish(raw)}, separators=(",", ":")), encoding="utf-8")
    (FILE.parent / "WALKS_CREDIT.txt").write_text(CREDIT + "\n", encoding="utf-8")
