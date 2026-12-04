"""The Motion Vault: any action a script names can be acted, learned once and kept (plan 14, Stage 5b; plan 17).

An action the script's acting asks for ("pours", "salutes", "stretches", "cries") is found, in order:
  1. among the hand-made actions (studio/anim3d/acting.py ACTS: walk, pick, give, eat, open, board...);
  2. in the Motion Vault: movements learned before (kept for the whole studio, so every series learns);
  3. in the motion library: recorded movements (Quaternius; studio/anim3d/motion_library.py), turned into the
     same form;
  4. otherwise the AI designs it: key poses over time for the joints every character has.
Whatever is learned is saved in <data>/assets/motions/vault.json and reused, so the same action is never designed
twice and costs nothing the second time.

A movement ("recipe") is a list of key poses over a few seconds. Each key sets some joints; any joint a key does not
set is at rest. The angles are in degrees from the AI and kept in radians after being made safe (clamped to what a
body can do), so a movement can never bend a character wrongly. The 3D engine (web/studio3d/motion.js) plays it
smoothly between the keys, easing in and out, and can loop it for as long as the line lasts.

The joints, for a character facing the viewer (arm_r is the character's own right arm, arm_l its left):
    arm_l_raise, arm_r_raise   arm forward and up (0 down by the side, 90 straight forward, 170 straight up)
    arm_l_out, arm_r_out       arm out to the side (0 by the side, 90 straight out)
    elbow_l, elbow_r           elbow bend (0 straight, 90 a right angle: the forearm comes forward and up)
    leg_l, leg_r               leg forward (positive) or back (negative)
    knee_l, knee_r             knee bend (0 straight, 90 a right angle: the shin goes back)
    lean                       body bends forward (positive) or back (negative)
    turn                       body turns to its left (positive) or right (negative)
    tilt                       body leans to one side
    head_nod                   head down (positive) or up (negative)
    head_turn, head_tilt       head turns, head tilts
    lift                       the whole body goes up (a hop) or down (a crouch), in metres
"""
from __future__ import annotations

import json
import logging
import math
import re
import threading
import time

from studio import ai, config, usage

log = logging.getLogger("peakcut.motions")

VAULT = config.DATA_DIR / "assets" / "motions" / "vault.json"
LIBRARY = config.DATA_DIR / "assets" / "motions" / "library.json"   # recorded movements (motion_library.py)
STATE = config.DATA_DIR / "assets" / "motions" / "state.json"       # how often each is used; recorded ones turned off
_lock = threading.Lock()
_cache: dict = {"mtime": None, "data": {}}
_lib_cache: dict = {"mtime": None, "data": {}}

# joint: (lowest, highest) in degrees (lift: metres). Outside these a body would bend wrongly, so they are clamped.
JOINTS = {
    "arm_l_raise": (-60, 175), "arm_r_raise": (-60, 175), "arm_l_out": (-20, 100), "arm_r_out": (-20, 100),
    "elbow_l": (0, 150), "elbow_r": (0, 150),
    "leg_l": (-45, 95), "leg_r": (-45, 95), "knee_l": (0, 150), "knee_r": (0, 150),
    "lean": (-30, 60), "turn": (-60, 60), "tilt": (-30, 30),
    "head_nod": (-40, 40), "head_turn": (-70, 70), "head_tilt": (-30, 30),
    "lift": (-0.6, 0.8),
}
SECONDS = (0.6, 6.0)
MAX_KEYS = 12          # an AI-designed movement
MAX_KEYS_LIBRARY = 60  # a recorded one (8 keys a second, up to 6 s)

MOTION_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "name": {"type": "STRING"},
        "words": {"type": "ARRAY", "items": {"type": "STRING"}},
        "seconds": {"type": "NUMBER"},
        "loop": {"type": "BOOLEAN"},
        "keys": {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
            "at": {"type": "NUMBER"}, **{j: {"type": "NUMBER"} for j in JOINTS}}, "required": ["at"]}},
    },
    "required": ["name", "seconds", "keys"],
}


# ---------------------------------------------------------------- names
def canon(act) -> str:
    """One name per action: "Pours", "pour water", "pour-water" all become "pour"... only the verb is kept when the
    script added its object ("pour_water" stays as written: it is a different movement from "pour")."""
    a = re.sub(r"[^a-z_ \-]+", "", str(act or "").strip().lower())
    a = re.sub(r"[\s\-]+", "_", a).strip("_")
    first, _, rest = a.partition("_")   # "pours" -> "pour", "cries" -> "cry", "washes" -> "wash"
    if len(first) > 3 and first.endswith("ies"):
        first = first[:-3] + "y"
    elif len(first) > 4 and first.endswith(("sses", "shes", "ches", "xes")):
        first = first[:-2]
    elif len(first) > 3 and first.endswith("s") and not first.endswith("ss"):
        first = first[:-1]
    return (first + ("_" + rest if rest else ""))[:40]


