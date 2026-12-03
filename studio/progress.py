"""Production progress for an episode: what is happening now, how far along it is, how long it has taken and how
long is left.

The episode is split into pieces of work: every scene (voice, then 3D animation or pictures, then finishing:
grade, captions and voice in one pass) and the steps at the end (joining the scenes, music, the vertical short).
Each scene counts for as much as it is long, so a 60-second scene moves the bar more than a 20-second one. Scenes
reused from an earlier render count as done straight away.

The time left (roadmap Step 4) is worked out from two speeds, both remembered on this machine for each kind of
episode, that is each (format, look, drawing height): render_speed.json in the data folder.
  - a scene's speed: seconds of making per second of scene (voices, drawing, finishing). Once a scene of this
    episode is finished, this episode's own scenes are used; before that, the remembered one;
  - the last steps' speed: seconds of joining, music and the short per second of the whole episode.
The scene being made counts its own progress, so a scene slower than usual pushes the time left up as it goes.
Before anything is remembered or measured, it falls back to how far along the whole episode is.

The full status is also written to progress.json in the episode folder, so the page can show it again after a
reload, and a production stopped by a restart can be noticed and resumed.
"""
from __future__ import annotations

import json
import re
import subprocess
import threading
import time
from pathlib import Path

from studio import config

NO_WINDOW = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0

# share of a scene's work per stage, and of the whole episode for the steps at the end
SCENE_STAGES = {"voice": 0.06, "animate": 0.62, "finish": 0.32}
FINISH_SHARE = 0.10
FINISH_STEPS = {"stitch": 0.20, "music": 0.15, "checks": 0.20, "short": 0.45}
STAGE_WORDS = {"waiting": "Waiting", "voice": "Recording voices", "animate": "Animating 3D", "pictures": "Making pictures",
               "finish": "Adding grade, captions and voice", "done": "Finished", "cached": "Reused from before",
               "failed": "Failed"}
FINISH_WORDS = {"stitch": "Joining the scenes", "music": "Adding music and ambience",
                "checks": "Checking the picture", "short": "Cutting the 9:16 short"}
SPEED_FILE = "render_speed.json"


def fmt_secs(s: float) -> str:
    s = max(0, int(round(s)))
    return f"{s // 60}m {s % 60:02d}s" if s >= 60 else f"{s}s"


def _guess_scene_len(sc: dict) -> float:
    """How long a scene will be before its voice exists: about 13 characters of speech per second."""
    chars = sum(len(str(ln.get("text") or "")) for ln in sc.get("lines") or [])
    return max(5.0, chars / 13.0 + 1.4) if chars else float(sc.get("duration_sec") or 8)


def speed_key(kind: str, fmt_id: str = "", look: str = "", height: int = 0) -> str:
    """Which speeds to use: "anim3d|kids_3d|cinematic|1080". Pictures episodes have no look or height."""
    return "|".join([kind, fmt_id or "", look or "", str(int(height or 0))]) if fmt_id else kind


