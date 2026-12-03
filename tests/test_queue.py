"""The overnight queue (studio/episode_queue.py, roadmap Step 4): approved episodes get their own numbers, are made
one after the other (never two at once), a failed one does not stop the rest, Stop pauses the queue and the stopped
episode carries on later, and a queue left running by a closed PeakCut comes back paused.

    python tests/test_queue.py

Offline: pictures from the local painter, a stand-in tone for the voice, 3D off."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, ".")
data = Path(tempfile.mkdtemp(prefix="peakcut-queue-"))
os.environ["PEAKCUT_DATA"] = str(data)
os.environ["PEAKCUT_IMAGE_PROVIDERS"] = "procedural"
os.environ["PEAKCUT_VIDEO_PROVIDER"] = "kenburns"
os.environ["PEAKCUT_MOTION_SUPERSAMPLE"] = "1"
os.environ["PEAKCUT_3D"] = "0"

from studio import concat, episode_queue, memory, production, series as series_engine, tts  # noqa: E402

episode_queue.POLL = 0.3


def check(name, condition):
    if not condition:
        raise AssertionError(name)
    print(f"PASS {name}")


def fake_lines(lines, out_audio, gap=0.35, on_line=None):
    t, words, spans = 0.0, [], []
    for ln in lines:
        d = max(0.8, min(2.0, len(ln["text"]) * 0.05))
        ws = ln["text"].split()
        for k, w in enumerate(ws):
            words.append({"w": w, "s": round(t + d * k / len(ws), 3), "e": round(t + d * (k + 1) / len(ws), 3)})
        spans.append((t, t + d))
        t += d + gap
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=330:duration={t - gap:.2f}",
                    "-c:a", "libmp3lame", str(out_audio)], check=True, creationflags=concat.NO_WINDOW)
    return words, spans


def script(title, *texts):
    return {"title": title, "scenes": [{"setting": f"place {k}", "lines": [{"speaker": "Maya", "text": t}],
                                        "visual_prompt": "a quiet street"} for k, t in enumerate(texts)]}


def wait_queue(states=("idle", "paused"), secs=600):
    for _ in range(int(secs / 0.5)):
        q = episode_queue.get()
        if q["state"] in states and not episode_queue._running_here():
            return q
        time.sleep(0.5)
    raise AssertionError("the queue did not finish")


s = memory.create_series("Queue Test", genre="Horror", aspect_ratio="16:9", default_language="en", format="horror",
                         characters=[{"name": "Maya", "voice_id": "en-US-JennyNeural", "visual_anchor": "young woman"}])
sid = s["id"]

# ---------------------------------------------------------------- adding, numbers, order
check("nothing waiting: Start says so", not episode_queue.start()["ok"])
a = episode_queue.add(sid, script("One", "The lights went out."))
b = episode_queue.add(sid, script("Two", "Then the door opened."))
check("queued episodes get the next free numbers", a["ok"] and b["ok"] and a["item"]["ep_num"] == 1 and b["item"]["ep_num"] == 2)
check("a new episode's number comes after the queued ones", episode_queue.next_episode_number(sid) == 3)
check("each one's script is saved where Resume and Open the saved script find it",
      json.loads((series_engine._ep_dir(sid, 2) / "script.json").read_text(encoding="utf-8"))["title"] == "Two")
again = episode_queue.add(sid, script("Two, changed", "Then the door opened slowly."), ep_num=2)
q = episode_queue.get()
check("queued again after its script was changed, it is updated in its place",
      again["ok"] and [x["ep_num"] for x in q["items"]] == [1, 2] and q["items"][1]["title"] == "Two, changed")
c = episode_queue.add(sid, script("Three", "Nobody was there."))
episode_queue.move(c["item"]["id"], -1)
check("an episode can be moved earlier", [x["ep_num"] for x in episode_queue.get()["items"]] == [1, 3, 2])
check("one can be taken out (its script stays)", episode_queue.remove(c["item"]["id"])["ok"]
      and [x["ep_num"] for x in episode_queue.get()["items"]] == [1, 2] and (series_engine._ep_dir(sid, 3) / "script.json").is_file())
check("a queue with nothing measured yet gives no made-up time", episode_queue.get()["waiting"] == 2)

# ---------------------------------------------------------------- running: one at a time; a failure does not stop the rest
real_build = production.build_episode
at_once = {"now": 0, "most": 0}


def counting_build(series, ep_num, *a, **k):
    at_once["now"] += 1
    at_once["most"] = max(at_once["most"], at_once["now"])
    try:
        if ep_num == 1:
            raise RuntimeError("the graphics card fell over")
        return real_build(series, ep_num, *a, **k)
    finally:
        at_once["now"] -= 1


with patch.object(tts, "synthesize_lines", side_effect=fake_lines), \
        patch.object(series_engine.visuals, "generate_character_avatar", return_value=None), \
        patch.object(production, "build_episode", side_effect=counting_build):
    check("Start runs the queue", episode_queue.start()["ok"] and episode_queue.get()["state"] == "running")
    q = wait_queue()
items = {x["ep_num"]: x for x in q["items"]}
check("after a failure the queue carried on: the next episode was made",
      items[1]["state"] == "failed" and "graphics card" in items[1]["error"] and items[2]["state"] == "done")
check("episodes were made one at a time", at_once["most"] == 1)
check("the made one is a real episode", (memory.get_episode(sid, 2) or {}).get("status") == "completed")
check("when all are made the queue says so", q["state"] == "idle" and "Finished" in q["note"])
episode_queue.clear_finished()
check("finished ones can be cleared", episode_queue.get()["items"] == [])

# ---------------------------------------------------------------- Stop on the one being made pauses the queue
d = episode_queue.add(sid, script("Four", "Something moved upstairs.", "It was only the cat."))["item"]
e = episode_queue.add(sid, script("Five", "Or was it?"))["item"]
real_scene = production.render_scene


def stop_in_first(sc, idx, ep_dir, *a, **k):
    res = real_scene(sc, idx, ep_dir, *a, **k)
    if idx == 1 and ep_dir.name == f"ep_{d['ep_num']:03d}":
        series_engine.stop_episode_production(sid, d["ep_num"])
    return res


with patch.object(tts, "synthesize_lines", side_effect=fake_lines), \
        patch.object(series_engine.visuals, "generate_character_avatar", return_value=None), \
        patch.object(production, "render_scene", side_effect=stop_in_first):
    episode_queue.start()
    q = wait_queue(("paused",))
items = {x["ep_num"]: x for x in q["items"]}
check("Stop on the episode being made pauses the queue", q["state"] == "paused" and "stopped" in q["note"])
check("the stopped episode waits to carry on, the next was not started",
      items[d["ep_num"]]["state"] == "waiting" and items[e["ep_num"]]["state"] == "waiting"
      and not series_engine._ep_dir(sid, e["ep_num"]).joinpath("scene_01_final.mp4").is_file())

# ---------------------------------------------------------------- too little disk space: the queue pauses and says so
with patch.object(episode_queue, "free_gb", return_value=1.2):
    episode_queue.start()
    q = wait_queue(("paused",))
check("with too little disk space the queue pauses before starting one, and says why",
      q["state"] == "paused" and "GB free" in q["note"] and all(x["state"] == "waiting" for x in q["items"]))

# ---------------------------------------------------------------- a closed PeakCut: the queue comes back paused
raw = json.loads((data / episode_queue.QUEUE_FILE).read_text(encoding="utf-8"))
raw["state"] = "running"
raw["items"][0]["state"] = "making"
(data / episode_queue.QUEUE_FILE).write_text(json.dumps(raw), encoding="utf-8")
q = episode_queue.get()
check("a queue left running by a closed PeakCut comes back paused, its episode waiting again",
      q["state"] == "paused" and "closed" in q["note"] and q["items"][0]["state"] == "waiting")

# ---------------------------------------------------------------- started again: the stopped one carries on, keeping its scene
with patch.object(tts, "synthesize_lines", side_effect=fake_lines), \
        patch.object(series_engine.visuals, "generate_character_avatar", return_value=None):
    episode_queue.start()
    q = wait_queue(("idle",))
items = {x["ep_num"]: x for x in q["items"]}
check("started again, both are made", items[d["ep_num"]]["state"] == "done" and items[e["ep_num"]]["state"] == "done")
ep4 = memory.get_episode(sid, d["ep_num"])
check("the stopped one kept the scene it had finished (reused, not made again)",
      ep4 and ep4["status"] == "completed" and ep4["render_steps"]["scenes"][0]["stage"] == "cached")
# ---------------------------------------------------------------- queued, then started by hand (Approve / Resume)
episode_queue.clear_finished()
h = episode_queue.add(sid, script("Six", "A knock at the window."))["item"]
seen = {}
real_build2 = production.build_episode


def watch_build(series, ep_num, *a, **k):
    q = episode_queue.get()
    seen["in_queue"] = any(x["id"] == h["id"] for x in q["items"])
    seen["now"] = [(p["ep_num"], p["from_queue"]) for p in episode_queue.being_made()]
    return real_build2(series, ep_num, *a, **k)


with patch.object(tts, "synthesize_lines", side_effect=fake_lines),         patch.object(series_engine.visuals, "generate_character_avatar", return_value=None),         patch.object(production, "build_episode", side_effect=watch_build):
    series_engine.start_episode_production(sid, h["ep_num"], script("Six", "A knock at the window."))
    for _ in range(600):
        if series_engine.get_production_status(sid, h["ep_num"]).get("status") == "completed":
            break
        time.sleep(0.5)
check("a queued episode started by hand leaves the queue", not seen["in_queue"])
check("the 'being made now' list has it, marked as started by hand", (h["ep_num"], False) in seen["now"])
q = episode_queue.get()
check("made by hand, the queue has nothing left to make", q["waiting"] == 0 and not any(x["id"] == h["id"] for x in q["items"]))
# an episode finished by hand while the queue was not looking (e.g. older code): made, not made again
k = episode_queue.add(sid, script("Seven", "The end."))["item"]
memory.add_episode(sid, {"episode_num": k["ep_num"], "status": "completed", "title": "Seven", "script": []})
q = episode_queue.get()
check("a queued episode already made is marked made at once", next(x for x in q["items"] if x["id"] == k["id"])["state"] == "done")
check("Start then has nothing to make", not episode_queue.start()["ok"])
check("nothing is being made afterwards", episode_queue.being_made() == [])
# an episode stopped outside the queue shows up in interrupted_episodes(); waiting/completed ones do not
d99 = series_engine._ep_dir(sid, 99)
d99.mkdir(parents=True, exist_ok=True)
(d99 / "script.json").write_text(json.dumps(script("Ninety-nine, paused", "A pause.")), encoding="utf-8")
intr = episode_queue.interrupted_episodes()
check("interrupted episode outside queue is listed",
      any(x["ep_num"] == 99 and x["title"] == "Ninety-nine, paused" for x in intr)
      and not any(x["ep_num"] == 2 for x in intr))
w_item = episode_queue.add(sid, script("Eight", "Waiting in queue."))["item"]
check("waiting episode in queue is not duplicated in interrupted_episodes",
      not any(x["ep_num"] == w_item["ep_num"] for x in episode_queue.interrupted_episodes()))
episode_queue.remove(w_item["id"])
print("ALL PASS")
