"""Render worker: plays a 3D scene spec in a headless Chrome/Edge (WebGL) and records it frame by frame.

The runtime (web/studio3d/) is served from a small local web server on 127.0.0.1, the browser is driven through
its DevTools protocol, and every frame is piped straight into ffmpeg. Nothing leaves the machine.
Set PEAKCUT_CHROME to a browser executable if Chrome/Edge are not in their usual places."""
from __future__ import annotations

import asyncio
import base64
import functools
import http.server
import json
import logging
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

from studio import media  # noqa: E402  (the video encoder: studio/media.py venc)
log = logging.getLogger("peakcut.anim3d")
NO_WINDOW = 0x08000000 if hasattr(subprocess, "CREATE_NO_WINDOW") else 0
RUNTIME_DIR = Path(__file__).resolve().parent.parent.parent / "web" / "studio3d"


def find_browser() -> str | None:
    env = os.environ.get("PEAKCUT_CHROME", "").strip()
    if env and Path(env).is_file():
        return env
    local = os.environ.get("LOCALAPPDATA", "")
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.join(local, r"Google\Chrome\Application\chrome.exe") if local else "",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        p = shutil.which(name)
        if p:
            return p
    return None


def available() -> bool:
    try:
        import websockets  # noqa: F401
    except ImportError:
        return False
    return bool(find_browser()) and (RUNTIME_DIR / "vendor" / "three.module.js").is_file()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):  # noqa: D401
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def translate_path(self, path):
        """/models/<pack>/<file> comes from the model library in the data folder (studio/anim3d/models.py), the
        rest from web/studio3d. Nothing outside the library can be reached through /models/."""
        clean = path.split("?", 1)[0].split("#", 1)[0]
        from studio.anim3d import animals, models, photoreal
        # /skies/ and /surfaces/: the real photo skies and ground (photoreal.py); /animals/: animals.py; the same way
        for prefix, root in (("/models/", models.LIB), ("/skies/", photoreal.SKY_DIR), ("/surfaces/", photoreal.SURF_DIR),
                             ("/animals/", animals.DIR)):
            if clean.startswith(prefix):
                lib = root.resolve()
                f = (lib / clean[len(prefix):].replace("\\", "/")).resolve()
                return str(f) if f.is_relative_to(lib) else str(lib / "_none_")
        return super().translate_path(path)


_server_lock = threading.Lock()
_server: dict = {}


def _runtime_url() -> str:
    """One small local web server for the runtime files, started once per process."""
    with _server_lock:
        if not _server:
            port = _free_port()
            handler = functools.partial(_Quiet, directory=str(RUNTIME_DIR))
            httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            _server["url"] = f"http://127.0.0.1:{port}/render.html"
        return _server["url"]


def browsers_for_a_scene() -> int:
    """How many browsers draw the pieces of one scene at the same time (roadmap Step 4). PEAKCUT_3D_BROWSERS sets it
    (1 to 4; one by default). Measured on the 4-core laptop with a 2 GB graphics card (30 November): one browser drew a
    14-second scene in 90 s, two in 104 s; the processor and the graphics chip are already full with one, and two only
    take turns. On a stronger computer (more cores, a better graphics card) two or three can draw a scene faster."""
    try:
        n = int(os.environ.get("PEAKCUT_3D_BROWSERS", "") or 1)
    except ValueError:
        n = 1
    return max(1, min(4, n))