def _speeds() -> dict:
    try:
        return json.loads((config.DATA_DIR / SPEED_FILE).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def remembered_speed(kind: str, part: str = "scene") -> float | None:
    """Seconds of work per second of video, from the episodes made before on this machine. `kind` is a speed_key;
    `part` "scene" (a scene's making) or "finish" (the last steps). Without one for exactly this kind: the same
    format and look at another height, scaled by the number of pixels; then any of the same kind ("anim3d");
    then the one number older versions kept per kind."""
    d = _speeds()
    sp = d.get("speeds") or {}
    v = float((sp.get(kind) or {}).get(part) or 0)
    if v > 0:
        return v
    bits = kind.split("|")
    if len(bits) == 4:
        h = int(bits[3] or 0)
        near = [(k, r) for k, r in sp.items() if k.split("|")[:3] == bits[:3] and float(r.get(part) or 0) > 0]
        if near and h:
            k, r = min(near, key=lambda kr: abs(int(kr[0].split("|")[3] or 0) - h))
            other = int(k.split("|")[3] or 0) or h
            k_px = (h / other) ** 2 if part == "scene" and bits[0] == "anim3d" else 1.0
            return float(r[part]) * (0.35 + 0.65 * k_px)   # voices and finishing do not scale with the pixels
        same = [float(r.get(part) or 0) for k, r in sp.items() if k.split("|")[0] == bits[0] and float(r.get(part) or 0) > 0]
        if same:
            return sum(same) / len(same)
    if part == "scene":
        try:
            v = float(d.get(bits[0]) or 0)
            return v if v > 0 else None
        except (TypeError, ValueError):
            return None
    return None


def remember_speed(kind: str, secs_per_video_sec: float, part: str = "scene") -> None:
    """Keep a measured speed (newer measurements count more: 60%)."""
    if secs_per_video_sec <= 0:
        return
    f = config.DATA_DIR / SPEED_FILE
    d = _speeds()
    sp = d.setdefault("speeds", {})
    rec = sp.setdefault(kind, {})
    old = float(rec.get(part) or 0)
    rec[part] = round(secs_per_video_sec if not old else old * 0.4 + secs_per_video_sec * 0.6, 3)
    rec[part + "_n"] = int(rec.get(part + "_n") or 0) + 1
    try:
        f.write_text(json.dumps(d, indent=1), encoding="utf-8")
    except OSError:
        pass


class Tracker:
    """Collects progress from every step and reports one full status through on_change(status)."""

    def __init__(self, scenes: list[dict], ep_dir: Path, on_change=None, started_at: float | None = None,
                 kind: str = "anim3d", ep_num: int = 0, title: str = ""):
        self.ep_dir, self.on_change, self.kind = ep_dir, on_change, kind
        self.started_at = started_at or time.time()
        self.ep_num, self.title = ep_num, title
        self.scenes = [{"idx": i + 1, "setting": str(sc.get("setting") or "")[:60], "length": round(_guess_scene_len(sc), 1),
                        "stage": "waiting", "frac": 0.0, "done": 0, "total": 0, "started": None, "took": None,
                        "error": ""} for i, sc in enumerate(scenes)]
        self.finish = {k: {"stage": "waiting", "frac": 0.0, "took": None, "started": None} for k in FINISH_STEPS}
        self.now_label, self.now_frac, self.now_since = "Getting ready", 0.0, time.time()
        self.free = 0.0            # share of the work that was reused (not counted in the speed)
        self.state = "rendering"
        self._lock = threading.Lock()
        self._last_write = 0.0

    # ---------------------------------------------------------------- the pieces of work
    def _weights(self):
        lens = [max(1.0, s["length"]) for s in self.scenes] or [1.0]
        tot = sum(lens)
        return [(1 - FINISH_SHARE) * x / tot for x in lens]

    def percent(self) -> float:
        w = self._weights()
        p = 0.0
        for s, wi in zip(self.scenes, w):
            if s["stage"] in ("done", "cached", "failed"):
                p += wi
                continue
            got = 0.0
            for st, share in SCENE_STAGES.items():
                key = "animate" if s["stage"] == "pictures" else s["stage"]
                if st == key:
                    got += share * s["frac"]
                    break
                got += share
            if s["stage"] != "waiting":
                p += wi * got
        for k, share in FINISH_STEPS.items():
            f = self.finish[k]
            p += FINISH_SHARE * share * (1.0 if f["stage"] in ("done", "skipped") else f["frac"])
        return min(1.0, p)

    @staticmethod
    def _scene_part(s: dict) -> float:
        """How much of one scene's making is done (0 to 1), from its stage."""
        if s["stage"] in ("done", "cached", "failed"):
            return 1.0
        if s["stage"] == "waiting":
            return 0.0
        key = "animate" if s["stage"] == "pictures" else s["stage"]
        got = 0.0
        for st, share in SCENE_STAGES.items():
            if st == key:
                return got + share * s["frac"]
            got += share
        return got

    def _scene_speed(self) -> float | None:
        """Seconds of making per second of scene: this episode's finished scenes, else the remembered speed."""
        made = [s for s in self.scenes if s["stage"] == "done" and s["took"] and s["length"]]
        if made:
            mine = sum(s["took"] for s in made) / sum(s["length"] for s in made)
            old = remembered_speed(self.kind, "scene")
            return mine if not old or len(made) >= 2 else mine * 0.7 + old * 0.3
        return remembered_speed(self.kind, "scene")

    def eta(self) -> float | None:
        """Seconds left (see the top of this file)."""
        now = time.time()
        if self.state != "rendering":
            return 0.0
        speed = self._scene_speed()
        total_len = sum(max(1.0, s["length"]) for s in self.scenes)
        if speed:
            left = 0.0
            for s in self.scenes:
                if s["stage"] in ("done", "cached", "failed"):
                    continue
                expect = speed * max(1.0, s["length"])
                part = self._scene_part(s)
                if s["started"] is None or part <= 0:
                    left += expect
                    continue
                spent = now - s["started"]
                if part >= 0.15:   # far enough in: its own pace (a slow scene stays slow), blended with the usual one
                    own = spent / part * (1 - part)
                    left += own * min(1.0, part * 1.5) + max(0.0, expect - spent) * (1 - min(1.0, part * 1.5))
                else:
                    left += max(expect * (1 - part) * 0.25, expect - spent)
            fin = remembered_speed(self.kind, "finish") or 0.9   # about 0.9 s per second of episode, measured
            for k, share in FINISH_STEPS.items():
                f = self.finish[k]
                if f["stage"] in ("done", "skipped", "failed"):
                    continue
                piece = fin * total_len * share
                if f["stage"] == "running" and f["started"]:
                    ran = now - f["started"]
                    piece = ran / f["frac"] * (1 - f["frac"]) if f["frac"] >= 0.2 else max(piece * 0.2, piece - ran)
                left += piece
            return max(0.0, left)
        # nothing remembered and no scene finished yet: from how far along the whole episode is
        p = self.percent()
        spent = now - self.started_at
        work = max(0.0, p - self.free)
        rest = max(0.0, 1.0 - p)
        if rest <= 0:
            return 0.0
        if work >= 0.04 and spent > 20:
            return spent / work * rest
        return None

    # ---------------------------------------------------------------- updates from the steps
    def scene(self, idx: int, stage: str, frac: float = 0.0, done: int = 0, total: int = 0, length: float | None = None,
              error: str = ""):
        with self._lock:
            s = self.scenes[idx - 1]
            if stage != s["stage"]:
                if s["started"] is None and stage not in ("waiting", "cached"):
                    s["started"] = time.time()
                self.now_since = time.time()
            s["stage"], s["frac"], s["done"], s["total"] = stage, max(0.0, min(1.0, frac)), done, total
            if length:
                s["length"] = round(float(length), 1)
            if error:
                s["error"] = error[:200]
            if stage in ("done", "failed") and s["started"] is not None:
                s["took"] = round(time.time() - s["started"], 1)
                if stage == "done" and s["length"] and s["took"] > 1:
                    remember_speed(self.kind, s["took"] / max(1.0, s["length"]), "scene")
            if stage == "cached":
                s["took"] = 0
                self.free += self._weights()[idx - 1]
            n = len(self.scenes)
            if stage in ("done", "cached", "failed"):
                self.now_label, self.now_frac = f"Scene {idx} of {n}: {STAGE_WORDS[stage].lower()}", 1.0
            else:
                extra = f" · frame {done} / {total}" if stage == "animate" and total else \
                        f" · {done} / {total}" if total else ""
                self.now_label, self.now_frac = f"Scene {idx} of {n}: {STAGE_WORDS.get(stage, stage)}{extra}", s["frac"]
        self.push()

    def step(self, key: str, stage: str, frac: float = 0.0):
        with self._lock:
            f = self.finish[key]
            if stage == "running" and f["started"] is None:
                f["started"] = time.time()
                self.now_since = time.time()
            f["stage"], f["frac"] = stage, max(0.0, min(1.0, frac))
            if stage in ("done", "skipped", "failed") and f["started"] is not None:
                f["took"] = round(time.time() - f["started"], 1)
            self.now_label = FINISH_WORDS[key] + ("" if stage == "running" else f": {stage}")
            self.now_frac = f["frac"] if stage == "running" else 1.0
        self.push()

    def end(self, ok: bool, stopped: bool = False):
        """The episode is over: made (ok), failed, or stopped by the person (stopped: kept as it is, to resume)."""
        with self._lock:
            self.state = "completed" if ok else "stopped" if stopped else "failed"
            self.now_label = "Production complete" if ok else "Stopped by you" if stopped else "Production failed"
            self.now_frac = 1.0
            if stopped:   # the scene being made when Stop was pressed goes back to waiting (its finished pieces are kept)
                for s in self.scenes:
                    if s["stage"] not in ("waiting", "done", "cached", "failed"):
                        s["stage"], s["frac"], s["done"], s["total"], s["started"] = "waiting", 0.0, 0, 0, None
                for f in self.finish.values():
                    if f["stage"] == "running":
                        f["stage"], f["frac"], f["started"] = "waiting", 0.0, None
        if ok:   # how long the last steps took, per second of episode, for the next episode's estimate
            took = sum(f["took"] or 0 for f in self.finish.values() if f["stage"] == "done")
            total_len = sum(s["length"] for s in self.scenes if s["stage"] in ("done", "cached"))
            if took > 1 and total_len > 0:
                remember_speed(self.kind, took / total_len, "finish")
        self.push(force=True)

    # ---------------------------------------------------------------- reporting
    def status(self) -> dict:
        now = time.time()
        with self._lock:
            pct = self.percent()
            left = self.eta() if self.state == "rendering" else 0.0
            n = len(self.scenes)
            current = next((s for s in self.scenes if s["stage"] not in ("waiting", "done", "cached", "failed")), None)
            return {
                "status": self.state,
                "progress": 100 if self.state == "completed" else int(pct * 100),
                "percent": round(pct * 100, 1),
                "message": self.now_label,
                "now": now,
                "started_at": self.started_at,
                "elapsed": round(now - self.started_at, 1),
                "eta_sec": None if left is None else round(left),
                "step": {"label": self.now_label, "frac": round(self.now_frac, 3), "since": self.now_since},
                "scene_count": n,
                "scenes_done": sum(1 for s in self.scenes if s["stage"] in ("done", "cached")),
                "current_scene": current["idx"] if current else None,
                "scenes": [{k: s[k] for k in ("idx", "setting", "length", "stage", "frac", "done", "total", "took",
                                              "error")} | {"label": STAGE_WORDS.get(s["stage"], s["stage"]),
                                                           "elapsed": round(now - s["started"], 1) if s["started"] and s["took"] is None else None,
                                                           # when it began (server clock): the page counts from it, so a
                                                           # status not rewritten for a while never sets it back
                                                           "since": round(s["started"], 1) if s["started"] and s["took"] is None else None}
                           for s in self.scenes],
                "finish": [{"key": k, "label": FINISH_WORDS[k], "stage": f["stage"], "frac": round(f["frac"], 3),
                            "took": f["took"]} for k, f in self.finish.items()],
                "ep_num": self.ep_num,
                "title": self.title,
            }

    def push(self, force: bool = False):
        st = self.status()
        if self.on_change:
            try:
                self.on_change(st)
            except Exception:  # noqa: BLE001
                pass
        t = time.time()
        if force or t - self._last_write > 1.0:   # the file is for reloads and restarts: once a second is plenty
            self._last_write = t
            write_file(self.ep_dir, st)


def write_file(ep_dir: Path, st: dict) -> None:
    try:
        ep_dir.mkdir(parents=True, exist_ok=True)
        tmp = ep_dir / "progress.json.tmp"
        tmp.write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
        tmp.replace(ep_dir / "progress.json")
    except OSError:
        pass


def read_file(ep_dir: Path) -> dict | None:
    try:
        return json.loads((ep_dir / "progress.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------- ffmpeg with progress
_TIME_RE = re.compile(r"^out_time_(?:us|ms)=(\d+)")


def ffmpeg(cmd: list, duration: float, on_frac=None, cwd=None, timeout: float = 900) -> subprocess.CompletedProcess:
    """Run ffmpeg like subprocess.run(capture_output=True, text=True), calling on_frac(0..1) as it goes.
    `duration` is how long the output will be, in seconds."""
    full = [cmd[0], "-progress", "pipe:1", "-nostats"] + list(cmd[1:])
    p = subprocess.Popen(full, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    err: list[str] = []
    reader = threading.Thread(target=lambda: err.append(p.stderr.read() or ""), daemon=True)
    reader.start()   # errors are read on the side, so a chatty ffmpeg never blocks
    killer = threading.Timer(timeout, p.kill)
    killer.start()
    last = [0.0]
    last_real = [time.time()]
    t0 = last_real[0]
    done_ev = threading.Event()
    lock = threading.Lock()

    def _emit(f: float) -> None:
        if on_frac:
            try:
                on_frac(f)
            except Exception:  # noqa: BLE001
                pass

    def _ticker() -> None:
        # When ffmpeg buffers (e.g. loudnorm + -c:v copy + faststart), out_time_us stalls at 0;
        # gently nudge progress so final steps never look frozen at 0%.
        est = max(12.0, float(duration or 30.0) * 0.45)
        while not done_ev.wait(1.2):
            if p.poll() is not None or not on_frac:
                break
            now = time.time()
            with lock:
                if now - last_real[0] < 1.5:
                    continue
                target = min(0.92, 0.92 * (1.0 - pow(2.718281828, -(now - t0) / est)))
                if target - last[0] < 0.01:
                    continue
                last[0] = target
                val = target
            _emit(val)

    tick_thread = threading.Thread(target=_ticker, daemon=True) if on_frac else None
    if tick_thread:
        tick_thread.start()
    try:
        for line in p.stdout:
            m = _TIME_RE.match(line.strip())
            if m and on_frac and duration > 0:
                frac = min(1.0, int(m.group(1)) / 1_000_000 / duration)
                emit_val = None
                with lock:
                    last_real[0] = time.time()
                    if frac > last[0] and frac - last[0] >= 0.01:
                        last[0] = frac
                        emit_val = frac
                if emit_val is not None:
                    _emit(emit_val)
        p.wait()
    finally:
        done_ev.set()
        killer.cancel()
        reader.join(timeout=5)
        if tick_thread:
            tick_thread.join(timeout=1)
    return subprocess.CompletedProcess(full, p.returncode, "", "".join(err))
