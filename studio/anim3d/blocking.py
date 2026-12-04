"""Blocking: where each character comes in from, and how they move while the scene plays.

Film crews call this "blocking". Before, the first speaker always stood on the far left and walked in sideways from
the left, even inside a train where that meant walking through the wall, and nobody moved again after that.

Now:
- the order people stand in is shuffled per scene, so the first speaker is not always on the left;
- each set has its own ways in: a path from the side or from the back outdoors, a door in a room, the door at the
  end of a train coach or the side door of a bus, or walking in from behind the camera;
- sometimes several people walk in one after another, and sometimes someone arrives later, just before they speak;
- while talking, people step towards whoever they talk to when excited or angry, pace when worried, step back when
  scared, and drift to a new spot during long narration;
- whoever says goodbye in the last line walks off.

Everything is picked from the scene's seed, so the same scene always plays the same way.

The runtime (web/studio3d/runtime.js) plays each character's "walk" list: segments {t0, t1, pts, kind}, where pts
are [x, z] points on the floor and kind is "in", "move" or "out". "show" is when they first appear, "hide" when
they have left.
"""
from __future__ import annotations

import math
import random
import re

OFF_SET = 24.0         # how far to the side someone walks off in an open place before they are gone
SPEED = 2.6          # an easy walk, in set units a second (a character is about 2 units tall)
STEP_SPEED = 1.6      # a step or two on the spot
AUTO_REST = 14.0      # seconds a character rests between the steps PeakCut adds itself (never fidgeting; 7 s still
                      # looked like shuffling to and fro in a long talk, 2 December)

AISLE = {"train_interior"}                 # in by the coach door at the far end, down the aisle
BUS = {"bus_interior"}                     # in by the side door at the front of the picture
ROOMS = {"school", "hospital", "kitchen", "bedroom", "office", "cafe", "library", "lab"}   # doors in the side walls
INSIDE = {"cave", "stage", "space_station", "room", "underwater", "space"}   # from the sides or from the camera's side
WATERY = {"river", "lake", "beach", "ghat", "waterfall"}   # nobody walks in out of the water behind
# outdoor sets with soft ground, where the way someone came shows as a footpath
TRAIL = {"village", "farm", "field", "forest_green", "forest_autumn", "jungle", "garden", "temple", "ruins",
         "mountain", "graveyard", "river", "lake", "waterfall", "castle", "palace", "desert", "snow", "haveli"}

BYE = re.compile(r"\bbye\b|goodbye|see you|i must go|let'?s go|alvida|chalta hoon|chalti hoon|phir milenge|अलविदा|टाटा|चलता हूँ|चलती हूँ|चलते हैं|चलो चलें|"
                 r"चलो चलते|फिर मिलेंगे|जाना होगा|जा रहा हूँ|जा रही हूँ", re.I)
# what a bracketed stage direction in a line, like "(पास आकर)" or "(walks in)", asks the character to do
DIR_IN = re.compile(r"अंदर आ|आते हुए|आती हुई|आता हुआ|दौड़ते हुए आ|भागते हुए आ|आ पहुँच|आ जाता|आ जाती|प्रवेश|"
                    r"\benters?\b|walks? in|runs? in|rushes? in|arrives?|comes? in|steps? in", re.I)
DIR_NEAR = re.compile(r"पास आ|पास जा|करीब आ|करीब जा|आगे बढ़|आगे आ|नज़दीक|नजदीक|"
                      r"comes? (?:closer|near|over)|walks? (?:over|up)|approach|steps? forward|moves? closer|goes? to", re.I)
DIR_TOUCH = re.compile(r"सहला|गले लग|कंधे पर हाथ|हाथ पकड़|हाथ मिला|ताली मार|थपथपा|high.?fives?|shakes? hands|\bpats?\b|\bhugs?\b|\bpets?\b|strok|holds? (?:his|her|their) hand", re.I)
DIR_BACK = re.compile(r"पीछे हट|डरकर पीछे|पीछे की ओर|steps? back|backs? away|recoils?|jumps? back", re.I)
DIR_PACE = re.compile(r"टहल|इधर-उधर|इधर उधर|चक्कर लगा|pacing|paces|walks? around|walking around|walks? up and down", re.I)
DIR_OUT = re.compile(r"चला जाता|चली जाती|चले जाते|जाते हुए|बाहर (?:चला|चली|निकल|जा)|भाग जाता|भाग जाती|"
                     r"\bleaves?\b|walks? (?:off|away|out)|exits?|runs? (?:off|away|out)", re.I)


# the script's acting moves (studio/anim3d/acting.py), as the stage-direction words they stand for
ACT_WORDS = {"come_closer": "पास आकर", "walk_to": "पास आकर", "hug": "गले लगते हुए", "touch": "कंधे पर हाथ रखते हुए",
             "step_back": "पीछे हटते हुए", "pace": "टहलते हुए", "walk_out": "चला जाता है", "walk_in": "अंदर आते हुए",
             "high_five": "ताली मारते हुए", "shake_hands": "हाथ मिलाते हुए"}


def directions(text: str) -> str:
    """Only the stage directions of a line: what is in (...), [...] or *...*."""
    return " ".join("".join(m) for m in STAGE.findall(text or ""))


STAGE = re.compile(r"\(([^)]*)\)|\[([^\]]*)\]|\*([^*]+)\*")


EMPH = re.compile(r"!|wow|amazing|वाह|अरे|कमाल|ज़बरदस्त|सच में")
ASK = re.compile(r"\?|क्या |कैसे|क्यों|कौन|कहाँ|कब ")


def _wings(c: dict) -> bool:
    """Wings (a bird, a fairy): they stick out about a body's width to each side (parts.js wingPair)."""
    return any(str(p.get("part") if isinstance(p, dict) else p).startswith("wings") for p in c["design"].get("parts") or [])


def _half(c: dict) -> float:
    """Half the floor space a character takes up, side to side (with room for the arms, and for wings)."""
    s = float(c["design"].get("scale", 1))
    return 0.95 * s + 0.35 + (0.45 * s if _wings(c) else 0.0)


# how round each kind of body is (its radius at scale 1): a critter is a big ball (sph 0.85 in characters.js)
BODY_R = {"critter": 0.85, "animal": 0.55, "robot": 0.5}