class Browser:
    """A headless browser session. Use as a context manager; render as many scenes as you like."""

    def __init__(self):
        self.exe = find_browser()
        if not self.exe:
            raise RuntimeError("No Chrome or Edge found for 3D rendering (set PEAKCUT_CHROME)")
        self.port = _free_port()
        self.profile = tempfile.mkdtemp(prefix="peakcut3d-")
        self.proc = None

    def __enter__(self):
        self.proc = subprocess.Popen(
            [self.exe, "--headless=new", f"--remote-debugging-port={self.port}", f"--user-data-dir={self.profile}",
             "--enable-gpu", "--ignore-gpu-blocklist", "--enable-webgl", "--use-angle=default", "--mute-audio",
             "--no-first-run", "--no-default-browser-check", "--disable-extensions", "--hide-scrollbars",
             "--window-size=1920,1080", "about:blank"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        for _ in range(100):
            try:
                tabs = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json", timeout=2).read())
                self.ws_url = next(t["webSocketDebuggerUrl"] for t in tabs if t.get("type") == "page")
                return self
            except Exception:  # noqa: BLE001
                time.sleep(0.15)
        self.__exit__(None, None, None)
        raise RuntimeError("The headless browser did not start")

    def __exit__(self, *a):
        if self.proc:
            if os.name == "nt" and self.proc.poll() is None:
                # the browser and all its helper processes at once: left to close by themselves (seconds, after a
                # scene stopped part-way), they keep the graphics chip and the next browser's 3D does not start
                subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"], capture_output=True,
                               creationflags=NO_WINDOW, timeout=15)
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        shutil.rmtree(self.profile, ignore_errors=True)

    def render(self, spec: dict, out_mp4: Path, progress=None, timeout_per_frame: float = 30.0) -> bool:
        return asyncio.run(self._render(spec, out_mp4, progress, timeout_per_frame))

    def snapshot(self, spec: dict, t: float, out_jpg: Path) -> bool:
        return asyncio.run(self._snapshot(spec, t, out_jpg))

    def snapshots(self, spec: dict, times: list) -> list[bytes]:
        """Pictures (JPEG) of one scene at several times, set up once: for a movement's short preview."""
        return asyncio.run(self._snapshots(spec, times))

    async def _session(self):
        import websockets
        ws = await websockets.connect(self.ws_url, max_size=400_000_000)
        n = [0]

        async def ev(js, timeout=60.0):
            n[0] += 1
            my = n[0]
            await ws.send(json.dumps({"id": my, "method": "Runtime.evaluate",
                                      "params": {"expression": js, "awaitPromise": True, "returnByValue": True}}))
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), timeout=timeout))
                if m.get("id") == my:
                    r = m.get("result", {})
                    if r.get("exceptionDetails"):
                        raise RuntimeError("3D runtime error: " + json.dumps(r["exceptionDetails"])[:500])
                    return r.get("result", {}).get("value")

        n[0] += 1
        await ws.send(json.dumps({"id": n[0], "method": "Page.navigate", "params": {"url": _runtime_url()}}))
        for _ in range(400):   # up to 40 s: a busy laptop can take a while to start the runtime
            await asyncio.sleep(0.1)
            try:
                if await ev("window.peakcut3dReady === true", timeout=5):
                    break
            except Exception:  # noqa: BLE001
                pass
        else:
            raise RuntimeError("The 3D runtime did not load")
        return ws, ev

    async def _render(self, spec, out_mp4: Path, progress, timeout_per_frame) -> bool:
        import hashlib
        ws, ev = await self._session()
        try:
            info = await ev("window.setup(" + json.dumps(spec, ensure_ascii=False) + ")", timeout=120)
            log.info("3D scene ready on %s", (info or {}).get("gpu", "?"))
            fps = int(spec.get("fps", 30))
            frames = max(1, int(round(float(spec["duration"]) * fps)))
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            chunk = 150

            def encode_range(s0: int, s1: int, target: Path, t_start: float, done_before: int) -> None:
                ff = subprocess.Popen(
                    ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(fps), "-i", "-",
                     "-vf", "scale=in_range=pc:out_range=tv,format=yuv420p", "-color_range", "tv",
                     *media.venc(17), "-r", str(fps), str(target)],   # the graphics chip's encoder when there is one
                    stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
                return ff

            drawn = {"n": 0, "t0": time.time(), "base": 0}   # frames drawn so far in this run (all browsers together)

            async def run_range(s0: int, s1: int, target: Path, t_start: float, done_before: int, evx=None) -> bool:
                evx = evx or ev
                ff = encode_range(s0, s1, target, t_start, done_before)
                loop = asyncio.get_running_loop()
                pending = None   # the last frame being handed to the encoder (off the shared loop, so the other
                                 # browsers keep drawing meanwhile)
                try:
                    for i in range(s0, s1):
                        url = await evx(f"window.renderAt({i / fps:.5f})", timeout=timeout_per_frame)
                        if pending is not None:
                            await pending
                        pending = loop.run_in_executor(None, ff.stdin.write, base64.b64decode(url.split(",", 1)[1]))
                        drawn["n"] += 1
                        if progress and (i % fps == 0 or i == s1 - 1):
                            done = drawn["base"] + drawn["n"]
                            el = max(0.01, time.time() - drawn["t0"])
                            left = el / max(1, drawn["n"]) * (frames - done)
                            progress(min(done, frames), frames, left)
                    try:   # where the faces were in these frames (the captions keep off them); kept beside the piece
                        faces = await evx("window.peakcutFaces ? window.peakcutFaces() : {}", timeout=60)
                        target.with_suffix(".faces.json").write_text(json.dumps(faces or {}), encoding="utf-8")
                    except Exception:  # noqa: BLE001  (captions then stay where they always are)
                        pass
                finally:
                    if pending is not None:
                        try:
                            await pending
                        except Exception:  # noqa: BLE001
                            pass
                    ff.stdin.close()
                    await loop.run_in_executor(None, functools.partial(ff.wait, timeout=300))
                if ff.returncode != 0 and media.video_encoder() != "libx264":   # the next try uses the processor
                    media.hardware_failed((ff.stderr.read() or b"").decode("utf-8", "replace") if ff.stderr else "")
                return ff.returncode == 0 and target.is_file() and target.stat().st_size > 500

            if frames <= chunk:
                return await run_range(0, frames, out_mp4, time.time(), 0)

            cdir = out_mp4.parent / f".{out_mp4.stem}_chunks"
            spec_hash = hashlib.sha1(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]
            hfile = cdir / "spec.hash"
            if cdir.is_dir() and (not hfile.is_file() or hfile.read_text(encoding="utf-8").strip() != spec_hash):
                shutil.rmtree(cdir, ignore_errors=True)
            cdir.mkdir(parents=True, exist_ok=True)
            hfile.write_text(spec_hash, encoding="utf-8")

            parts: list[Path] = []
            todo: list[tuple] = []
            for ci, s0 in enumerate(range(0, frames, chunk)):
                s1 = min(frames, s0 + chunk)
                part = cdir / f"c_{ci:04d}.mp4"
                parts.append(part)
                if part.is_file() and part.stat().st_size > 500:
                    drawn["base"] += s1 - s0   # drawn before (a resumed scene)
                else:
                    todo.append((ci, s0, s1))
            if progress and drawn["base"]:
                progress(drawn["base"], frames, 0.0)
            # more browsers for the pieces left (started one after the other: started at the same moment, they fail)
            helpers: list = []
            for _ in range(min(browsers_for_a_scene() - 1, max(0, len(todo) - 1))):
                try:
                    hb = Browser().__enter__()
                    hws, hev = await hb._session()
                    await hev("window.setup(" + json.dumps(spec, ensure_ascii=False) + ")", timeout=120)
                    helpers.append((hb, hws, hev))
                except Exception as e:  # noqa: BLE001  (one browser is enough to carry on)
                    log.warning("a second browser for this scene did not start (%s); drawing with fewer", e)
                    try:
                        hb.__exit__(None, None, None)
                    except Exception:  # noqa: BLE001
                        pass
                    break
            failed = {"any": False}

            async def draw_pieces(evx):
                while todo and not failed["any"]:
                    ci, s0, s1 = todo.pop(0)
                    tmp = cdir / f"c_{ci:04d}.tmp.mp4"
                    enc = media.video_encoder()
                    if not await run_range(s0, s1, tmp, time.time(), s0, evx):
                        tmp.unlink(missing_ok=True)
                        failed["any"] = True
                        return
                    tmp.replace(parts[ci])
                    if tmp.with_suffix(".faces.json").is_file():   # (its faces go with it)
                        tmp.with_suffix(".faces.json").replace(parts[ci].with_suffix(".faces.json"))
                    (cdir / f"c_{ci:04d}.enc").write_text(enc, encoding="utf-8")   # which encoder made it
            try:
                await asyncio.gather(draw_pieces(ev), *(draw_pieces(h[2]) for h in helpers))
            finally:
                for hb, hws, _hev in helpers:
                    try:
                        await hws.close()
                    except Exception:  # noqa: BLE001
                        pass
                    hb.__exit__(None, None, None)
            if failed["any"]:
                return False

            list_file = cdir / "concat.txt"
            list_file.write_text("".join(f"file '{p.resolve().as_posix()}'\n" for p in parts), encoding="utf-8")
            encs = {(cdir / f"c_{k:04d}.enc").read_text(encoding="utf-8") if (cdir / f"c_{k:04d}.enc").is_file() else "?"
                    for k in range(len(parts))}
            # pieces from one encoder are joined as they are; from two (the graphics encoder failed part-way) they are
            # encoded again together, so the joined video plays cleanly
            join = ["-c", "copy"] if len(encs) == 1 else [*media.venc(17, soft=True)]
            p = subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(list_file),
                                *join, str(out_mp4)],
                               capture_output=True, text=True, creationflags=NO_WINDOW, timeout=600)
            ok = p.returncode == 0 and out_mp4.is_file() and out_mp4.stat().st_size > 1000
            if ok:
                faces: dict = {}   # every piece's faces, for the whole scene
                for part in parts:
                    try:
                        faces.update(json.loads(part.with_suffix(".faces.json").read_text(encoding="utf-8")))
                    except Exception:  # noqa: BLE001  (a piece drawn before faces were noted: none for it)
                        pass
                out_mp4.with_suffix(".faces.json").write_text(json.dumps(faces), encoding="utf-8")
                shutil.rmtree(cdir, ignore_errors=True)
            return ok
        finally:
            await ws.close()

    async def _snapshots(self, spec, times) -> list[bytes]:
        ws, ev = await self._session()
        try:
            await ev("window.setup(" + json.dumps(spec, ensure_ascii=False) + ")", timeout=120)
            out = []
            for t in times:
                url = await ev(f"window.renderAt({t})", timeout=60)
                out.append(base64.b64decode(url.split(",", 1)[1]))
            return out
        finally:
            await ws.close()

    async def _snapshot(self, spec, t, out_jpg: Path) -> bool:
        ws, ev = await self._session()
        try:
            await ev("window.setup(" + json.dumps(spec, ensure_ascii=False) + ")", timeout=120)
            url = await ev(f"window.renderAt({t})", timeout=60)
            out_jpg.parent.mkdir(parents=True, exist_ok=True)
            out_jpg.write_bytes(base64.b64decode(url.split(",", 1)[1]))
            return out_jpg.is_file()
        finally:
            await ws.close()
