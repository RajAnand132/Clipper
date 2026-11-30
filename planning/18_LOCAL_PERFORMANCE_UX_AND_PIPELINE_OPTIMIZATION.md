# Engineering Plan 18 — Local Performance, Pipeline Optimization, Audio/UX & Publishing Flywheel

> **Plan ID**: `PLAN-18`  
> **Status**: **In progress**: Phases 1, 2 and 5 **built in roadmap Step 4 (30 November)**; the rest proposed (100% local & free enhancements; excludes Multi-Key / Local LLM from Plan 13)  
> **Roadmap**: Phases 1, 2 and 5 built in Step 4; Phase 3.1 built in Step 5 (all 57 kits in the picker); Phase 4 in Step 6; Phase 6 in Step 7; Phases 3.2–3.3 in Step 8 (see [00_ROADMAP.md](00_ROADMAP.md)).
> **Works with**: Plan 02 (hardware encoding), Plan 07 (Hindi typography/voice), Plan 09/19 (3D runtime & cinema), Plan 10 (progress), Plan 12 (sets)  
> **Modules**: `studio/media.py`, `studio/anim3d/worker.py`, `studio/production.py`, `studio/concat.py`, `studio/tts.py`, `studio/progress.py`, `studio/series.py`, `studio/posting.py`, `studio/server.py`, `web/index.html`, `web/studio3d/render.html`, `studio/fonts/`  
> **Estimated Effort**: 5–7 Days (independent shippable phases)

---

## 1. Goal & Local/Free Guarantee

Every enhancement in this plan is **100% local or free** and verified against the current codebase and local Windows environment (`PIL`, `numpy`, `websockets`, `edge_tts`, `sherpa_onnx`, `ffmpeg` with `libx264` + `h264_qsv` / `h264_nvenc` / `h264_amf`, and headless Chrome/Edge WebGL):

- **No paid APIs or external GPU servers required** (Multi-Key pooling and Local LLM fallback are intentionally deferred to Plan 13 for later).
- **2 GB VRAM / integrated-GPU safe** (`Intel UHD 620` / `MX110` class hardware).
- **Complements Plans 15–17** without duplicating them: Plans 15–17 cover unbounded Ideas, Show Recipes, and 3D character rigging/movement/HDRIs/CC0 SFX; Plan 18 covers **encode speed, 3D frame-pipe efficiency, UI/set sync, live 3D preview, offline voice FX & Hindi typography, batch queue/cancel, zero-ASR multi-shorts + 16:9 publishing, and modularizing `server.py` / `index.html`**.

---

## 2. Architecture & Workstreams

### Phase 1 — Unified Hardware Video Encoder & Parallel Scene Finishing · **built in Step 4**
> **What was built (30 November)**: `studio/media.py` `video_encoder()` / `venc()` / `encode()`, used by
> `production.py`, `concat.py`, `visuals.py` and `anim3d/worker.py`; a hardware encode that fails is redone on the
> processor, which is then used until restart. This laptop: Quick Sync works, NVENC needs a newer driver, no AMF.
> Measured: encode-heavy steps 1.9× faster (7.5 s → 4.0 s), a 3D scene about 5% (41.7 s → 39.7 s). Overlap: the next
> scene's voices are made while a scene is drawn (`production.voices_ahead`). Finishing scene N−1 alongside was left
> out on purpose: one browser already fills the processor and graphics chip (two browsers: 104 s vs 90 s for one).
> `jobs.py` (the clipping side) keeps its own encoder choice.

1. **Shared `_get_video_encoder()` in `studio/media.py`**:
   - Currently only `studio/render.py` probes `h264_qsv`; `production.py`, `concat.py`, `anim3d/worker.py`, `visuals.py`, and `jobs.py` hardcode CPU `libx264`.
   - Extract a single cached probe in `studio/media.py` that tests `h264_qsv` (Intel Quick Sync, works on Intel UHD 620) → `h264_nvenc` (only if hardware actually initializes on a 2-frame dummy encode) → `h264_amf` → safe `libx264` fallback.
   - Wire into `production.py`, `concat.py`, `anim3d/worker.py`, and `visuals.py` (with `PEAKCUT_FFMPEG_ENCODER=libx264` override).
2. **Overlap Voice/Finishing with 3D WebGL Rendering**:
   - While Chrome renders Scene $N$, pre-synthesize TTS + prepare Scene $N+1$ (`tts.py`, `sfx.py`) and finish completed Scene $N-1$ (`production.py`), gated by `studio/load.py` so CPU/RAM stays within safe limits.

### Phase 2 — Faster 3D Frame Pipe (`anim3d/worker.py` + `web/studio3d/`) · **built in Step 4**
> **What was built (30 November)**: each frame is handed to ffmpeg while the browser draws the next one (no waiting
> on the pipe), with one shared progress count; several browsers per scene can be set (`PEAKCUT_3D_BROWSERS`,
> default 1). Measured per frame in the browser: about 85 ms drawing, 33 ms finishing effects, 42 ms JPEG, plus
> 50–70 ms transfer. Batches of frames and a lighter JPEG were tried and gave no gain, so they were not kept; the
> drawing itself is the limit on a 2 GB card.

1. **Cut Base64 Overhead in `worker.py`**:
   - Currently every frame calls `window.renderAt(t)` → `canvas.toDataURL()` → base64 string over DevTools WebSocket → `base64.b64decode()` → `ffmpeg` `image2pipe`.
   - Switch to JPEG data-URL at quality `0.95` (or raw binary/WebGL pixel readback where faster) for intermediate `image2pipe` capture, cutting JSON payload size and decode CPU per frame while keeping 150-frame chunked resume identical.