def builtin(act: str) -> bool:
    """A hand-made action (it needs no learning)."""
    from studio.anim3d import acting
    return act in acting.ACTS or acting._canon(act) in acting.ACTS


# ---------------------------------------------------------------- the vault
def _load() -> dict:
    try:
        mt = VAULT.stat().st_mtime
    except OSError:
        return {}
    if _cache["mtime"] != mt:
        try:
            _cache["data"] = json.loads(VAULT.read_text(encoding="utf-8")) or {}
        except (OSError, ValueError) as e:
            log.warning("the Motion Vault could not be read: %s", e)
            _cache["data"] = {}
        _cache["mtime"] = mt
    return _cache["data"]


def _save(data: dict) -> None:
    VAULT.parent.mkdir(parents=True, exist_ok=True)
    part = VAULT.with_name(VAULT.name + ".part")
    part.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    part.replace(VAULT)   # whole or not at all
    _cache["mtime"] = None


def library() -> dict:
    """The recorded movements (studio/anim3d/motion_library.py): name -> movement. Empty until it is built."""
    try:
        mt = LIBRARY.stat().st_mtime
    except OSError:
        return {}
    if _lib_cache["mtime"] != mt:
        try:
            _lib_cache["data"] = json.loads(LIBRARY.read_text(encoding="utf-8")) or {}
        except (OSError, ValueError):
            _lib_cache["data"] = {}
        _lib_cache["mtime"] = mt
    return _lib_cache["data"]


def all_motions() -> dict:
    """Every learned movement: name -> recipe."""
    return dict(_load())


def recipe(act) -> dict | None:
    """The learned movement for an action (by its name or any of its words, English or Hindi), or None."""
    name, said = canon(act), str(act or "").strip().lower()
    if not name and not said:
        return None
    off = set(_state().get("off") or [])   # recorded movements turned off on the Movements page
    lib = {k: v for k, v in library().items() if k not in off}
    for data in (_load(), lib):   # learned before, then the recorded movements
        if name in data:
            return data[name]
        for r in data.values():   # any of its words, in English or Hindi ("डालती")
            words = [str(w).lower() for w in r.get("words") or []]
            if (name and name in words) or said in words:
                return r
    return None


def keep(rec: dict) -> dict:
    """Save a movement in the vault (made safe first). Returns what was saved."""
    rec = clean(rec)
    with _lock:
        data = dict(_load())
        old = data.get(rec["name"]) or {}
        rec["uses"] = int(old.get("uses") or 0)
        rec["made"] = old.get("made") or time.strftime("%Y-%m-%d %H:%M")   # when it was learned (newest first on the page)
        data[rec["name"]] = rec
        _save(data)
    return rec


def forget(name: str) -> bool:
    """Remove a learned movement (future episodes only: finished ones keep theirs)."""
    with _lock:
        data = dict(_load())
        if data.pop(canon(name), None) is None:
            return False
        _save(data)
    return True


def _state() -> dict:
    try:
        return json.loads(STATE.read_text(encoding="utf-8")) or {}
    except (OSError, ValueError):
        return {}


def _save_state(st: dict) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    part = STATE.with_name(STATE.name + ".part")
    part.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    part.replace(STATE)


def used(names) -> None:
    """Count that these movements were played in a scene (learned and recorded ones alike)."""
    names = [canon(n) for n in names if n]
    if not names:
        return
    with _lock:
        st = _state()
        uses = st.setdefault("uses", {})
        for n in names:
            uses[n] = int(uses.get(n) or 0) + 1
        _save_state(st)


def switch(name: str, on: bool) -> bool:
    """Turn a recorded movement off (it is not used; the AI may design that action instead) or back on."""
    name = canon(name)
    if name not in library():
        return False
    with _lock:
        st = _state()
        off = set(st.get("off") or [])
        (off.discard if on else off.add)(name)
        st["off"] = sorted(off)
        _save_state(st)
    return True


def rename(name: str, new: str) -> dict | None:
    """Give a learned movement a new name; the old name keeps finding it (it stays one of its words)."""
    name, new = canon(name), canon(new)
    if not new or builtin(new):
        return None
    with _lock:
        data = dict(_load())
        rec = data.pop(name, None)
        if rec is None or new in data:
            return None
        rec["name"] = new
        rec["words"] = sorted({new, name, *rec.get("words", [])})[:16]
        data[new] = rec
        _save(data)
        st = _state()
        if name in st.get("uses", {}):
            st["uses"][new] = st["uses"].pop(name)
            _save_state(st)
    return rec