def _body(c: dict) -> float:
    """The body itself, as a circle on the floor: what another body must never walk into (4 December: people walked
    through each other in "Gullu and the magic kite", Scene 9). Wings count: the bird's cut through faces."""
    s = float(c["design"].get("scale", 1))
    if c["design"].get("object"):   # a living thing (a kite with a face): about as wide as the thing
        return 0.6 * s
    return BODY_R.get(c["design"].get("type"), 0.36) * s + (0.55 * s if _wings(c) else 0.0)


def _len(pts: list) -> float:
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def _point_on(pts: list, f: float) -> tuple[float, float]:
    """The point a fraction f of the way along a path (as runtime.js pointOn, without its easing)."""
    d = max(0.0, min(1.0, f)) * _len(pts)
    for i in range(len(pts) - 1):
        seg = math.dist(pts[i], pts[i + 1])
        if d <= seg or i == len(pts) - 2:
            k = min(1.0, d / seg) if seg else 1.0
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k)
        d -= seg
    return tuple(pts[-1])


def where_at(c: dict, t: float) -> tuple[float, float] | None:
    """Where c is on the floor at time t, walking or standing (None: not on the set then)."""
    if (c.get("show") is not None and t < c["show"]) or (c.get("hide") is not None and t >= c["hide"]):
        return None
    p = tuple(c.get("home") or (c["x"], c["z"]))
    for w in sorted(c.get("walk") or [], key=lambda w: w["t0"]):
        if t < w["t0"]:
            break
        if t <= w["t1"]:
            return _point_on(w["pts"], (t - w["t0"]) / max(1e-6, w["t1"] - w["t0"]))
        p = tuple(w["pts"][-1])
    return p


def _clash(c: dict, pts: list, t0: float, t1: float, cast: list, things=None, step: float = 0.15):
    """The first moment walking pts from t0 to t1 would put c inside someone (or a thing): (where c would be,
    who or what is in the way, where it is, which leg of the path), or None when the way is clear."""
    me = _body(c)
    n = max(1, int((t1 - t0) / step))
    total = _len(pts) or 1e-6
    for k in range(n + 1):
        f = k / n
        t = t0 + (t1 - t0) * f
        m = _point_on(pts, f)
        for o in cast:
            if o is c:
                continue
            q = where_at(o, t)
            if q is not None and math.dist(m, q) < me + _body(o) + 0.12:
                return m, o, q, _leg(pts, f * total)
        for tx, tz, rx, rz in things or []:
            if abs(m[0] - tx) < rx + me and abs(m[1] - tz) < rz + me and not any(
                    abs(e[0] - tx) < rx + me and abs(e[1] - tz) < rz + me for e in (pts[0], pts[-1])):
                # (a walk from or to a spot already against the thing: not this walk's doing)
                return m, None, (tx, tz, rx, rz), _leg(pts, f * total)
    return None


def _leg(pts: list, d: float) -> int:
    for i in range(len(pts) - 1):
        seg = math.dist(pts[i], pts[i + 1])
        if d <= seg:
            return i
        d -= seg
    return len(pts) - 2


def _round(c: dict, pts: list, t0: float, t1: float, cast: list, things=None, tries: int = 3):
    """A way round whoever (or whatever) stands in the way: a point to the side of them is added to the path, on the
    side the walker is already passing (in front, towards the camera, when it is even). Returns (points, t1) at the
    same pace, or None when there is no clear way within a few tries."""
    speed = _len(pts) / max(0.05, t1 - t0)
    for _ in range(tries):
        hit = _clash(c, pts, t0, t1, cast, things)
        if not hit:
            return pts, t1
        m, o, q, i = hit
        a, b = pts[i], pts[i + 1]
        dx, dz = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dz) or 1e-6
        nx, nz = -dz / L, dx / L   # sideways to the walk
        if o is None:   # a thing: round its corner
            tx, tz, rx, rz = q
            gap = (max(rx, rz) + _body(c)) * 1.45 + 0.1   # (clear of its corners too)
            q = (tx, tz)
        else:
            gap = _body(c) + _body(o) + 0.3
        side = (m[0] - q[0]) * nx + (m[1] - q[1]) * nz
        s = (1 if side > 0 else -1) if abs(side) > 0.05 else (1 if nz > 0 else -1)
        wp = [round(q[0] + nx * s * gap, 2), round(q[1] + nz * s * gap, 2)]
        if math.dist(wp, b) < 0.3 or math.dist(wp, a) < 0.3:
            return None
        rest = pts[i + 1:]
        while len(rest) > 1 and math.dist(rest[0], q) < gap * 0.95:   # (a corner of the old way that is still in it)
            rest = rest[1:]
        pts = pts[:i + 1] + [wp] + rest
        t1 = t0 + _len(pts) / speed
    return None if _clash(c, pts, t0, t1, cast, things) else (pts, t1)


EDGE_Z = {"station": -2.1}   # where the floor the characters stand on ends behind them (the platform's edge)


def setting(preset: str) -> str:
    if preset in AISLE:
        return "aisle"
    if preset in BUS:
        return "bus"
    if preset in ROOMS:
        return "room"
    if preset in INSIDE:
        return "inside"
    return "outdoor"


# how the cast stands in a scene (plan 21 part 1, depth staging): picked per scene, never the same twice in a row
LAYOUTS = ["row", "two_planes", "triangle", "diagonal", "near_far", "semicircle"]


def layout_for(cast: list[dict], preset: str, turn: int, before: str | None = None) -> str:
    """The scene's layout: the next one in turn that fits the cast and the place (a coach keeps its line; three people
    make a triangle, a semicircle needs three; one person stands alone), never the one the scene before had."""
    n = len(cast)
    if n <= 1 or setting(preset) in ("aisle", "bus"):
        return "row"
    fits = {"row": True, "two_planes": n >= 2, "triangle": n >= 3, "diagonal": 2 <= n <= 4,
            "near_far": n >= 2, "semicircle": n >= 3}
    for k in range(len(LAYOUTS)):
        lay = LAYOUTS[(turn + k) % len(LAYOUTS)]
        if fits[lay] and lay != before:
            return lay
    return "row"


def _depth_range(preset: str) -> tuple[float, float]:
    """How far back and forward people may stand: in a room, inside its floor (the back wall and the counters behind)."""
    if setting(preset) == "room":
        return -2.5, 1.6
    if preset in EDGE_Z:
        return EDGE_Z[preset] + 0.4, 1.8
    return -4.0, 2.2