### Phase 3 — UI Sync, Embedded Live 3D Preview & Modularization
1. **Sync All 57 Set Kits to `web/index.html`**:
   - `studio/anim3d/sets.py` already has 57 kits, while `SER_KITS` in `web/index.html` only lists 47. Expose all 57 kits in the Series UI.
2. **Embedded Live 3D Scene Scrubber in Script Review**:
   - Embed `web/studio3d/render.html` in an `<iframe>` / canvas panel inside Script Review so creators can scrub the scene timeline (`renderAt(t)`), check camera angles, and verify blocking in real time at 30–60 fps before launching headless rendering.
3. **Incremental Split of `studio/server.py` (~150 KB) & `web/index.html` (~990 KB)**:
   - Extract `studio/routes/` (`auth.py`, `jobs.py`, `series.py`, `posting.py`, `admin.py`) imported by `studio/server.py` (preserving all existing URLs and tests).
   - Split inline `<script>` / `<style>` sections of `web/index.html` into static files under `web/js/` and `web/css/` served by the existing static handler.
4. **Look-Only Series Studio UI Polish & Local UI Assets (Roadmap Step 8)**:
   - Apply the cleaner visual design (sleeker header, visual 7-scene render grid, compact scene/vault/episode cards) while keeping all existing functionality, `data-act` hooks, and tests intact.
   - Bundle **Lucide** icons (ISC) and **Plus Jakarta Sans / Inter** (OFL) locally in `web/vendor/` via `studio/fetch_assets.py` (zero CDN dependence).

### Phase 4 — Offline Voice FX, Hindi Typography & Script Toggle
1. **Offline Kokoro + FFmpeg Character Voice FX (`studio/tts.py`, `studio/kokoro.py`)**:
   - Pair offline `kokoro.py` (`sherpa-onnx`, already installed) and `edge_tts` with lightweight local FFmpeg audio filter presets (`robot`, `cave_echo`, `radio`, `monster`, `child`, `megaphone`) selectable per character in Character Vault.
2. **Bundle Hindi Fonts (OFL), OpenMoji/Twemoji & Subtitle Script Toggle (Roadmap Step 6)**:
   - Add `Modak-Regular.ttf`, `YatraOne-Regular.ttf`, `RozhaOne-Regular.ttf`, and `Kalam-Bold.ttf` to `studio/fonts/` via `fetch_assets.py` alongside `NotoSansDevanagari-Bold.ttf` for genre-matched captions and thumbnails, plus OpenMoji/Twemoji PNGs in `studio/emoji/`.
   - Add a per-series `Devanagari` / `Hinglish` / `Both` subtitle script selector in Series Studio wired to `studio/roman.py`.

### Phase 5 — Production Controls: Clean Cancel, Calibrated ETA & Overnight Batch Queue · **built in Step 4**
> **What was built (30 November)**: ⏹ Stop (the scene ends within seconds, finished pieces, scenes and voices kept;
> "Stopped by you" with Resume / Open the saved script / Queue it); time left from speeds kept per (format, look,
> drawing height) in `render_speed.json`, per scene and for the last steps; the 🌙 overnight queue
> (`studio/episode_queue.py`): one at a time, failures noted and skipped, Stop pauses it, free-disk check before
> each, cleanup after each, survives a restart (comes back paused). Tests: `tests/test_progress.py`,
> `tests/test_queue.py`, `tests/test_speed.py`.

1. **Clean Cancel Preserving Checkpoints (`studio/progress.py`, `studio/production.py`)**:
   - Add a Cancel button in the Production panel that terminates active FFmpeg/Chrome child processes cleanly while keeping completed scenes and 150-frame 3D chunks intact for instant resume.
2. **Per-`(format, render_style, height)` ETA Calibration**:
   - Store measured speeds per `(format, render_style, height)` in `render_speed.json` so `toon` vs `real` and `720p` vs `1080p` ETAs are accurate.
3. **Overnight Season Batch Queue**:
   - Allow queuing multiple approved episodes (`Ep N`, `Ep N+1`, `Ep N+2`) to render sequentially overnight, running `cleanup_episode_intermediates()` after each episode to protect disk space.

### Phase 6 — Zero-ASR 3–5 Shorts Flywheel, Local Thumbnails & 16:9 Publishing
1. **Zero-ASR 3–5 Shorts Auto-Flywheel (`studio/series.py`, `studio/brain.py`, `studio/render.py`)**:
   - Pass `episode_XXX_master.mp4` + exact `tts.py` `all_words` timestamps directly into `brain.find_clips()` and `render.render_clip()` (skipping ASR completely) to generate 3–5 teaser shorts with a procedural *"Watch Full Episode"* end-card.
2. **Local 16:9 Thumbnail Generator (`PIL`)**:
   - Extract the peak-action frame from `anim3d/worker.py` and composite bold Hindi/English episode title text via `Pillow` (already installed) into `episode_XXX_thumb.jpg`.
3. **16:9 Full-Episode YouTube Upload & Auto-Playlist (`studio/posting.py`)**:
   - Support uploading 16:9 `master.mp4` (without `#Shorts`) + custom thumbnail and auto-adding finished episodes to the series' YouTube playlist via existing OAuth.

---

## 3. Verification Protocol

- `python tests/run.py` (all existing offline tests pass with zero regressions).
- Hardware encoder probe test verifying `h264_qsv` / fallback behavior on local `ffmpeg`.
- End-to-end 2-scene test episode: verify live preview in `render.html`, clean cancel + chunk resume, 3–5 zero-ASR teaser shorts, and `episode_XXX_thumb.jpg` output.