def redo(name: str, sentence: str = "", lang: str = "en") -> dict | None:
    """Design a learned movement again (the AI's new try replaces it; if the AI cannot, the old one stays)."""
    name = canon(name)
    old = _load().get(name)
    if not old:
        return None
    forget(name)
    rec = design(name, sentence or name.replace("_", " "), lang, "Movements page")
    if rec:
        rec = keep(dict(rec, words=sorted({*rec.get("words", []), *old.get("words", [])})[:16]))
        return rec
    keep(old)
    return None


def listing() -> list[dict]:
    """Every movement the studio knows besides the hand-made ones, for the Movements page: learned ones first."""
    st = _state()
    uses, off = st.get("uses") or {}, set(st.get("off") or [])
    out = []
    for kind, data in (("ai", _load()), ("library", library())):
        for n, r in data.items():
            out.append({"name": n, "words": [w for w in r.get("words") or [] if w != n][:8], "from": kind, "made": r.get("made") or "",
                        "source": r.get("source") or ("Designed by the AI" if kind == "ai" else ""),
                        "seconds": r.get("seconds"), "loop": bool(r.get("loop")), "uses": int(uses.get(n) or 0),
                        "off": n in off})
    return out


# ---------------------------------------------------------------- making a movement safe
def _num(v, default=0.0) -> float:
    try:
        f = float(v)
        return f if math.isfinite(f) else default
    except (TypeError, ValueError):
        return default


def clean(rec: dict) -> dict:
    """A movement made safe: known joints only, angles clamped to what a body can do (and in radians), keys in time
    order inside its length, at least a start and an end. A recipe already cleaned stays the same."""
    done = bool(rec.get("_clean"))
    secs = max(SECONDS[0], min(SECONDS[1], _num(rec.get("seconds"), 2.0)))
    keys = []
    most = MAX_KEYS_LIBRARY if rec.get("from") == "library" else MAX_KEYS
    for k in (rec.get("keys") or [])[:most * 2]:
        if not isinstance(k, dict):
            continue
        key = {"at": round(max(0.0, min(secs, _num(k.get("at")))), 3)}
        for j, (lo, hi) in JOINTS.items():
            if k.get(j) is None:
                continue
            v = _num(k.get(j))
            if j == "lift":
                key[j] = round(max(lo, min(hi, v)), 3)
            elif done:   # already in radians
                key[j] = round(max(math.radians(lo), min(math.radians(hi), v)), 4)
            else:
                key[j] = round(math.radians(max(lo, min(hi, v))), 4)
        keys.append(key)
    keys.sort(key=lambda k: k["at"])
    keys = keys[:most]
    if not keys or keys[0]["at"] > 0:
        keys.insert(0, {"at": 0.0})   # from rest
    loop = bool(rec.get("loop"))
    if keys[-1]["at"] < secs:
        keys.append(dict(keys[0], at=secs) if loop else {"at": secs})   # back to the start (a loop) or to rest
    words = sorted({canon(rec.get("name"))} | {str(w).strip() for w in rec.get("words") or [] if str(w).strip()})
    return {"name": canon(rec.get("name")), "words": words[:12], "seconds": round(secs, 2), "loop": loop,
            "keys": keys, "from": rec.get("from") or "ai", "uses": int(rec.get("uses") or 0), "_clean": True,
            **({"linear": True} if rec.get("linear") else {}), **({"source": rec["source"]} if rec.get("source") else {})}


# ---------------------------------------------------------------- learning a new one
def _prompt(name: str, sentence: str, lang: str) -> str:
    joints = "\n".join(f"  {j}: {lo} to {hi}" + (" (metres)" if j == "lift" else " (degrees)") for j, (lo, hi) in JOINTS.items())
    return f"""Design the body movement for the action "{name}" for a cartoon character in a children's 3D animation.
The line it comes from: "{sentence or name}".

The character stands facing the viewer. Describe the movement as key poses over time: "seconds" is its length
(0.6 to 6), and each key has "at" (seconds from the start) and only the joints that move. A joint a key leaves out
is at rest (arms hanging by the side, standing straight). Start and end near rest unless the action holds a pose.
Use 3 to 8 keys. Make it clear and readable from far away, a little exaggerated like a cartoon. "loop": true only for
an action that repeats while it lasts (crying, dancing, laughing, scrubbing).

The joints and their ranges (arm_r is the character's right arm; arm raise: 0 = hanging, 90 = straight forward,
170 = straight up; arm out: 0 = by the side, 90 = straight out sideways; leg: forward positive; lean: forward
positive; turn: to the character's left positive; head_nod: down positive; elbow: 0 straight to 150 fully
bent, the forearm coming forward and up (a salute: arm raised and out, elbow about 130); knee: 0 straight to 150, the
shin going back (crouching or kneeling bends both knees)):
{joints}

"words": how people say this action, in English and in {'Hindi (Devanagari, e.g. डालना, डालती है)' if lang == 'hi' else lang.upper()}."""