def arrange(cast: list[dict], preset: str, seed: int, layout: str | None = None, lead: str | None = None) -> None:
    """Where everyone stands. layout (LAYOUTS): "row" a gently curved line (and None: the same, as before);
    "two_planes" whoever speaks most in front, the listeners behind; "triangle" one in front, two behind either side;
    "diagonal" a line going back into the place; "near_far" one close to the camera at the edge, the others further
    back; "semicircle" round a middle. lead: who speaks most (in front)."""
    if layout and layout != "row" and len(cast) >= 2 and setting(preset) not in ("aisle", "bus"):
        _arrange_depth(cast, preset, seed, layout, lead)
        return
    rng = random.Random(seed * 7 + 3)
    order = cast[:]
    rng.shuffle(order)
    narrow = setting(preset) in ("aisle", "bus")
    gap = 0.82 if narrow else 1.0
    widths = [(2 * _half(c)) * gap for c in order]
    x = -sum(widths) / 2
    n = len(order)
    for i, c in enumerate(order):
        c["x"] = round(x + widths[i] / 2, 3)
        x += widths[i]
        c["z"] = round(-0.25 * abs(i - (n - 1) / 2) + (rng.uniform(-0.2, 0.2) if n > 1 else 0), 3)
        if narrow and n >= 3 and i % 2:   # in a coach, every other one stands half a step back
            c["z"] = round(c["z"] - 0.7, 3)
    for c in cast:   # face the middle, cheated towards the camera like TV cartoons do
        c["yaw"] = 0.0 if n == 1 else (0.75 if c["x"] < -0.2 else (-0.75 if c["x"] > 0.2 else 0.0))


def clear_of(cast: list[dict], things: list) -> None:
    """Moves anyone whose spot is inside a thing ((x, z, half along x, half along z)) to the nearest clear spot beside
    it: in front, behind or to either side, whichever is nearest and clear of the others."""
    def inside(x, z, c):
        b = _body(c) + 0.1
        return any(abs(x - tx) < rx + b and abs(z - tz) < rz + b for tx, tz, rx, rz in things)

    def free(x, z, c):
        return not inside(x, z, c) and all(math.dist((x, z), (o["x"], o["z"])) >= (_half(c) + _half(o)) * 0.85
                                           for o in cast if o is not c)
    for c in cast:
        if not inside(c["x"], c["z"], c):
            continue
        best = None
        for r in (0.4, 0.8, 1.2, 1.7, 2.3, 3.0, 3.8, 4.6, 5.5):
            for dx, dz in ((0, 1), (1, 0), (-1, 0), (0, -1), (0.7, 0.7), (-0.7, 0.7)):
                x, z = max(-6.5, min(6.5, c["x"] + dx * r)), max(-4.0, min(2.4, c["z"] + dz * r))
                if free(x, z, c):
                    best = (x, z)
                    break
            if best:
                break
        if best:
            c["x"], c["z"] = round(best[0], 3), round(best[1], 3)


