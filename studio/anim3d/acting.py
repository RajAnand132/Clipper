"""The script's acting: what the characters do, where things are, and what the camera shows (plan 14, Stage 3).

The script writer (studio/storyteller.py) writes, besides the words:
  - for a scene, "setup": the things in the place at the start (with colour, number, size and where they are) and
    where each character starts;
  - for a line, "do" (who does what, to whom or what, from which word), "camera" (which shot, on whom or what) and
    "react" (who looks at whom or what, with which face).

This file is the one list of what the 3D studio can act out (ACTS, FACES, SHOTS, WHERE). The script writer is shown
exactly this list, so it only asks for what can be done; anything else is turned into the nearest thing that
exists, or left out and noted (spec["acting"]["dropped"], shown later in "What's on screen").
The Director (director.py) calls plan() and carries the result out: moves through the blocking planner, gestures,
looks and faces at their words, the camera's shot for a line, and the things set in the place from the start.
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------- what can be acted out (shown to the script writer)
ACTS = {
    # moves: the blocking planner walks them (studio/anim3d/blocking.py ACT_WORDS)
    "walk_in": "walks into the scene (before or at their first line)",
    "walk_to": "walks over to someone (target: a character)",
    "come_closer": "comes up close to someone (target: a character)",
    "hug": "hugs someone (target: a character)",
    "touch": "pats someone or puts a hand on their shoulder (target: a character)",
    "step_back": "steps back (surprise, fear)",
    "pace": "walks up and down (thinking, worrying)",
    "walk_out": "walks out of the scene (on or after their last line)",
    # gestures
    "wave": "waves", "point": "points (target: a character or a thing)", "nod": "nods", "shrug": "shrugs",
    "think": "hand on chin, thinking", "look_around": "looks around, searching", "jump": "jumps for joy",
    "bounce": "a happy little hop", "dance": "dances (only for a real celebration)",
    # looking
    "look_at": "looks at someone or something (target)",
    # with things and the body (plan 14, Stage 5): target is the thing, in English ("banana", "door", "boat")
    "pick": "picks a thing into their hand, from a tree, the ground or a table (target: the thing)",
    "hold": "holds a thing in their hand (target: the thing)",
    "put": "puts down the thing they hold (target: where: another thing like 'basket', or 'ground')",
    "give": "gives the thing they hold to someone (target: the character)",
    "eat": "eats food (target: the food; what they hold when no target)",
    "peel": "peels a fruit they hold (target: the fruit)",
    "throw": "throws the thing they hold (target: towards a character, or 'away')",
    "open": "opens a door, gate, box or chest (target: the thing)",
    "push": "pushes something (target: the thing)",
    "sit": "sits down (target: a thing to sit on, optional)",
    "sleep": "lies down asleep",
    "clap": "claps", "fall": "trips and falls, then gets up", "hide": "crouches down to hide",
    "climb": "climbs up a tree (target: tree)", "run": "runs over to someone or something (target)",
    "board": "gets into a boat or a vehicle (target: boat, car, auto, bus, tractor, cart, scooter or bicycle)",
    "row": "rows the boat, which then moves",
    "drive": "drives or rides off in a vehicle; gets in first if not in it yet (target: car, auto, bus, tractor, cart, scooter or bicycle)",
    # everyday actions (added 30 November): with things, with each other, and greetings
    "close": "closes a door or gate (target: the door or gate)",
    "kick": "kicks a ball or a thing on the ground, which flies off (target: the thing)",
    "read": "reads a book, letter, map or newspaper held in both hands (target: the thing; a book if none)",
    "cook": "cooks, stirring a pot (target: pot)",
    "bat": "swings a cricket bat (target: bat)",
    "high_five": "goes up to someone and gives them a high five (target: a character)",
    "shake_hands": "goes up to someone and shakes hands (target: a character)",
    "fly": "flies up into the air, arms out, and lands again (a fairy, a superhero, a bird)",
    "namaste": "greets with folded hands and a small bow (namaste)",
    "salute": "salutes, hand to the forehead",
    "pray": "prays, hands folded, head bowed, eyes closed",
    "sing": "sings, arms open, swaying gently",
    "enter_through": "walks in through a door or gate (target: the door)",
    "exit_through": "walks out through a door or gate (target: the door)",
    "travel": "everyone sets off together down a road to a far place (target: the place: mountain, temple, castle, village, city, forest)",
}
# actions with a thing: the Director (director._with_things) gives the thing its moves and the character its pose
WITH_THINGS = {"pick", "hold", "put", "give", "eat", "peel", "throw", "open", "push", "sit", "sleep", "clap", "fall",
               "hide", "climb", "run", "board", "row", "drive", "enter_through", "exit_through", "travel",
               "close", "kick", "read", "cook", "bat"}
LONG_OK = {"think", "look_around", "point", "nod", "shrug", "wave", "sing", "pray"}   # may go on while talking (at most 3.5 s)
# what the AI sometimes writes when a line has no action: not an action, never listed as one that could not be done
NO_ACTION = {"", "none", "null", "nil", "n/a", "na", "nothing", "no_action", "no_movement", "idle", "-"}
SHORT = {"jump": 1.25, "bounce": 0.9, "dance": 2.4, "wave": 1.4, "nod": 1.0, "shrug": 1.0, "fly": 4.0, "namaste": 1.8,
         "salute": 1.8, "pray": 3.0, "sing": 3.5}
TARGETED = {"walk_to", "come_closer", "hug", "touch", "point", "look_at", "pick", "hold", "put", "give", "eat", "peel",
            "throw", "open", "push", "sit", "climb", "run", "board", "drive", "enter_through", "exit_through", "travel",
            "close", "kick", "read", "cook", "bat", "high_five", "shake_hands"}   # the actions that are towards someone
MOVES = {"walk_in", "walk_to", "come_closer", "hug", "touch", "step_back", "pace", "walk_out", "high_five", "shake_hands"}
GESTURES = {"wave", "point", "nod", "shrug", "think", "look_around", "jump", "bounce", "dance", "fly", "namaste", "salute",
            "pray", "sing"}
TOGETHER = {"high_five", "shake_hands", "hug"}   # two characters meet: both step towards each other and take the pose
FACES = ["happy", "excited", "sad", "angry", "surprised", "scared", "calm"]
SHOTS = {
    "close": "a close-up on one character (on: who)",
    "two": "two characters together (on: who, with: the other)",
    "over_shoulder": "over one character's shoulder onto another (on: who is seen, with: whose shoulder)",
    "wide": "everyone, and the place around them",
    "high": "from high above the place",
    "thing": "close on a thing in the scene (on: the thing)",
}
WHERE = ["left", "right", "center", "back", "front-left", "front-right", "on_tree", "in_hand:<character name>"]

# other words the script writer may use, and what they become
ALIAS = {
    "walk": "walk_to", "go_to": "walk_to", "goes_to": "walk_to",
    "approach": "come_closer", "approaches": "come_closer", "comes_closer": "come_closer", "go_near": "come_closer",
    "enter": "walk_in", "enters": "walk_in", "arrive": "walk_in", "arrives": "walk_in", "comes_in": "walk_in",
    "exit": "walk_out", "exits": "walk_out", "leave": "walk_out", "leaves": "walk_out", "goes_out": "walk_out",
    "embrace": "hug", "pat": "touch", "pats": "touch", "back_away": "step_back", "steps_back": "step_back",
    "walk_around": "pace", "paces": "pace", "waves": "wave", "points": "point", "point_at": "point",
    "nods": "nod", "shrugs": "shrug", "thinks": "think", "search": "look_around", "looks_around": "look_around",
    "jumps": "jump", "hop": "bounce", "celebrate": "jump", "dances": "dance", "look": "look_at", "looks_at": "look_at",
    "watch": "look_at", "stare": "look_at", "cheer": "jump",
    "pick_up": "pick", "picks": "pick", "pluck": "pick", "plucks": "pick", "take": "pick", "takes": "pick", "grab": "pick",
    "holds": "hold", "carry": "hold", "carries": "hold", "put_down": "put", "puts": "put", "place": "put", "drop": "put",
    "gives": "give", "hand_over": "give", "eats": "eat", "bite": "eat", "peels": "peel", "throws": "throw", "toss": "throw",
    "opens": "open", "unlock": "open", "pushes": "push", "sits": "sit", "sit_down": "sit", "sleeps": "sleep",
    "lie_down": "sleep", "claps": "clap", "falls": "fall", "trip": "fall", "hides": "hide", "crouch": "hide",
    "climbs": "climb", "runs": "run", "run_to": "run", "runs_to": "run", "get_in": "board", "gets_in": "board",
    "rows": "row", "paddle": "row", "sail": "row", "enter_door": "enter_through", "exit_door": "exit_through",
    "drives": "drive", "drive_off": "drive", "drives_off": "drive", "ride": "drive", "rides": "drive",
    "ride_off": "drive", "drive_away": "drive", "rides_off": "drive",
    "closes": "close", "shut": "close", "shuts": "close", "shut_door": "close", "close_door": "close",
    "kicks": "kick", "kick_ball": "kick", "reads": "read", "read_book": "read", "reading": "read",
    "stir": "cook", "stirs": "cook", "cooks": "cook", "cooking": "cook", "batting": "bat", "bats": "bat",
    "swing_bat": "bat", "high5": "high_five", "highfive": "high_five", "high_fives": "high_five",
    "handshake": "shake_hands", "shakes_hands": "shake_hands", "shake_hand": "shake_hands",
    "flies": "fly", "fly_up": "fly", "flying": "fly", "fly_away": "fly", "namaskar": "namaste", "pranam": "namaste",
    "fold_hands": "namaste", "salutes": "salute", "prays": "pray", "praying": "pray", "sings": "sing", "singing": "sing",
    "set_off": "travel", "sets_off": "travel", "journey": "travel", "head_to": "travel", "heads_to": "travel",
    "walk_together": "travel", "go_on_a_journey": "travel", "travels": "travel",
}
# asked for, and coming in a later stage: noted, not acted yet
LATER: set = set()   # (every action asked for is now acted: hand-made, recorded, or designed once by the AI)
SHOT_ALIAS = {"close_up": "close", "closeup": "close", "ots": "over_shoulder", "two_shot": "two", "group": "wide",
              "establishing": "wide", "aerial": "high", "top": "high", "insert": "thing", "object": "thing"}
FACE_ALIAS = {"joy": "happy", "glad": "happy", "laughing": "happy", "thrilled": "excited", "shocked": "surprised",
              "amazed": "surprised", "afraid": "scared", "fear": "scared", "upset": "sad", "crying": "sad",
              "mad": "angry", "relaxed": "calm", "curious": "surprised", "worried": "scared"}


def prompt_text() -> str:
    """The acting the script writer may use, in the words it will see in the prompt."""
    acts = "; ".join(f"{k} ({v})" for k, v in ACTS.items())
    shots = "; ".join(f"{k} ({v})" for k, v in SHOTS.items())
    return (f"ACTIONS (\"act\"): {acts}.\nFACES: {', '.join(FACES)}.\nCAMERA SHOTS (\"shot\"): {shots}.\n"
            f"WHERE a thing or a character is: {', '.join(WHERE)}, or \"near <character name>\".")


# ---------------------------------------------------------------- reading what the script asked for
def _key(s) -> str:
    return re.sub(r"[^\wऀ-ॿ]+", "", str(s or "")).lower()


def _canon(act: str) -> str:
    a = re.sub(r"[\s\-]+", "_", str(act or "").strip().lower())
    return ALIAS.get(a, a)


def _who(name, cast: list, ids: dict):
    """The cast member a name in the script means (any spelling: "Chiki", "चिकी"), or None."""
    if not name:
        return None
    k = str(name).strip().lower()
    if k in ids:
        return ids[k]
    from studio.anim3d.director import _skeleton
    sk = _skeleton(str(name))
    return next((c["id"] for c in cast if len(sk) >= 3 and _skeleton(c["name"]) == sk), None)


def word_time(at, line: dict, words: list) -> float:
    """When a word of the line is said ("तोड़ा", "Look"), else just after the line starts."""
    k = _key(at)
    if k:
        for w in words:
            if line["s"] - 0.05 <= float(w["s"]) <= line["e"] + 0.05:
                wk = _key(w.get("w"))
                if wk and (wk == k or (len(k) >= 3 and (k in wk or wk in k))):
                    return float(w["s"])
    return line["s"] + 0.2


def plan(sc: dict, cast: list, lines: list, words: list, total: float) -> dict:
    """What the script's acting asks for, checked against what can be done:
    {"moves": {line index: [{who, act, near, t}]}, "gestures": [...], "looks": [...], "faces": [...],
     "camera": {line index: shot}, "setup": {"things": [...], "start": {who: where}}, "done": [...], "dropped": [...]}"""
    ids = {c["name"].lower(): c["id"] for c in cast}
    out = {"moves": {}, "gestures": [], "looks": [], "faces": [], "camera": {}, "setup": {"things": [], "start": {}},
           "done": [], "dropped": [], "things": []}
    src = sc.get("lines") or []
    for i, l in enumerate(lines):
        raw = src[i] if i < len(src) else {}
        for d in raw.get("do") or []:
            if not isinstance(d, dict):
                continue
            act_raw = str(d.get("act") or "").strip()
            if re.sub(r"[\s-]+", "_", act_raw.lower()) in NO_ACTION:   # "None", "null": nothing to do, nothing to list
                continue
            who_raw = str(d.get("who") or raw.get("speaker") or "").strip()
            act, who = _canon(d.get("act")), _who(d.get("who") or raw.get("speaker"), cast, ids)
            plain = f"{who_raw[:40]}: {act_raw[:40]}"
            if who is None:
                if len(who_raw) > 40 or len(who_raw.split()) > 5:
                    continue   # (the AI thinking out loud where a name belongs: not a character, not worth listing)
                out["dropped"].append(f"{plain} (not in this scene)")
                continue
            target = (d.get("target") or d.get("to") or d.get("thing")) if act in TARGETED else None
            tid = _who(target, cast, ids)
            if tid == who:   # (towards themselves means nothing)
                tid, target = None, None
            t = word_time(d.get("at"), l, words)
            if act == "touch" and tid is None and target:   # touching a thing: going up to it and pushing gently
                act = "push"
            if act in MOVES:
                if act in ("walk_to", "come_closer", "hug", "touch", *TOGETHER) and tid is None and act != "walk_to":
                    out["dropped"].append(f"{plain} (needs someone to go to)")
                    continue
                if act == "walk_to" and tid is None:   # to a thing: the Director walks them to where it stands
                    out.setdefault("things", []).append({"who": who, "act": "walk_to", "target": target, "to": None,
                                                         "thing": target, "t": round(t, 2), "line": i, "end": round(l["e"], 2)})
                    out["done"].append(plain)
                    continue
                out["moves"].setdefault(i, []).append({"who": who, "act": act, "near": tid, "t": round(t, 2)})
                if act in TOGETHER:   # both raise a hand (the runtime waits until they are close enough)
                    for a_, b_ in ((who, tid), (tid, who)):
                        out["gestures"].append({"who": a_, "type": act, "at_who": b_, "t0": round(t, 2),
                                                "t1": round(min(total, l["e"] + 1.2), 2)})
            elif act in GESTURES:
                # only calm gestures last a whole line; a hop, a jump or a dance is a moment, never a long dance
                hold = d.get("while_talking") and act in LONG_OK
                t1 = min(l["e"], t + 3.5) if hold else min(total, t + SHORT.get(act, 1.2))
                g = {"who": who, "type": act, "t0": round(t, 2), "t1": round(max(t + 0.5, t1), 2)}
                if tid:
                    g["at_who"] = tid
                out["gestures"].append(g)
            elif act in WITH_THINGS:
                out.setdefault("things", []).append({"who": who, "act": act, "target": target if act not in ("give",) else None,
                                                     "to": tid, "thing": None if tid else (target or d.get("thing")),
                                                     "t": round(t, 2), "line": i, "end": round(l["e"], 2),
                                                     "line_text": l.get("text", "")})
            elif act == "look_at":
                lk = {"t0": round(t, 2), "t1": round(min(total, t + 2.2), 2), "who": [who]}
                if tid:
                    lk["at_who"] = tid
                elif target:
                    lk["thing"] = target
                out["looks"].append(lk)
            else:
                # not hand-made: a movement learned before (the Motion Vault, studio/anim3d/motions.py)
                from studio.anim3d import motions as _motions
                rec = _motions.recipe(d.get("act"))
                if not rec:
                    out["dropped"].append(f"{plain} (a new movement: it is learned when the episode is made)")
                    continue
                # a repeating one (crying, dancing) goes on while they talk; others play once
                last = min(l["e"] + 0.3, t + 6.0) if rec.get("loop") else t + float(rec.get("seconds") or 2.0)
                out["gestures"].append({"who": who, "type": "motion", "name": rec["name"], "t0": round(t, 2),
                                        "t1": round(min(total, max(t + 0.6, last)), 2)})
            out["done"].append(plain)
        for r in raw.get("react") or []:
            if not isinstance(r, dict):
                continue
            who = _who(r.get("who"), cast, ids)
            if who is None:
                continue
            t = word_time(r.get("at"), l, words)
            face = FACE_ALIAS.get(str(r.get("face") or "").lower(), str(r.get("face") or "").lower())
            if face in FACES and face != "calm":
                out["faces"].append({"who": who, "t0": round(t, 2), "t1": round(min(total, max(l["e"], t + 1.5)), 2), "emo": face})
            to = r.get("to") or r.get("target")
            if to:
                tid = _who(to, cast, ids)
                lk = {"t0": round(t, 2), "t1": round(min(total, t + 2.0), 2), "who": [who]}
                lk.update({"at_who": tid} if tid else {"thing": to})
                out["looks"].append(lk)
        cam = raw.get("camera")
        if isinstance(cam, dict) and cam.get("shot"):
            shot = SHOT_ALIAS.get(str(cam["shot"]).lower(), str(cam["shot"]).lower())
            if shot in SHOTS:
                c = {"shot": shot}
                on = cam.get("on")
                if shot == "thing":
                    c["thing"] = on
                else:
                    c["on"] = _who(on, cast, ids)
                    c["with"] = _who(cam.get("with"), cast, ids)
                out["camera"][i] = c
    st = sc.get("setup") if isinstance(sc.get("setup"), dict) else {}
    for th in st.get("things") or []:
        if isinstance(th, dict) and str(th.get("thing") or "").strip():
            out["setup"]["things"].append(th)
    for s0 in st.get("start") or []:
        if isinstance(s0, dict):
            who = _who(s0.get("who"), cast, ids)
            where = str(s0.get("where") or "").lower()
            if who and where in ("left", "right", "center", "centre", "back"):
                out["setup"]["start"][who] = "center" if where == "centre" else where
    return out


def place_start(cast: list, start: dict) -> None:
    """Where the script says each character starts: left, center or right (back: a little behind the others).
    The positions the blocking planner gave are kept, only handed out in the order asked for."""
    if not start or len(cast) < 2:
        return
    order = {"left": 0, "center": 1, "back": 1, "right": 2}
    spots = sorted(((c["x"], c["z"], c.get("yaw", 0)) for c in cast), key=lambda p: p[0])   # left to right
    ranked = sorted(cast, key=lambda c: (order.get(start.get(c["id"]), 1), c["x"]))
    for c, (x, z, yaw) in zip(ranked, spots):   # each takes a whole spot: where, and which way it faces
        c["x"], c["z"], c["yaw"] = x, z, yaw
    for c in cast:
        if start.get(c["id"]) == "back":
            c["z"] = round(c["z"] - 0.9, 2)
