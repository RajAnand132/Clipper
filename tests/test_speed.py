"""Faster making (roadmap Step 4): the video encoder is picked once (the graphics chip's when it works, else the
processor's), a graphics encoder that fails on a real video is replaced by the processor without losing the
video, and a scene's voices made ahead (while the scene before is drawn) are made once and reused.

    python tests/test_speed.py

Offline: no AI and no voice service (a stand-in tone); ffmpeg only."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, ".")
data = Path(tempfile.mkdtemp(prefix="peakcut-speed-"))
os.environ["PEAKCUT_DATA"] = str(data)

from studio import concat, formats, media, production, tts  # noqa: E402


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


def fresh(which=None):
    media._ENC.update(name=None, broken=False)
    if which is None:
        os.environ.pop("PEAKCUT_FFMPEG_ENCODER", None)
    else:
        os.environ["PEAKCUT_FFMPEG_ENCODER"] = which


# ---------------------------------------------------------------- picking the encoder
fresh("libx264")
check("PEAKCUT_FFMPEG_ENCODER=libx264 uses the processor", media.video_encoder() == "libx264")
v = media.venc(20, maxrate=True)
check("the processor's settings: quality, 4:2:0 and the rate cap", v[:2] == ["-c:v", "libx264"] and "-crf" in v
      and "yuv420p" in v and "-maxrate" in v)
fresh()
with patch.object(media, "_encoder_works", side_effect=lambda c: c == "h264_qsv") as probe:
    first = media.video_encoder()
    media.video_encoder()
check("by itself, the first graphics encoder that works is used (Quick Sync here)", first == "qsv")
check("it is looked for once, then remembered", probe.call_count == 1)
check("Quick Sync settings: its quality scale and picture format",
      media.venc(20)[:2] == ["-c:v", "h264_qsv"] and "-global_quality" in media.venc(20) and "nv12" in media.venc(20))
check("soft=True always gives the processor's settings", media.venc(17, soft=True)[1] == "libx264")
fresh()
with patch.object(media, "_encoder_works", return_value=False):
    check("no graphics encoder works: the processor", media.video_encoder() == "libx264")
fresh("nvenc")
with patch.object(media, "_encoder_works", return_value=False):
    check("an asked-for graphics encoder that does not work: the processor", media.video_encoder() == "libx264")

# ---------------------------------------------------------------- a graphics encoder failing on a real video
fresh()
media._ENC["name"] = "qsv"
runs = []


def run(cmd):
    runs.append(cmd)
    return SimpleNamespace(returncode=1 if "h264_qsv" in cmd else 0, stderr="device lost")


p = media.encode(lambda venc: ["ffmpeg", "-i", "in.mp4", *venc, "out.mp4"], run)
check("the failed encode is done again on the processor", p.returncode == 0 and len(runs) == 2
      and "h264_qsv" in runs[0] and "libx264" in runs[1])
check("and the processor is used from then on", media.video_encoder() == "libx264" and media.venc(20)[1] == "libx264")
fresh("libx264")

# a real encode through the helper
out = data / "t.mp4"
p = media.encode(lambda venc: ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=24:duration=1",
                               *venc, str(out)],
                 lambda cmd: subprocess.run(cmd, capture_output=True, text=True, creationflags=concat.NO_WINDOW))
check("a real encode through the helper makes the video", p.returncode == 0 and out.is_file() and out.stat().st_size > 1000)

# ---------------------------------------------------------------- voices made ahead
made = []


def fake_lines(lines, out_audio, gap=0.35, on_line=None):
    made.append(str(out_audio))
    time.sleep(0.5)   # the voice service takes a while
    t, words, spans = 0.0, [], []
    for ln in lines:
        words.append({"w": ln["text"].split()[0], "s": t, "e": t + 1})
        spans.append((t, t + 1.0))
        t += 1.0 + gap
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=330:duration={t - gap:.2f}",
                    "-c:a", "libmp3lame", str(out_audio)], check=True, creationflags=concat.NO_WINDOW)
    return words, spans


fmt = formats.get("horror")
ep = data / "ep"
ep.mkdir()
series = {"id": "t", "default_language": "en", "characters": [{"name": "Maya", "voice_id": "en-US-JennyNeural"}]}
sc = production.normalize_scene({"setting": "cellar", "lines": [{"speaker": "Maya", "text": "Who is there?"}]},
                                series, fmt, "en")   # as every scene of an episode is, before it is made
with patch.object(tts, "synthesize_lines", side_effect=fake_lines):
    th = production.voices_ahead(sc, 2, ep, fmt)
    check("voices for the next scene start in the background", isinstance(th, threading.Thread))
    digest = production._scene_hash(sc, fmt, fmt["aspect_ratio"])
    audio, words, spans, dur = production.scene_voices(sc, 2, ep, digest)   # the scene itself asks meanwhile
    th.join(10)
check("asked for twice at once, the voices are made once", len(made) == 1 and audio.is_file() and dur > 0.5)
with patch.object(tts, "synthesize_lines", side_effect=fake_lines):
    production.scene_voices(sc, 2, ep, digest)
check("asked again later, the made voices are reused", len(made) == 1)
check("a scene with no lines makes no voices ahead", production.voices_ahead({"setting": "x", "lines": []}, 3, ep, fmt) is None)
print("ALL PASS")
