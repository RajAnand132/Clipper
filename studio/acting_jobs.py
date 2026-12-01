"""The acting of kept scripts, written on the server in the background (Script Review).

After a script is written, each of its scenes needs its acting: what everyone does, the camera, the things in the
place (studio/storyteller.py write_acting, one AI request per scene). It used to be asked for by the page, so it
stopped when the tab was closed or another script was opened. Here it is a small queue on the server instead:

- two scenes are written at a time (more at once made long Hindi scenes run out of time);
- each scene is tried up to 3 times, a few seconds apart; after that it is marked "failed" with the reason, in its
  kept script, and the card in Script Review offers to try again;
- every answer goes into the kept script the moment it arrives (studio/drafts.py keep), so nothing paid for is lost,
  and the page is told something changed (ctx.bump), so the counts on the cards move by themselves;
- scenes still waiting when PeakCut stopped are marked "queued" in the file and taken up again at the next start
  (resume_all), so a restart never leaves a script half done.
"""
from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger("peakcut.acting_jobs")

TRIES = 3
AT_ONCE = 2
PAUSE = 4.0   # seconds before a scene that failed is tried again

_lock = threading.Lock()
_wake = threading.Condition(_lock)
_jobs: list = []          # [{"sid", "did", "idx", "tries", "uid", "not_before"}]
_running: set = set()     # (sid, did, idx) being written now
_workers: list = []


def busy(sid: str, did: str) -> set:
    """The scenes of a kept script waiting for or being given their acting now."""
    with _lock:
        return {j["idx"] for j in _jobs if j["sid"] == sid and j["did"] == did} | \
               {i for (s, d, i) in _running if s == sid and d == did}


def add(sid: str, did: str, scenes: list | None = None, uid: str | None = None) -> list:
    """Write the acting of these scenes of a kept script (all the ones still without it when none are named).
    Returns the scenes queued."""
    from studio import ctx, drafts
    todo = drafts.missing_acting(sid, did, scenes)
    if not todo:
        return []
    uid = uid or ctx.uid_or_none()
    rec = drafts.get(sid, did) or {}
    sc_all = rec.get("script", {}).get("scenes") or []
    queued = []
    with _lock:
        have = {(j["sid"], j["did"], j["idx"]) for j in _jobs} | _running
        for i in todo:
            if (sid, did, i) in have:
                continue
            _jobs.append({"sid": sid, "did": did, "idx": i, "tries": 0, "uid": uid, "not_before": 0.0})
            queued.append(i)
        _start()
        _wake.notify_all()
    for i in queued:   # marked in the file too: a restart takes them up again
        drafts.mark_scene(sid, did, i, {"_acting": "queued", "_act_error": "", "_act_uid": uid},
                          sent=sc_all[i] if i < len(sc_all) else None)
    _bump(uid)
    return queued


def _start() -> None:
    """(with _lock) the two workers, started once."""
    while len([t for t in _workers if t.is_alive()]) < AT_ONCE:
        t = threading.Thread(target=_work, name="acting-writer", daemon=True)
        _workers.append(t)
        t.start()


def _take():
    with _lock:
        while True:
            now = time.time()
            ready = [j for j in _jobs if j["not_before"] <= now]
            if ready:
                j = ready[0]
                _jobs.remove(j)
                _running.add((j["sid"], j["did"], j["idx"]))
                return j
            wait = min((j["not_before"] for j in _jobs), default=now + 60) - now
            _wake.wait(timeout=max(0.5, min(60.0, wait)))


def _bump(uid) -> None:
    try:
        from studio import ctx
        ctx.bump(uid) if uid else ctx.bump()
    except Exception:  # noqa: BLE001
        pass


def _work() -> None:
    from studio import ctx, drafts, storyteller
    while True:
        j = _take()
        key = (j["sid"], j["did"], j["idx"])
        why, done = "", False
        try:
            rec = drafts.get(j["sid"], j["did"])
            scenes = (rec or {}).get("script", {}).get("scenes") or []
            sc = scenes[j["idx"]] if rec and j["idx"] < len(scenes) else None
            if sc is None or drafts.has_acting(sc):   # gone, or written meanwhile
                done = True
            else:
                with ctx.as_user(j["uid"]):
                    res = storyteller.write_acting(j["sid"], sc)
                if isinstance(res, dict) and not res.get("error"):
                    drafts.keep(j["sid"], "acting", j["idx"], res, sent=sc, did=j["did"])
                    done = True
                else:
                    why = str((res or {}).get("error") or "no usable answer")
        except Exception as e:  # noqa: BLE001
            why = str(e)[:200]
            log.warning("acting for scene %s of %s failed: %s", j["idx"] + 1, j["did"], e)
        with _lock:
            _running.discard(key)
            if not done:
                j["tries"] += 1
                if j["tries"] < TRIES:
                    j["not_before"] = time.time() + PAUSE
                    _jobs.append(j)
                    _wake.notify_all()
        if not done and j["tries"] >= TRIES:
            try:
                rec = drafts.get(j["sid"], j["did"])
                sc = ((rec or {}).get("script", {}).get("scenes") or [None] * (j["idx"] + 1))[j["idx"]]
                drafts.mark_scene(j["sid"], j["did"], j["idx"],
                                  {"_acting": "failed", "_act_error": why or "no answer", "_act_tries": j["tries"]}, sent=sc)
            except Exception as e:  # noqa: BLE001
                log.warning("could not mark scene %s as failed: %s", j["idx"] + 1, e)
        _bump(j["uid"])


def resume_all() -> int:
    """At start: scenes marked "queued" in any kept script (PeakCut stopped while they waited) are taken up again."""
    from studio import config, drafts
    n = 0
    root = config.DATA_DIR / "series"
    if not root.is_dir():
        return 0
    for f in root.glob("*/drafts.json"):
        sid = f.parent.name
        try:
            for it in drafts.listing(sid):
                rec = drafts.get(sid, it["id"]) or {}
                scenes = rec.get("script", {}).get("scenes") or []
                left = [i for i, sc in enumerate(scenes) if isinstance(sc, dict) and sc.get("_acting") == "queued"]
                if left:   # (for whom it was asked: their page is told, their AI use is counted)
                    n += len(add(sid, it["id"], left, uid=scenes[left[0]].get("_act_uid")))
        except Exception as e:  # noqa: BLE001
            log.warning("kept scripts of %s not taken up again: %s", sid, e)
    return n
