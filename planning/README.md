# Clipper — Engineering Planning & Feature Blueprints

Welcome to the **Planning & Engineering Specifications** repository for Clipper.

This directory serves as the single source of truth for all proposed, planned, and approved features, architectural redesigns, and technical blueprints. Whenever we finalize any plan, a dedicated, numbered markdown file is created here with exact specifications, module targets, algorithmic designs, and code-level implementation steps.

---

## The order of work

**[00_ROADMAP.md](00_ROADMAP.md)** is the single order we build in: what is done, what is left, and in which step
each left-over piece of every plan below is built. Start there.

**Where we are (30 November 2026):** roadmap Steps 1–5 are complete and tested (living scenes with water, traffic
and vehicle rides; better bodies and journeys; the "What's on screen" check and a full test episode; faster making with
Stop, time left and the overnight queue; Show Recipes, ideas from many worlds, things in containers, thought bubbles
for absent characters, the Things page, pitches as full story plans kept in sets, and every show setting editable).
**Step 6 (realistic episodes, [plan 20](20_REALISTIC_EPISODES.md)) is built (1 December), and most of its open parts on 2 December; what is still open is in plan 20 section 6.**
**3 December:** New Show places, 📋 Copy AI prompt and the 📚 Story plan (your own stories beside the AI's pitch sets, each tagged with the episode it became) are built and tested ([plan 15](15_IDEAS_OF_EVERY_KIND.md)); next is the final render test.

**4 December:** one next-episode number everywhere, stories waiting in their order, Story plan locks and 📄 Open script, one AI ideas button, ✨ AI Write Scene fixed (adding scenes removed), and a Getting ready list before the first scene.

## Master Plan Registry

| Plan ID | Title | Status | Target Modules | Primary Objective |
| :---: | :--- | :---: | :--- | :--- |
| **01** | [01_DESIGN_AND_VISUAL_ENHANCEMENTS.md](01_DESIGN_AND_VISUAL_ENHANCEMENTS.md) | **Completed** | `studio/templates.py`<br/>`studio/render.py`<br/>`studio/brain.py` | Modern viral captions (Hormozi, MrBeast, One-Word), retention progress bar, auto-emojis, facecam rounded borders, and auto-fade hook cards. |
| **02** | [02_LONG_VIDEO_AND_PERFORMANCE.md](02_LONG_VIDEO_AND_PERFORMANCE.md) | **In Development** (GPU encoder built in roadmap Step 4; two-stage AI reading left, independent) | `studio/transcribe.py`<br/>`studio/jobs.py`<br/>`studio/brain.py`<br/>`studio/render.py` | Chunked map-reduce ASR for 2–4 hour long videos, 2-stage hierarchical LLM analysis, and NVENC/QSV GPU hardware acceleration. |
| **03** | [03_ACTIVE_SPEAKER_TRACKING.md](03_ACTIVE_SPEAKER_TRACKING.md) | **In Development** | `studio/facecam.py`<br/>`studio/render.py` | OpenCV YuNet face detection, VAD speaker correlation, and smooth Exponential Moving Average (EMA) Pan & Scan for podcasts. |
| **04** | [04_MULTI_PLATFORM_DISTRIBUTION.md](04_MULTI_PLATFORM_DISTRIBUTION.md) | **In Development** | `studio/posting.py`<br/>`studio/accounts.py`<br/>`studio/db.py` | Twitter/X video publishing, LinkedIn video publishing, webhook automation (Discord/Slack), and rate limiting. |
| **05** | [05_TEXT_TO_VIDEO_AND_COMPILATION_ENGINE.md](05_TEXT_TO_VIDEO_AND_COMPILATION_ENGINE.md) | **Completed** | `studio/memory.py`<br/>`studio/storyteller.py`<br/>`studio/tts.py`<br/>`studio/visuals.py`<br/>`studio/concat.py`<br/>`web/index.html` | Autonomous 3D Episodic Series, Storyteller & Compilation Engine: AI previous-episode analysis, 3 smart next-episode suggestions, ensemble character memory vault, human-in-the-loop script approval gate, 3D character + background parallax motion, multi-voice neural TTS, and long/short video stitching. |
| **06** | [06_EPISODIC_SERIES_AND_CONTINUITY_ENGINE.md](06_EPISODIC_SERIES_AND_CONTINUITY_ENGINE.md) | **Completed** | `studio/series.py`<br/>`studio/memory.py`<br/>`studio/db.py`<br/>`studio/storyteller.py` | Episodic Series Management, Context Memory across episodes (character consistency, previous episode lore, "Previously On" recaps), and Automated Long-to-Short Cross-Repurposing flywheel. |
| **07** | [07_HINDI_LANGUAGE_MODELS_AND_ORGANIC_VOICE.md](07_HINDI_LANGUAGE_MODELS_AND_ORGANIC_VOICE.md) | **Completed** | `studio/hindi.py`<br/>`studio/tts.py`<br/>`studio/roman.py`<br/>`studio/brain.py` | Organic Conversational Hindi & Hinglish scriptwriting, Indian Neural Voices (`hi-IN-MadhurNeural`, `hi-IN-SwaraNeural`), cartoon pitch modulation, and Devanagari bubble fonts (`Modak`). |
| **08** | [08_UNIVERSAL_VIDEO_GENERATION_ENGINE.md](08_UNIVERSAL_VIDEO_GENERATION_ENGINE.md) | **In Development** (GPU encoder built in roadmap Step 4) | `studio/formats.py`<br/>`studio/providers.py`<br/>`studio/production.py`<br/>`studio/soundtrack.py` | Any kind of video from a prompt: 20 format recipes (horror, anime, 2D, 3D, documentary...), pluggable image/motion providers (Pollinations, OpenAI-compatible, ComfyUI), multi-speaker multi-shot scenes, colour grades, music & ambience mixing, scene caching. |
| **09** | [09_REAL_3D_ANIMATION_ENGINE.md](09_REAL_3D_ANIMATION_ENGINE.md) | **In Development** | `studio/anim3d/`<br/>`web/studio3d/`<br/>`tools/blender/` | Real animated episodes: rigged 3D characters that walk, talk (lip-sync), emote and act in 3D sets, with an auto camera. One scene file, rendered by Three.js (free, fast, live preview) or Blender (premium). |
| **10** | [10_PRODUCTION_PROGRESS.md](10_PRODUCTION_PROGRESS.md) | **Completed** (Stop, time left per format/look/height and the overnight queue added in roadmap Step 4) | `studio/progress.py`<br/>`studio/production.py`<br/>`studio/series.py`<br/>`web/index.html` | Episode production panel: every scene and final step with its own progress, elapsed and time-left timers, render time kept per episode, survives reloads, resume after a restart; faster, smaller 3D finishing; ⏹ Stop that keeps everything finished, time left per kind of episode, and the 🌙 overnight queue. |
| **11** | [11_SOUND_AND_STORY_VISUALS.md](11_SOUND_AND_STORY_VISUALS.md) | **In Development** | `studio/soundtrack.py`<br/>`studio/sfx.py`<br/>`studio/anim3d/`<br/>`web/studio3d/` | Theme music per format and per scene with stingers, sound effects, and story visuals: things talked about appear on screen (in the set, in a thought bubble, as a cut-in or a card) at the exact word. |
| **12** | [12_SETS_AND_ENVIRONMENTS.md](12_SETS_AND_ENVIRONMENTS.md) | **Completed** | `studio/anim3d/sets.py`<br/>`studio/anim3d/director.py`<br/>`web/studio3d/` | Backgrounds that fit every scene: the script describes each set (place, era, culture, time, weather, landmarks), ~40 modular set kits, real skies and light, depth and atmosphere, and a Location Vault so returning places look the same. |
| **13** | [13_MULTIPLE_AI_KEYS.md](13_MULTIPLE_AI_KEYS.md) | **Proposed** | `studio/ai.py`<br/>`studio/usage.py`<br/>`studio/brain.py`<br/>`web/index.html` | Several AI keys in a pool: each call uses the first key fit for it, a key that hits a limit rests and the next is used at once, refused keys are shown, usage per key, and a warning when keys share one project's quota. |
| **14** | [14_SHOW_WHAT_IS_SAID.md](14_SHOW_WHAT_IS_SAID.md) | **In Development** (Stages 1–7, 5b built; vehicle rides and 13 everyday hand-made actions added 30 November; the Stage 4 leftovers built in roadmap Step 5) | `studio/anim3d/`<br/>`studio/storyteller.py`<br/>`studio/memory.py`<br/>`web/studio3d/` | Anything a line or the narrator names is shown (any thing, with its colour, number and place, kept in a Prop Vault), the narrator's words are acted out, the camera goes to whoever is named, living detailed sets, and a "What's on screen" check per scene. |
| **15** | [15_IDEAS_OF_EVERY_KIND.md](15_IDEAS_OF_EVERY_KIND.md) | **Built** (roadmap Step 5, 30 November; Story plan 3 December) | `studio/concepts.py`<br/>`studio/storyteller.py`<br/>`studio/episode_plan.py`<br/>`studio/formats.py`<br/>`studio/memory.py`<br/>`web/index.html` | Unbounded AI ideas of every kind (future, past+future mashups, sports/cricket, CID/detective, AI, space, current affairs), cross-series anti-repetition, full series context in locations/scene prompts, and deep genre-authentic scripting with episode-to-episode continuity ledgers. |
| **16** | [16_SHOW_RECIPES.md](16_SHOW_RECIPES.md) | **Built** (roadmap Step 5, 30 November; the 5 tabs kept) | `studio/recipes.py`<br/> `studio/formats.py`<br/>`studio/concepts.py`<br/>`studio/storyteller.py`<br/>`studio/anim3d/`<br/>`web/index.html` | One clear way to make a show: a Show Recipe of 6 choices (Genre, World, Flavour, Audience, Look, Telling) that drives story, places, characters, voices, music and look; a 3-step New Show flow with complete show cards; the series page in 3 tabs (Episodes with Idea → Script → Make → Watch, World, Recipe); formats kept as presets. |
| **17** | [17_MOTION_VAULT.md](17_MOTION_VAULT.md) | **Completed** (as plan 14 Stage 5b; 135 recorded movements since 30 November, drivers steer) | `studio/anim3d/motions.py`<br/>`studio/anim3d/acting.py`<br/>`web/studio3d/motion.js`<br/>`tools/import_motions.py`<br/>`web/index.html` | Any action, learned once and kept: built-in actions first, then the Motion Vault, then a free motion-capture library mapped onto the characters' joints, then an AI-designed movement; every new one is saved and reused, with a Movements page to see, redo or delete them. |
| **18** | [18_LOCAL_PERFORMANCE_UX_AND_PIPELINE_OPTIMIZATION.md](18_LOCAL_PERFORMANCE_UX_AND_PIPELINE_OPTIMIZATION.md) | **In Development** (Phases 1, 2, 5 built in roadmap Step 4; the rest in Steps 5–8) | `studio/media.py`<br/>`studio/anim3d/worker.py`<br/>`studio/production.py`<br/>`studio/tts.py`<br/>`studio/progress.py`<br/>`studio/posting.py`<br/>`studio/server.py`<br/>`web/index.html` | 100% local & free performance, UX, audio, and publishing upgrades (excluding Multi-Key/Local LLM): unified hardware GPU encoder (`h264_qsv`/fallback), overlapped scene finishing, faster 3D frame pipe, 57-kit UI sync + embedded WebGL live preview + look-only Series Studio UI polish (with local Lucide/font assets), offline Kokoro + FFmpeg voice FX + Hindi fonts (`Modak`, `YatraOne`, `RozhaOne`, `Kalam`) + OpenMoji, clean cancel + overnight batch queue, zero-ASR 3–5 shorts flywheel + PIL thumbnails + 16:9 YouTube playlist upload, and modularizing `server.py`/`index.html`. |
| **19** | [19_LOCAL_CINEMA_AND_ANIMATION_UPGRADE.md](19_LOCAL_CINEMA_AND_ANIMATION_UPGRADE.md) | **In Development** (Steps 1–2 parts built, plus moving water, town traffic, headlights and a traffic signal; rigged characters later, when asked; the rest in roadmap Steps 6, 8) | `web/studio3d/runtime.js`<br/>`web/studio3d/sets.js`<br/>`web/studio3d/story.js`<br/>`web/studio3d/post.js`<br/>`studio/anim3d/blocking.py`<br/>`studio/anim3d/director.py`<br/>`studio/sfx.py`<br/>`studio/tts.py`<br/>`studio/fetch_assets.py` | 100% local & offline cinema upgrade (2 GB VRAM friendly): articulated 2-joint limbs, eyelids/pupil tracking & secondary motion, continuous roads toward destinations, journey mode + `track_side`/`track_lead`/`track_dest` moving cameras, hand-attached prop pickup, `InstancedMesh` grass, bounce physics, `AnimationMixer` (Quaternius/Mixamo `.glb`), Poly Haven `1K` HDRIs/PBR, Kenney/Freesound CC0 Foley SFX + FreePD music via `fetch_assets.py`, and FFmpeg voice FX. |
| **20** | [20_REALISTIC_EPISODES.md](20_REALISTIC_EPISODES.md) | **Built** (roadmap Step 6, 1–2 December; the few open items in its section 6) | `studio/anim3d/`<br/>`web/studio3d/`<br/>`studio/soundtrack.py`<br/>`studio/sfx.py`<br/>`studio/fetch_assets.py` | Realistic episodes: film-like camera, natural acting, changing entrances, named things clearly seen, the sky following the words, actions acted not spoken, real animal sounds and movement, music of every kind, real skies and surfaces, YouTube-safe episodes, and a check per scene. |
| **21** | [21_DEPTH_VARIETY_AND_GPU.md](21_DEPTH_VARIETY_AND_GPU.md) | **Parts 0–2 built** (4 December): Episode 1's fixes (no walking through people or things, natural walking, the camera, holding things); depth staging (plan 20 B6: six layouts, the speaker in front, stepping forward for a line); character variety (builds, faces, hair, Indian and everyday clothes, living objects, no two alike in a show). **Waiting for the owner's decision:** the GPU kept free while rendering | `studio/anim3d/blocking.py`<br/>`studio/anim3d/director.py`<br/>`web/studio3d/runtime.js`<br/>`studio/anim3d/characters.py`<br/>`web/index.html` |

---

## Status Definitions

- **Draft**: Feature design is drafted and open for discussion and refinement.
- **Approved**: Technical design is finalized and ready for development.
- **In Development**: Feature is actively being implemented on the `develop` branch.
- **Completed**: Feature is merged, tested, and running in production.

---

## Plan Document Standard Format

Every plan document in this folder follows a rigorous engineering blueprint:

1. **Executive Summary & Goals**: What the feature does and why it matters.
2. **Architecture & Visual Workflow**: Mermaid diagrams illustrating dataflow and component interaction.
3. **Module Touchpoints**: Exact list of files and classes affected.
4. **Algorithmic & Mathematical Models**: Exact formulas, ASS subtitle tags, or FFmpeg filtergraphs.
5. **Step-by-Step Implementation Checklist**: Concrete tasks with code snippets.
6. **Verification & Testing Protocol**: Commands to validate the changes without regressions.
