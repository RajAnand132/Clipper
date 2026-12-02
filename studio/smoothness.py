"""Is the picture smooth? (plan 20 part K, 2 December)

Reads a finished video and finds the moments a viewer feels as "stuck" or "shaking": the whole picture jumping back
and forth from frame to frame (a camera following something that shakes), or moving, stopping for a frame and then
jumping twice as far (stop-go). Planned cuts are not counted, and neither is a single short jolt (a scare's camera bump):
only shaking that goes on for a second or more is reported.

How: every frame is made small and grey; the shift of the whole picture between two frames is measured by phase
correlation (numpy's FFT), so camera moves and pans are measured, not just "how much changed"."""
from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

W, H = 192, 108
CUT = 12.0          # mean change (0..255) above which two frames may be a cut, not a move...
MATCH = 0.12        # ...when they also do not line up (phase correlation peak; a move keeps it well above this)
SHAKE_PX = 0.5      # a turn-back counts when both steps are at least this many pixels (of 192) — about 5 px at 1080p
STILL_FRAC = 0.25   # stop-go: a step under a quarter of the steps around it, while they move
SUSTAIN = 1.0       # seconds of shaking before it is reported (a scare's jolt lasts half a second)


def _frames(path: Path, fps: float, start: float = 0.0, length: float | None = None):
    """The frames one by one, small and grey (a whole episode is never held in memory at once)."""
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-i", str(path)]
    if length:
        cmd += ["-t", str(length)]
    cmd += ["-vf", f"fps={fps},scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        while True:
            buf = proc.stdout.read(W * H)
            if len(buf) < W * H:
                break
            yield np.frombuffer(buf, np.uint8).reshape(H, W).astype(np.float32)
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()


def _shift(a_f: np.ndarray, b_f: np.ndarray) -> tuple[float, float, float]:
    """How far the picture moved from a to b, in pixels (x, y), with a part-pixel peak, and how well the two line up
    (the peak's height: near 0 for two different pictures, a cut)."""
    r = a_f * np.conj(b_f)
    r /= np.abs(r) + 1e-6
    c = np.fft.irfft2(r, s=(H, W))
    y, x = np.unravel_index(np.argmax(c), c.shape)

    def sub(v, n, line):
        l, m, r_ = line[(v - 1) % n], line[v], line[(v + 1) % n]
        d = l - 2 * m + r_
        off = 0.5 * (l - r_) / d if abs(d) > 1e-9 else 0.0
        p = v + off
        return p - n if p > n / 2 else p
    return sub(x, W, c[y, :]), sub(y, H, c[:, x]), float(c[y, x])


def _length(path: Path) -> float:
    """How long the video is, in seconds (0 when it cannot be read)."""
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True, timeout=60,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return float(out.strip() or 0)
    except Exception:  # noqa: BLE001
        return 0.0


def measure(path: str | Path, fps: float = 24.0, start: float = 0.0, length: float | None = None, on_frac=None) -> dict:
    """{"shakes": [(t0, t1), ...] stretches of back-and-forth, "hitches": [t, ...] stop-go frames, "frames": n}.
    Times are seconds from the start of the video. on_frac(0..1) hears how far along it is (about every 2 seconds
    of video)."""
    win = np.outer(np.hanning(H), np.hanning(W)).astype(np.float32)
    steps, change = [], []
    prev = prev_f = None
    n = 0
    expect = 0
    if on_frac:
        expect = int((length or max(0.0, _length(Path(path)) - start)) * fps)
    for f in _frames(Path(path), fps, start, length):
        n += 1
        if on_frac and expect and n % 48 == 0:
            try:
                on_frac(min(1.0, n / expect))
            except Exception:  # noqa: BLE001
                pass
        cur_f = np.fft.rfft2((f - f.mean()) * win)   # (half the work of a full FFT: the picture is real)
        if prev is not None:
            ch = float(np.abs(f - prev).mean())
            dx, dy, peak = _shift(prev_f, cur_f)
            cut_here = ch > CUT and peak < MATCH   # a lot changed and the two pictures do not line up: a cut
            change.append(CUT + 1 if cut_here else 0.0)
            steps.append((0.0, 0.0) if cut_here else (dx, dy))
        prev, prev_f = f, cur_f
    if n < 4:
        return {"shakes": [], "hitches": [], "frames": n}
    steps = np.array(steps)
    change = np.array(change)
    cut = change > CUT
    turn_backs, hitches = [], []
    for i in range(1, len(steps)):
        if cut[i] or cut[i - 1]:
            continue
        for k in (0, 1):
            d1, d2 = steps[i - 1][k], steps[i][k]
            if d1 * d2 < 0 and min(abs(d1), abs(d2)) >= SHAKE_PX:
                turn_backs.append(start + (i + 1) / fps)
                break
    mag = np.hypot(steps[:, 0], steps[:, 1])
    for i in range(1, len(steps) - 1):
        if cut[i - 1] or cut[i] or cut[i + 1]:
            continue
        around = min(mag[i - 1], mag[i + 1])
        if around >= 1.0 and mag[i] < STILL_FRAC * around:
            hitches.append(round(start + (i + 1) / fps, 2))
    # shaking that goes on: turn-backs close together, lasting SUSTAIN seconds or more
    shakes, run = [], []
    for t in turn_backs:
        if run and t - run[-1] > 0.25:
            if run[-1] - run[0] >= SUSTAIN:
                shakes.append((round(run[0], 2), round(run[-1], 2)))
            run = []
        run.append(t)
    if run and run[-1] - run[0] >= SUSTAIN:
        shakes.append((round(run[0], 2), round(run[-1], 2)))
    return {"shakes": shakes, "hitches": hitches, "frames": n}


def problems(path: str | Path, fps: float = 24.0, on_frac=None) -> list[tuple[float, str, str]]:
    """What to tell the owner: (time, what, why). Stop-go frames are reported when there are several in a few
    seconds (one alone is a character stopping)."""
    m = measure(path, fps, on_frac=on_frac)
    out = [(a, f"the picture shakes at {a:.1f} s ({b - a:.1f} s)",
            "the camera follows something that shakes back and forth; make this scene again") for a, b in m["shakes"]]
    hs = m["hitches"]
    i = 0
    while i < len(hs):
        j = i
        while j + 1 < len(hs) and hs[j + 1] - hs[i] <= 3.0:
            j += 1
        if j - i + 1 >= 3:
            out.append((hs[i], f"the movement stops and jumps at {hs[i]:.1f} s ({j - i + 1} times)",
                        "the picture moves, stops for a frame and jumps on; make this scene again"))
        i = j + 1
    return sorted(out)