def _arrange_depth(cast: list[dict], preset: str, seed: int, layout: str, lead: str | None) -> None:
    """The layouts with depth (plan 21 part 1). Then the rules that keep everyone seen: whoever stands further back is
    moved aside until nobody nearer the camera hides them (their sideways gap grows with the depth gap), and nobody
    stands outside the place's floor."""
    rng = random.Random(seed * 7 + 3)
    zmin, zmax = _depth_range(preset)
    first = next((c for c in cast if c["id"] == lead), None) or cast[0]
    rest = [c for c in cast if c is not first]
    rng.shuffle(rest)
    rest.sort(key=lambda c: _body(c))   # (the small ones nearer the front of the back group)

    def row(group, z, gap=1.0, x0=0.0):
        widths = [2 * _half(c) * gap for c in group]
        x = x0 - sum(widths) / 2
        for c, w in zip(group, widths):
            c["x"], c["z"] = x + w / 2, z
            x += w

    side = rng.choice([-1, 1])

    def gaps(group):
        """The open places between (and beside) the people of a row behind: where someone in front hides nobody."""
        xs = sorted(c["x"] for c in group)
        return [(a + b) / 2 for a, b in zip(xs, xs[1:])] or [xs[0] + 1.6, xs[0] - 1.6]

    if layout == "two_planes":   # the speaker in front, a little off the middle; the listeners 1.5-3 m behind
        back = rest if len(cast) < 5 else rest[:-1]
        row(back, -1.9 - rng.uniform(0, 0.6), 1.25)
        g = sorted(gaps(back), key=lambda x: abs(x - side * 1.0))
        first["x"], first["z"] = g[0], 0.7
        if len(cast) >= 5:   # a second one in front, in another gap
            rest[-1]["x"], rest[-1]["z"] = (g[1] if len(g) > 1 else g[0] - side * 2.4), 0.4
    elif layout == "triangle":   # one in front in the middle, the others behind on either side
        row(rest, -1.4, 1.2)
        first["x"], first["z"] = min(gaps(rest), key=abs), 0.8
    elif layout == "diagonal":   # a line going back into the place, from the front at one side
        order = [first] + rest
        x = side * 2.4
        for k, c in enumerate(order):
            c["x"], c["z"] = x, 1.0 - k * 1.3
            if k + 1 < len(order):
                x -= side * (_half(c) + _half(order[k + 1])) * 0.85
    elif layout == "near_far":   # the speaker close to the camera at the edge, the others in the middle distance
        # (two people talk to each other: about 3 m apart, not 5, so they look at each other, not past the edge)
        if len(rest) == 1:
            row(rest, -0.7, 1.0, x0=-side * 0.5)
            first["x"], first["z"] = side * 1.7, 1.5
        else:
            row(rest, -1.4, 1.0, x0=-side * 0.7)
            first["x"], first["z"] = side * 2.6, 1.8
    elif layout == "semicircle":   # round a middle, open towards the camera
        order = rest[: len(rest) // 2] + [first] + rest[len(rest) // 2:]
        n = len(order)
        r = max(2.3, sum(2 * _half(c) for c in order) / math.pi * 1.05)
        for k, c in enumerate(order):
            a = math.radians(-75 + 150 * k / max(1, n - 1))
            c["x"], c["z"] = r * math.sin(a), 0.6 - r * math.cos(a) * 0.8
    for c in cast:   # inside the floor, and inside the set's width
        c["z"] = max(zmin, min(zmax, c["z"]))
        c["x"] = max(-6.5, min(6.5, c["x"]))
    # nobody hidden: anyone further back stands clear, sideways, of everyone in front of them
    for _ in range(6):
        moved = False
        for a in sorted(cast, key=lambda c: c["z"]):   # from the back
            for b in cast:
                if b is a or b["z"] <= a["z"] + 0.3:
                    continue
                need = _body(a) + _body(b) + 0.35 + 0.12 * (b["z"] - a["z"])
                dx = a["x"] - b["x"]
                if abs(dx) < need:
                    s = (1 if dx >= 0 else -1) if abs(dx) > 0.05 else (1 if a["x"] < 0 else -1)
                    if abs(b["x"] + s * need) > 6.5:
                        s = -s
                    a["x"] = b["x"] + s * need
                    moved = True
        # and nobody inside anybody
        for i, a in enumerate(cast):
            for b in cast[i + 1:]:
                d = math.dist((a["x"], a["z"]), (b["x"], b["z"]))
                need = _half(a) + _half(b)
                if d < need * 0.9:
                    push = (need * 0.9 - d) / 2 + 0.01
                    s = 1 if a["x"] >= b["x"] else -1
                    a["x"] += s * push
                    b["x"] -= s * push
                    moved = True
        if not moved:
            break
    mx = sum(c["x"] for c in cast) / len(cast)
    for c in cast:
        c["x"] = round(max(-6.5, min(6.5, c["x"])), 3)
        c["z"] = round(c["z"], 3)
        # face the middle of the group (cheated towards the camera); in a semicircle, the middle of the circle
        dx = mx - c["x"]
        c["yaw"] = 0.0 if abs(dx) < 0.3 else max(-0.9, min(0.9, math.atan2(dx, 2.5 + max(0.0, c["z"]))))


def _routes(c: dict, cast: list[dict], kind: str, preset: str) -> list[tuple[str, list, int]]:
    """The ways this character could walk in to its spot: (name, points from start to spot, weight)."""
    x, z = c["x"], c["z"]
    xs = sorted(o["x"] for o in cast)
    left, right = x <= xs[0] + 1e-6, x >= xs[-1] - 1e-6
    near = -1 if x <= 0 else 1
    front = [(round(x * 1.25 + near * 0.6, 2), 10.5), (x, round(z + 1.4, 2)), (x, z)]
    out: list[tuple[str, list, int]] = []
    if kind == "aisle":
        out.append(("coach door", [(0.0, -9.7), (round(x * 0.3, 2), -3.2), (x, z)], 4))
        out.append(("front", front, 1))
    elif kind == "bus":
        out.append(("bus door", [(5.0, 2.0), (round(x * 0.5 + 1.2, 2), 1.5), (x, z)], 4))
        out.append(("front", front, 1))
    elif kind == "room":
        for s in (-1, 1):
            if (s < 0 and left) or (s > 0 and right) or s == near:
                out.append(("door " + ("left" if s < 0 else "right"), [(s * 10.3, 3.3), (x, 2.0), (x, z)], 3 if s == near else 1))
        out.append(("front", front, 1))
    else:
        for s, edge in ((-1, left), (1, right)):
            if edge:
                out.append(("side " + ("left" if s < 0 else "right"), [(s * 12.0, round(z + 0.8, 2)), (x, z)], 3))
                if kind == "outdoor" and preset not in WATERY and preset not in EDGE_Z:   # (not behind a platform's edge)
                    out.append(("path behind " + ("left" if s < 0 else "right"), [(s * 12.5, -4.2), (x, -2.4), (x, z)], 2))
        if kind == "outdoor" and preset not in WATERY and preset not in EDGE_Z and not (left or right):
            out.append(("path behind", [(near * 12.5, -4.2), (x, -2.4), (x, z)], 3))
        out.append(("front", front, 1))
    return out


def _walk_in(c: dict, route: list, t_end: float | None, t0: float | None) -> dict:
    """A walk along the route that starts at t0, or ends at t_end."""
    d = min(5.5, max(1.0, _len(route) / SPEED))
    if t0 is None:
        t0 = max(0.0, t_end - d)
    return {"t0": round(t0, 2), "t1": round(t0 + d, 2), "pts": [[round(p[0], 2), round(p[1], 2)] for p in route], "kind": "in"}


# how a scene opens (plan 20 part C): chosen per scene so that two scenes in a row never open alike
STAGINGS = ["busy", "back", "side", "together", "reveal"]


def plan(cast: list[dict], lines: list[dict], total: float, world: dict, seed: int, idx: int,
         staging: str | None = None, things: list | None = None) -> list[list]:
    """Fill each cast member's "walk", "show" and "hide". Returns the footpaths to draw on the ground.
    staging: how the scene opens — "busy" (already there, busy), "back" (arriving from the back of the place towards
    the camera), "side" (from the side), "together" (the group arrives together), "reveal" (already there, the camera
    reveals them); None: the earlier behaviour.
    things: the things standing in the place, (x, z, half along x, half along z): nobody walks into one."""
    preset = str(world.get("preset") or "")
    kind = setting(preset)
    rng = random.Random(seed * 13 + 5)
    by_id = {c["id"]: c for c in cast}
    for c in cast:
        c["walk"], c["show"], c["hide"] = [], None, None
        c["home"] = [c["x"], c["z"]]
    trails: list[list] = []
    first_line = {}
    for l in lines:
        if l["who"] and l["who"] not in first_line:
            first_line[l["who"]] = l["s"]

    def walk_in(c, t_end=None, t0=None):
        if c.get("enter_from"):   # in through a door or gate (director._with_things_moves)
            dx, dz = c["enter_from"]
            seg = _walk_in(c, [(dx, dz - 0.8), (dx, dz + 0.6), (c["x"], c["z"])], t_end, t0)
            c["walk"].append(seg)
            c["show"] = seg["t0"]
            c["route"] = "door"
            return
        routes = _routes(c, cast, kind, preset)
        name, route, _ = rng.choices(routes, weights=[r[2] for r in routes])[0]
        seg = _walk_in(c, route, t_end, t0)
        c["walk"].append(seg)
        c["show"] = seg["t0"]
        c["route"] = name
        if preset in TRAIL and not name.startswith("front"):
            sx, sz = route[0]
            trails.append([[round(sx * 2.2, 2), round(sz if abs(sx) < 1 else sz * 1.3, 2)]] + seg["pts"])

    # stage directions per line, and who has a line later on (they must not walk off before it)
    dirs = [directions(l["text"]) for l in lines]
    last_line = {}
    for l in lines:
        if l["who"]:
            last_line[l["who"]] = l["s"]
    # 0. the script says someone comes in ("(अंदर आते हुए)", "(पास आकर)" on their first line): they walk in then
    arrivals: dict[str, float] = {}
    for l, d in zip(lines, dirs):
        w = l["who"]
        if w in by_id and l["s"] == first_line.get(w) and len(cast) > 1 and (DIR_IN.search(d) or (DIR_NEAR.search(d) and l["s"] >= 3)):
            arrivals[w] = l["s"]
    for l in lines:   # the script's own acting (studio/anim3d/acting.py): "walk_in" at a word
        for m in l.get("moves") or []:
            if m.get("act") == "walk_in" and m.get("who") in by_id and len(cast) > 1 and m["who"] not in arrivals:
                arrivals[m["who"]] = max(1.0, float(m.get("t", l["s"])))

    # everyone due to arrive later and the scene opening on narration: nobody would be seen for seconds (a still,
    # empty place while the narrator speaks), so the first of them walks in from the start, during the narration
    opener = None
    if arrivals and len(arrivals) >= len(cast):
        first = min(arrivals, key=arrivals.get)
        if arrivals[first] > 2.0 and not by_id[first].get("enter_from"):
            opener = first
            arrivals.pop(first)

    # 1. walking in at the start: the first scene of an episode, and about a third of the others
    first_talker = next((l["who"] for l in lines if l["who"]), cast[0]["id"])
    walkers: list[str] = []
    if opener:   # (the script asked them to walk in: that wins over a "busy" or "reveal" opening)
        walkers.append(opener)
        walk_in(by_id[opener], t0=0.3)
    arriving = staging in ("back", "side", "together")
    if staging and not opener and arriving:   # the scene opens with people arriving, the way this scene's staging says
        # (not someone the script moves early on: the script's own moves come first)
        moved_early = {x for l in lines for m in l.get("moves") or [] if float(m.get("t", l["s"])) < 6.0
                       for x in (m.get("who"), m.get("near"))}   # (and whoever they go to: already there)
        pool = [c["id"] for c in cast if c["id"] not in arrivals and c["id"] not in moved_early and not c.get("stays")]
        if first_talker in pool:
            pool.remove(first_talker)
            pool.insert(0, first_talker)
        k = len(pool) if staging == "together" else max(1, min(len(pool), rng.choice([1, 1, 2])))
        side = rng.choice([-1, 1])
        together_t = 0.0
        if staging == "together":   # the one going furthest in first
            pool[:k] = sorted(pool[:k], key=lambda cid: -abs(side * 12.0 - by_id[cid]["x"]))
        for j, cid in enumerate(pool[:k]):
            c = by_id[cid]
            if c.get("enter_from"):
                walk_in(c, t0=round(j * 0.5, 2))
            elif staging == "back" and kind not in ("aisle", "bus", "room"):   # from deep in the place, towards the camera
                # (not in a room or a coach: its back is a wall; they come in by its doors instead)
                route = [(round(c["x"] * 0.4 + rng.uniform(-1.5, 1.5), 2), -9.5), (round(c["x"] * 0.8, 2), -3.0), (c["x"], c["z"])]
                seg = _walk_in(c, route, None, round(j * rng.uniform(0.4, 0.8), 2))
                c["walk"].append(seg); c["show"] = seg["t0"]; c["route"] = "from the back"
            elif staging == "together" and kind not in ("aisle", "bus", "room"):   # all from the same side, one after another
                # whoever goes furthest leads, so nobody walks through someone who has already stopped, and each
                # follows a body's length behind the one before (4 December: all four started at one point)
                route = [(side * 12.0, round(c["z"] + 0.8, 2)), (c["x"], c["z"])]
                seg = _walk_in(c, route, None, together_t)
                c["walk"].append(seg); c["show"] = seg["t0"]; c["route"] = "together"
                together_t = round(together_t + (2 * _body(c) + 0.9) / SPEED, 2)
            else:
                walk_in(c, t0=round(j * rng.uniform(0.5, 0.9), 2))
            walkers.append(cid)
    if not staging and not opener and (idx == 1 or seed % 3 == 0):
        k = 1 if len(cast) == 1 else rng.choices([1, 2, len(cast)], weights=[5, 3, 2])[0]
        pool = [c["id"] for c in cast if c["id"] not in arrivals]
        rng.shuffle(pool)
        if first_talker in pool and rng.random() < 0.7:   # mostly the one who speaks first, but not always
            pool.remove(first_talker)
            pool.insert(0, first_talker)
        walkers = pool[:min(k, len(pool))]
        for j, cid in enumerate(walkers):
            walk_in(by_id[cid], t0=round(j * rng.uniform(0.5, 0.9), 2))

    # 2. arriving later: whoever the script brings in, or now and then someone just before their first line
    for cid, at in arrivals.items():
        if by_id[cid].get("enter_from"):   # through a door: it opens at the word, then they step through
            walk_in(by_id[cid], t0=at + 0.6)
            continue
        walk_in(by_id[cid], t_end=at + 0.8)   # still walking up as they start to speak
    if len(cast) > 1 and not arrivals:
        early = {x for l in lines for m in l.get("moves") or [] if float(m.get("t", l["s"])) < 6.0
                 for x in (m.get("who"), m.get("near"))}   # (the script moves them, or to them, early on: they are there)
        late = [c for c in cast if c["id"] not in walkers and c["id"] not in early
                and first_line.get(c["id"], 0) >= max(5.0, total * 0.3)]
        if late and rng.random() < 0.45:
            c = rng.choice(late)
            walk_in(c, t_end=first_line[c["id"]] - 0.3)
    # too early to count as arriving: walk-ins from the start. They all move earlier together, keeping their gaps
    # (each set to 0 put everyone at one starting point, walking through each other; 4 December)
    early = [c for c in cast if c["walk"] and c["show"] is not None and 0 <= c["show"] < 1.0]
    shift = min((c["show"] for c in early), default=0.0)
    for c in early:
        if shift > 0:
            c["walk"][0]["t0"] = c["show"] = round(c["show"] - shift, 2)
            c["walk"][0]["t1"] = round(c["walk"][0]["t1"] - shift, 2)

    # nobody walks in through someone: a walk-in that would goes round them, or waits a moment
    for c in sorted((c for c in cast if c["walk"] and c["walk"][0]["kind"] == "in"), key=lambda c: c["walk"][0]["t0"]):
        seg = c["walk"][0]
        if not _clash(c, seg["pts"], seg["t0"], seg["t1"], cast, things):
            continue
        for wait in (0.0, 0.5, 1.0, 1.5, 2.0, 3.0):   # round them now, or straight a moment later, or round then
            a, b = seg["t0"] + wait, seg["t1"] + wait
            way = (seg["pts"], b) if wait and not _clash(c, seg["pts"], a, b, cast, things) else \
                _round(c, seg["pts"], a, b, cast, things, tries=5)
            if way:
                seg["pts"], seg["t0"], seg["t1"] = way[0], round(a, 2), round(way[1], 2)
                c["show"] = seg["t0"]
                break

    def present(cid, t):
        """Standing on the set at time t (walked all the way in, and not gone)."""
        c = by_id[cid]
        w = c["walk"]
        arrived = not (w and w[0]["kind"] == "in") or t >= w[0]["t1"]
        return arrived and (c["hide"] is None or t < c["hide"])

    def busy(c, t0, t1):
        return any(not (t1 <= w["t0"] - 0.1 or t0 >= w["t1"] + 0.1) for w in c["walk"])

    def spot(c, t):
        """Where c stands at time t, after the walks that have ended by then."""
        done = [w for w in c["walk"] if w["t1"] <= t + 1e-6]
        return list(max(done, key=lambda w: w["t1"])["pts"][-1]) if done else list(c["home"])

    def later(c, t):
        """Any walk of c after time t (a move that stays put must not jump over it)."""
        return any(w["t0"] >= t for w in c["walk"])

    def free_spot(c, x, z, t):
        """Not standing in anyone else (where they stand then, and where they will stand), nor inside a thing."""
        body = 0.45 * float(c["design"].get("scale", 1))
        if any(abs(x - tx) < rx + body and abs(z - tz) < rz + body for tx, tz, rx, rz in things or []):
            return False
        return all(math.dist((x, z), p) >= (_half(c) + _half(o)) * 0.9   # (0.74 let bodies overlap; 2 December)
                   for o in cast if o is not c for p in (spot(o, t), spot(o, t + 4)))

    moved = [0.0]
    last_auto: dict = {}   # who -> when their last automatic step ended

    def go(c, t0, to, back_at=None, speed=STEP_SPEED, auto=False, flinch=False):
        """Walk to `to` at t0; come back at back_at (or stay there).
        auto: a step PeakCut adds itself (a feeling, a flinch, keeping the picture alive), not one the script asks for.
        Such a step waits AUTO_REST seconds after the character's last one, and stays where it arrives (a quick hop
        out and straight back, over and over, looked restless and jerky; 2 December); a flinch still steps back, after
        a real pause."""
        if auto:
            if t0 - last_auto.get(c["id"], -99.0) < AUTO_REST:
                return False
            if back_at is not None and (back_at - t0 < 3.0 or not flinch):
                back_at = None   # it stays where it arrived: a step in and back again, over and over, read as
                # shuffling left and right; only a flinch steps back (after a real pause)
        a = spot(c, t0)
        to = (max(-6.5, min(6.5, to[0])), max(-3.0, min(2.5, to[1])))
        if preset in EDGE_Z:   # a place whose floor ends behind them (a station platform): not past its edge
            to = (to[0], max(EDGE_Z[preset], to[1]))
        if kind in ("aisle", "bus"):   # stay between the seats
            to = (max(-4.2, min(4.2, to[0])), max(-1.6, min(1.4, to[1])))
        d = math.dist(a, to)
        if d < (0.6 if auto else 0.25) or not free_spot(c, *to, t0):   # (an automatic half-metre shuffle looked restless)
            return False
        dur = max(0.9 if auto else 0.45, d / speed)   # (an automatic step is never a lurch)
        t1 = t0 + dur
        if back_at is not None:   # a step to say something is held a few seconds at most, then back
            back_at = min(back_at, t1 + 3.5)
        end = t1 if back_at is None else max(back_at, t1 + 0.4) + dur
        if end > total - 0.1 or busy(c, t0, end) or not present(c["id"], t0) or (back_at is None and later(c, t0)):
            return False
        # the way there (and back) must be clear of everyone, standing or walking, and of the set's things: a step
        # PeakCut adds itself is simply not taken; one the script asks for goes round (4 December: people walked
        # through each other, because only the spot they stopped on was checked)
        pts = [[round(a[0], 2), round(a[1], 2)], [round(to[0], 2), round(to[1], 2)]]
        if _clash(c, pts, t0, t1, cast, things):
            way = None if auto else _round(c, pts, t0, t1, cast, things)
            if not way:
                return False
            pts, t1 = way[0], round(way[1], 2)
            end = t1 if back_at is None else max(back_at, t1 + 0.4) + (t1 - t0)
            if end > total - 0.1 or busy(c, t0, end):
                return False
        # and where they stop stays clear of everyone's later walks while they stand there (a step at 1 s put the bird
        # where Dadi walked in at 25 s; 4 December)
        stay_to = back_at if back_at is not None else min([w["t0"] for w in c["walk"] if w["t0"] >= t1] + [total])
        if stay_to > t1 + 0.2 and _clash(c, [pts[-1], pts[-1]], t1, stay_to, cast, None, step=0.3):
            return False
        if back_at is not None:
            b0 = max(back_at, t1 + 0.4)
            if _clash(c, pts[::-1], b0, b0 + (t1 - t0), cast, things):
                if auto and not flinch:
                    return False
                back_at = None   # (stays where it got to: going back would walk through someone)
                if later(c, t0):
                    return False
        c["walk"].append({"t0": round(t0, 2), "t1": round(t1, 2), "pts": pts, "kind": "move"})
        if back_at is not None:
            b0 = max(back_at, t1 + 0.4)
            c["walk"].append({"t0": round(b0, 2), "t1": round(b0 + (t1 - t0), 2), "pts": pts[::-1], "kind": "move"})
        c["walk"].sort(key=lambda w: w["t0"])
        moved[0] = max(moved[0], end)
        if auto:
            last_auto[c["id"]] = end
        return True

    def leave(c, t0):
        """Walk off the set the way people come in here, and are gone."""
        if busy(c, t0, total) or total - t0 < 0.8 or not present(c["id"], t0) or later(c, t0):
            return False
        h = spot(c, t0)
        s = -1 if h[0] <= 0 else 1
        if c.get("exit_to"):   # out through a door or gate: through it, and gone behind it
            dx, dz = c["exit_to"]
            pts = [h, [dx, round(dz + 0.6, 2)], [dx, round(dz - 0.9, 2)]]
            d = _len(pts) / SPEED
            c["walk"].append({"t0": round(t0, 2), "t1": round(t0 + d, 2), "pts": [[round(p[0], 2), round(p[1], 2)] for p in pts], "kind": "out"})
            c["hide"] = round(t0 + d, 2)
            return True
        if kind == "aisle":
            pts = [h, [round(h[0] * 0.3, 2), -3.2], [0.0, -9.9]]
        elif kind == "bus":
            pts = [h, [round(h[0] * 0.5 + 1.2, 2), 1.5], [5.2, 2.0]]
        elif kind == "room":
            pts = [h, [h[0], 2.0], [s * 10.6, 3.3]]
        else:   # on and on past the edge of the set: gone at 12.5 they were still in a wide shot and simply
            pts = [h, [s * OFF_SET, round(h[1] + 0.8, 2)]]   # vanished (3 December); this far they are long out of it
        d = _len(pts) / SPEED
        c["walk"].append({"t0": round(t0, 2), "t1": round(t0 + d, 2), "pts": [[round(p[0], 2), round(p[1], 2)] for p in pts], "kind": "out"})
        c["hide"] = round(t0 + d, 2)
        return True

    def named(d, me):
        """Someone the stage direction names: "(सोनू के कंधे पर हाथ रखते हुए)"."""
        low = d.lower()
        return next((o for o in cast if o is not me and o["name"].lower() in low), None)

    xs = [c["x"] for c in cast]

    def toward_of(c, o, t):
        return 1 if spot(o, t)[0] > spot(c, t)[0] else -1

    # 3. what the stage directions and the script's acting say, first, so nothing else gets in their way.
    # An order: (line index, who moves, the direction's words, who it is towards, when, may leave now)
    orders = []
    spots = []   # (who, when, where to, how fast): walking to a thing
    for i, l in enumerate(lines):
        who, d = l["who"], dirs[i]
        if d:
            if who not in by_id:
                c = named(d, None)
                if c and present(c["id"], l["s"]):
                    orders.append((i, c, d, named(d, c), l["s"], last_line.get(c["id"], -1) <= l["s"]))
            elif not (who in arrivals and l["s"] == arrivals[who]):
                orders.append((i, by_id[who], d, named(d, by_id[who]), l["s"], last_line.get(who) == l["s"]))
        for m in l.get("moves") or []:   # explicit acting from the script: any character, at its word
            c = by_id.get(m.get("who"))
            if c and m.get("act") == "to_point" and m.get("to"):   # to where a thing stands (director._with_things_moves)
                spots.append((c, float(m.get("t", l["s"])), tuple(m["to"]), m.get("speed") or STEP_SPEED))
                continue
            words = ACT_WORDS.get(m.get("act"))
            if c and words and present(c["id"], float(m.get("t", l["s"]))):
                t = float(m.get("t", l["s"]))
                orders.append((i, c, words, by_id.get(m.get("near")), t, last_line.get(c["id"], -1) <= t))
    directed: set[int] = set()
    for i, c, d, named_near, t, may_leave in sorted(orders, key=lambda o: o[4]):
        l = lines[i]
        who = c["id"]
        dur = max(0.5, l["e"] - t)
        others = [o for o in cast if o is not c and present(o["id"], t)]
        near = named_near or (min(others, key=lambda o: math.dist(spot(o, t), spot(c, t))) if others else None)
        if near and not present(near["id"], t):
            near = None
        here = spot(c, t)
        ok = False
        if DIR_OUT.search(d) and may_leave and len(cast) > 1:
            ok = leave(c, t + 0.3)
        elif DIR_TOUCH.search(d) and near:   # petting, a hug, a hand on the shoulder: right up to them
            tw, there = toward_of(c, near, t), spot(near, t)
            gap = (_half(c) + _half(near)) * 0.92
            to = (there[0] - tw * gap, there[1] + 0.25)
            ok = any(go(c, t + 0.1, (here[0] + (to[0] - here[0]) * f, here[1] + (to[1] - here[1]) * f), back_at=l["e"] + 0.2)
                     for f in (1, 0.6, 0.35))   # as close as there is room for
        elif DIR_NEAR.search(d) and near:   # comes closer, and stays closer
            tw, there = toward_of(c, near, t), spot(near, t)
            tx = there[0] - tw * (_half(c) + _half(near)) * 0.85
            if (tx - here[0]) * tw < 0.4:
                tx = here[0] + tw * 0.5
            ok = any(go(c, t + 0.1, (here[0] + (tx - here[0]) * f, here[1] + 0.3)) for f in (1, 0.6, 0.35))
        elif DIR_BACK.search(d):
            away = -toward_of(c, near, t) if near else 0
            ok = go(c, t + 0.1, (here[0] + away * 0.8, here[1] - 0.6), back_at=l["e"] + 0.6, speed=2.2)
        elif DIR_PACE.search(d) and dur > 2.4:
            out = -1 if c["x"] <= min(xs) + 1e-6 else 1
            ok = go(c, t + 0.2, (here[0] + out * 1.1, here[1] + 0.8), back_at=t + min(dur - 1.0, 3.0), speed=1.2)
        if ok:
            directed.add(i)

    for c, t, to, speed in sorted(spots, key=lambda o: o[1]):   # walk over to the thing, and stay there
        if present(c["id"], t):
            go(c, t + 0.1, to, speed=speed) or go(c, t + 0.1, (spot(c, t)[0] + (to[0] - spot(c, t)[0]) * 0.6, to[1]), speed=speed)

    # 3. between planes (plan 21 part 1): someone standing at the back with a real line to say (2.5 s or more) steps
    # forward a little just before it, and back after; at most once in 10 s each
    stepped: dict = {}
    for i, l in enumerate(lines):
        c = by_id.get(l["who"])
        if not c or i in directed or l["e"] - l["s"] < 2.5 or l["s"] - stepped.get(c["id"], -99.0) < 10.0:
            continue
        here = spot(c, l["s"])
        front = max((spot(o, l["s"])[1] for o in cast if o is not c and present(o["id"], l["s"])), default=here[1])
        fw = min(1.2, front - here[1] - 0.2)
        out = -1 if here[0] < 0 else 1
        if front - here[1] >= 1.0 and any(go(c, max(0.0, l["s"] - 0.6), (here[0] + dx, here[1] + fw * k), back_at=l["e"] + 0.3)
                                          for k, dx in ((1, 0), (0.75, out * 0.5), (0.75, -out * 0.5), (0.6, out * 0.9))):
            stepped[c["id"]] = l["s"]
            directed.add(i)

    # 3a. then what the feeling of a line suggests, while talking and while listening
    for i, l in enumerate(lines):
        who, emo, text = l["who"], l["emotion"], l["text"]
        dur = l["e"] - l["s"]
        t = l["s"]
        if who in by_id and i not in directed:
            c = by_id[who]
            others = [o for o in cast if o is not c and present(o["id"], t)]
            near = min(others, key=lambda o: math.dist(spot(o, t), spot(c, t))) if others else None
            tw = toward_of(c, near, t) if near else None
            here = spot(c, t)
            r = rng.random()
            if tw and (emo in ("angry", "excited", "happy") and EMPH.search(text)) and r < 0.6:
                go(c, t + 0.1, (here[0] + tw * 0.6, here[1] + 0.35), back_at=l["e"] + 0.3, auto=True)
            elif tw and ASK.search(text) and r < 0.4:
                go(c, t + 0.2, (here[0] + tw * 0.45, here[1] + 0.25), back_at=l["e"] + 0.2, auto=True)
            elif emo in ("worried", "sad", "thinking", "mysterious", "confused") and dur > 3.2 and r < 0.55:
                out = -1 if c["x"] <= min(xs) + 1e-6 else (1 if c["x"] >= max(xs) - 1e-6 else 0)
                go(c, t + 0.3, (here[0] + out * 0.9, here[1] + (0.9 if out == 0 else 0.5)), back_at=t + min(dur - 1.2, 2.6), speed=1.3, auto=True)
            elif dur > 2.0 and r < 0.35:   # a step in to say it, then back
                go(c, t + 0.2, (here[0] + (tw or 0) * 0.3, here[1] + 0.5), back_at=l["e"], auto=True)
        if who in by_id and emo in ("scared", "surprised"):   # the others flinch back a little
            c = by_id[who]
            for o in cast:
                if o is not c and present(o["id"], t) and rng.random() < 0.45:
                    away = toward_of(c, o, t)
                    h = spot(o, t)
                    go(o, t + 0.35, (h[0] + away * 0.4, h[1] - 0.35), back_at=max(t + 3.5, min(l["e"] + 0.4, t + 4.5)), speed=2.2, auto=True,
                       flinch=True)
        # the narrator talks, or nobody has moved for a while: someone shifts to a new spot, so the picture lives
        if (not who and dur > 3.0 and rng.random() < 0.5) or t - moved[0] > 12:
            pool = [o for o in cast if o["id"] != who and present(o["id"], t + 0.4)]
            rng.shuffle(pool)
            for c in pool:
                h = spot(c, t + 0.4)
                dx, dz = rng.choice([(-0.8, 0.3), (0.8, 0.3), (0, 0.7), (-0.6, -0.5), (0.6, -0.5), (-1.1, 0), (1.1, 0)])
                if go(c, t + 0.4, (h[0] + dx, h[1] + dz), speed=1.4, auto=True):
                    break
            else:
                moved[0] = max(moved[0], t)   # nobody could: try again a while later

    # 3b. nobody at all has moved for more than ten seconds: someone shifts their weight to a new spot
    def last_move_before(t):
        ends = [w["t1"] for c in cast for w in c["walk"] if w["t1"] <= t]
        return max(ends) if ends else 0.0

    t = 10.0
    tries = 0
    while t < total - 3 and tries < 40:
        tries += 1
        quiet_since = last_move_before(t)
        if any(w["t0"] <= t <= w["t1"] for c in cast for w in c["walk"]):
            t += 1.0
            continue
        if t - quiet_since >= 10:
            at = t - rng.uniform(0, 3)
            pool = [o for o in cast if present(o["id"], at) and not busy(o, at, at + 2)]
            rng.shuffle(pool)
            for c in pool:
                h = spot(c, at)
                dx, dz = rng.choice([(-0.8, 0.3), (0.8, 0.3), (0, 0.7), (-0.6, -0.5), (0.6, -0.5), (-1.1, 0), (1.1, 0)])
                if go(c, at, (h[0] + dx, h[1] + dz), back_at=at + rng.uniform(4, 8), speed=1.4, auto=True) or \
                        go(c, at, (h[0] + dx, h[1] + dz), speed=1.4, auto=True):
                    break
            t = max(t, at) + 10.0
        else:
            t = quiet_since + 10.0

    # 4. goodbye in the last line: the speaker walks off while the others stay
    spoken = [l for l in lines if l["who"]]
    if spoken and len(cast) > 1 and BYE.search(spoken[-1]["text"]) and spoken[-1] is lines[-1]:
        l = spoken[-1]
        leave(by_id[l["who"]], max(l["s"] + 0.4, l["e"] - 1.0))
    for c in cast:
        c["walk"].sort(key=lambda w: w["t0"])
        c.pop("home", None)
    return trails


def visible_at(c: dict, t: float) -> bool:
    """On the set (walked in already, or standing there from the start) and not gone."""
    w = c.get("walk") or []
    arrived = not (w and w[0]["kind"] == "in") or t >= w[0]["t0"]
    return arrived and (c.get("hide") is None or t < c["hide"])