def design(act, sentence: str = "", lang: str = "en", where: str = "") -> dict | None:
    """A movement for an action the studio does not know yet: from the vault when it was learned before, else
    designed by the AI and kept. None when there is no AI or it could not design one."""
    name = canon(act)
    if not name or builtin(name):
        return None
    have = recipe(name)
    if have:
        return have
    if not ai.ready():
        return None
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, _prompt(name, sentence, lang), MOTION_SCHEMA, "Studio: design a movement",
                                    where, timeout=45)
            res = raw[0] if isinstance(raw, tuple) else raw
            if isinstance(res, dict) and res.get("keys"):
                rec = keep(dict(res, name=name, words=[name, *(res.get("words") or [])], **{"from": "ai"}))
                if len(rec["keys"]) >= 2 and any(len(k) > 1 for k in rec["keys"]):
                    return rec
                forget(name)   # nothing moved: not worth keeping
        except Exception as e:  # noqa: BLE001
            log.warning("designing the movement %s with %s failed: %s", name, m, e)
    return None


def script_actions(script: dict) -> list[tuple[str, str]]:
    """Every action a script's acting asks for that is neither hand-made nor learned yet: (action, its line)."""
    seen, out = set(), []
    for sc in script.get("scenes") or []:
        lines = sc.get("lines") or []
        asked = [(d.get("act"), str(ln.get("text") or "")) for ln in lines for d in ln.get("do") or [] if isinstance(d, dict)]
        # and the actions the lines mention that nobody was given (the acting step's "mentions")
        asked += [(m.get("what"), str(lines[m["line"]].get("text") or "") if isinstance(m.get("line"), int) and m["line"] < len(lines) else "")
                  for m in sc.get("mentions") or [] if isinstance(m, dict) and m.get("kind") == "action"]
        for act, text in asked:
            name = canon(act)
            if name and name not in seen and not builtin(name) and not recipe(name):
                seen.add(name)
                out.append((name, text))
    return out


def act_mentions(scene: dict) -> int:
    """An action a line mentions that nobody was given ("Chiki climbs the tree", with no climbing in the acting) is
    given to the character who does it (the one the mention names, else the line's speaker), at the word that says
    it, when the studio can do it (hand-made, learned or recorded). Returns how many were added."""
    from studio.anim3d import acting
    lines, added = scene.get("lines") or [], 0
    for m in scene.get("mentions") or []:
        if not isinstance(m, dict) or m.get("kind") != "action" or not isinstance(m.get("line"), int) or m["line"] >= len(lines):
            continue
        ln = lines[m["line"]]
        name = canon(m.get("what"))
        known = builtin(name) or recipe(m.get("what")) or recipe(name)
        if not name or not known:
            continue
        have = {canon(acting._canon(d.get("act"))) for l2 in lines for d in l2.get("do") or [] if isinstance(d, dict)}
        if canon(acting._canon(name)) in have or name in have:
            continue   # already acted somewhere in the scene
        who = m.get("who") or (ln.get("speaker") if str(ln.get("speaker") or "").lower() != "narrator" else "")
        if not who:
            continue
        ln.setdefault("do", []).append({"who": who, "act": name, "at": m.get("said") or "", "_from": "mention"})
        added += 1
    return added


def prepare(script: dict, lang: str = "en", where: str = "", limit: int = 8, say=None,
            tried: set | None = None) -> list[str]:
    """Before an episode is made: every action its acting asks for that the studio cannot do yet is learned (at most
    `limit` new ones). Returns the names learned. say(detail, frac) is told each one. tried: actions this episode
    already asked for and could not learn: skipped, and new failures added (a resume does not ask again)."""
    learned = []
    tried = tried if tried is not None else set()
    todo = [(n, s) for n, s in script_actions(script) if n not in tried][:limit]
    for k, (name, sentence) in enumerate(todo):
        if say:
            say(f"{k + 1} of {len(todo)} ({str(name).replace('_', ' ')})", k / max(1, len(todo)))
        rec = design(name, sentence, lang, where)
        if rec:
            learned.append(rec["name"])
        else:
            tried.add(name)
    return learned
