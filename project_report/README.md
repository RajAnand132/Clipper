# Clipper — Master Project Report Index

Welcome to the comprehensive technical documentation and project report for **Clipper** (formerly PeakCut).

---

## Table of Contents

| Chapter | Document | Description | Key Topics |
| :---: | :--- | :--- | :--- |
| **01** | [01_PROJECT_OVERVIEW.md](01_PROJECT_OVERVIEW.md) | **Executive Overview & Value Proposition** | What Clipper is, target audience, core capabilities, competitive comparison with OpusClip/Klap. |
| **02** | [02_USER_GUIDE.md](02_USER_GUIDE.md) | **Setup Guide, Operational Manual & User Guide** | Setting up a new computer (`setup.bat`, `fetch_assets`, every download link), starting it (`start.bat`, `start.bat dev`, F5), moving to a new laptop, web UI walkthrough, AI configuration, publishing, AI Studio, troubleshooting. |
| **03** | [03_SYSTEM_ARCHITECTURE.md](03_SYSTEM_ARCHITECTURE.md) | **System Architecture & Technical Design** | Micro-kernel design, tech stack matrix, module-by-module breakdown, sequence diagrams, database ERD. |
| **04** | [04_PIPELINE_AND_ALGORITHMS.md](04_PIPELINE_AND_ALGORITHMS.md) | **Pipeline & Algorithm Deep-Dive** | Offline ASR (`sherpa-onnx`), Virality scoring formula, gaming facecam CV detection, live stream buffer, FFmpeg compositor. |
| **05** | [05_ENHANCEMENT_ROADMAP.md](05_ENHANCEMENT_ROADMAP.md) | **Local Enhancement Roadmap** | Clipping: Hormozi/MrBeast subtitles, auto-emojis, long-video map-reduce, GPU acceleration (NVENC), active speaker tracking. AI Studio: Stages 5b–7, plans 15–16. |
| **06** | [06_AI_STUDIO.md](06_AI_STUDIO.md) | **AI Studio: 3D Animated Series** | From idea to episode (Mermaid diagrams), Pitch Sets, Multi-Drafts & Health Gate, Parallel Production Queue, the Director, Vaults, 3D Engine & Backend Modules, tests, plan status. |
| **07** | [07_SETUP_AND_ASSETS.md](07_SETUP_AND_ASSETS.md) | **Setup System & Downloaded Assets** | `setup.bat` / `start.bat`, `fetch_assets` groups with every link and licence, safe downloads, the `data/` folder, adding a new download. |
| **08** | [08_STARTING_FROM_SCRATCH.md](08_STARTING_FROM_SCRATCH.md) | **Starting From Scratch: Complete Setup & First-Run Guide** | Step-by-step zero-to-first-output checklist, prerequisites, `.env` & AI keys, `fetch_assets status`, test suite, first clip & first 3D episode walkthrough. |
| **09** | [09_AUDIO_VOICES_AND_LIPSYNC.md](09_AUDIO_VOICES_AND_LIPSYNC.md) | **Audio, Voices, Lip-Sync, Music & Sound Effects** | Edge Neural / Piper / Kokoro TTS, `directions.py` stage-cue stripping, Rhubarb viseme lip-sync, 247 FreePD music tracks, 349 ambient beds, 39 Kenney SFX. |
| **10** | [10_HOW_TO_START_GUIDE.md](10_HOW_TO_START_GUIDE.md) | **How to Start: New Show to Approved Episode** | Every pre-production step with Mermaid diagrams: market, own idea, blueprint, Show Recipe, ideas, Create, Character Vault, pitches, script, acting, Script Review, the Ready check, Approve; plus a log of process changes. |

The engineering plans (one per feature, with their status) are in [`../planning/`](../planning/README.md).

---

## Quick Reference & Commands

### Setting up a new computer (once)
Install Python 3.10+, Git, FFmpeg and Chrome/Edge first ([02_USER_GUIDE.md, section 1](02_USER_GUIDE.md)), then:
```cmd
git clone https://github.com/RajAnand132/Clipper.git C:\Clipper
cd C:\Clipper
setup.bat
```
`setup.bat` makes the `.venv` Python environment, installs `requirements.txt`, and runs
`python -m studio.fetch_assets`, which downloads every model and library (about 6 GB; about 5 GB downloaded) and checks FFmpeg and
Chrome. Mac/Linux: `sh setup.sh`. Full list of downloads and links: [02_USER_GUIDE.md, section 2.1](02_USER_GUIDE.md).

### Checking what is installed
```cmd
.\.venv\Scripts\python -m studio.fetch_assets status
```

### Starting the project
```cmd
# The normal way: starts the server and opens the browser
start.bat

# While changing code: restarts by itself when a file changes
start.bat dev

# The plain command
.\.venv\Scripts\python -m studio.server
```

### Accessing the Web Dashboard
Open your browser to:
```
http://127.0.0.1:8765
```

### Running the tests
```cmd
.\.venv\Scripts\python tests\run.py
.\.venv\Scripts\python tests\test_story.py
.\.venv\Scripts\python tests\test_anim3d.py
```

---

## What Has Been Developed (status on 2 December 2026)

### Clipping (the original Clipper)
Clips from any video or live stream: offline speech to text, AI picking the moments, vertical 9:16 renders with
word-by-word captions and hooks, facecam layouts for gaming, creator workspaces, and posting to YouTube, Instagram
and TikTok.

### AI Studio: 3D animated series
A whole 3D animated episode (Hindi or English) made on this laptop for free, from a story idea:

| Area | What is built |
| :--- | :--- |
| **Series & ideas** | Series with a format and a 3D look (cinematic or toon); AI ideas and cast suggestions; up to 6 characters in a scene. |
| **Characters** | Designed once and kept in the character vault, each with a chosen voice (Edge voices; Kokoro as an extra option). |
| **Script** | Written scene by scene by the AI, with short scenes lengthened; no silent fallback to a template when the AI fails. |
| **Acting** | A second AI step writes who does what at which word, the camera, and reactions; shown as acting chips under each line. |
| **Places** | 57 place kits (jungle, river, village, city, airport, market, school, castle, ship, space...) built from 1,900 free 3D models; kept in the location vault, with pictures. |
| **Things** | The Prop Vault: a library model, a built-in one, or an AI design from shapes; things hang on trees, sit in hands, stay where they were left between scenes. |
| **Actions** | Walk in/out (also through doors), pick, hold, put, give, eat, peel, throw, open, push, sit, sleep, clap, fall, hide, climb, run, board a boat and row, point, hug, look. |
| **Camera** | Shots follow who is talking and what is named; reaction shots; no talking shot longer than 6.5 s; narration shots. |
| **Time & mood** | Night falls, evening, morning, "a few days later" (fade), "suddenly" (camera jolt), from the narration. |
| **What's on screen** | For every scene of a made episode: everything the lines mention, shown or not, and why (🔎 button on each episode); missing things are designed and missing actions learned and acted before the episode is made. |
| **Bodies & journeys** | Elbows and knees on every character (sitting with shins down, eating with the hand at the mouth, recorded movements with real bends), squash and stretch on jumps; "they set off towards the mountain": a road to the far place, the cast walking it together, the camera travelling with them. |
| **Living scenes** | Grass that ripples in the wind, sun rays in the low sun, lanterns that light up as night falls, people strolling in towns, hens, birds, fish; eyelids, blinking, eyes that follow the speaker, tails, ears, capes and ponytails that sway; dropped balls that roll. |
| **Sound** | Voices, several music versions per scene, sound effects from words and actions. |
| **Making it** | Scenes rendered in a headless browser, joined with captions; a stopped production resumes where it stopped. |
| **Setup** | `setup.bat` / `start.bat` and one download command (`studio.fetch_assets`) for every model and library. |

### What comes next
The order of work is **[planning/00_ROADMAP.md](../planning/00_ROADMAP.md)**: every plan's left-over pieces placed
in one order, so nothing is scattered.

| Step | What |
| :--- | :--- |
| **1. Living scenes** (built) | Flowing water and waterfalls, town traffic with headlights and a traffic signal, characters riding vehicles (car, auto, bus, tractor, cart, scooter, bicycle), wind in the grass, sun rays, lanterns that light as night falls, eyelids and eyes that follow the speaker, tails and ears that sway, people strolling, birds, hens, fish |
| **2. Better bodies and journeys** (built) | Elbows and knees, squash and stretch, roads to the destination with moving cameras |
| **3. The check** (built) | "What's on screen" per scene (the full test episode made and checked) |
| **4. Faster making** (built) | One video encoder for every step (Quick Sync here: encodes 1.9× faster), next scene's voices made while one is drawn, ⏹ Stop that keeps everything, time left per kind of episode, the 🌙 overnight queue |
| **5. Ideas and show recipes** (built) | The 🧪 Show Recipe (genre, world, flavour, audience, look, telling) that the whole show follows; ideas from many worlds with their places and their own recipe; pitches as full story plans (story, roles, scene-by-scene outline) kept in sets that never get lost; the story so far kept between episodes (or standalone episodes); ✏️ Show settings to change anything later; 3 new formats; all 57 places in the picker; things in baskets and on tables; absent characters in thought bubbles; the 📦 Things page; no AI call until you ask. **Added 3 December:** New Show places and 📋 Copy AI prompt (a free AI writes the plan); the 📚 Story plan, your own stories beside the AI's pitch sets, grown with a free AI (no AI call) and tagged with the episode each became; 🎧 Listen to a story before you choose it. **Added 4 December:** one real "next episode" number everywhere, even while an episode is being made; the Story plan works as a queue (the first story not yet made is up next, whichever way the last episode was made); made stories stay in the list, locked, with ✅ Made or ⏳ In production; 📄 Open script on the tag; one ideas button; adding scenes removed (✨ AI Write Scene fixed); "Getting ready" steps shown before Scene 1 |
| **6. Realistic episodes** (built 1 December — open items in [plan 20](../planning/20_REALISTIC_EPISODES.md) section 6) | Film-like camera and natural acting, entrances that change, named things clearly seen, the sky following the words, actions acted not spoken, animals that sound and move like animals, music of every kind, real skies and textures and sound effects, YouTube-safe episodes; nobody walking through anybody or any thing, natural walking, the whole head in close shots (4 December, [plan 21](../planning/21_DEPTH_VARIETY_AND_GPU.md) part 0); people at different depths, and characters with their own build, face, hair and clothes, living objects, no two alike in a show (4 December, plan 21 parts 1 and 2) |
| **7. Publishing** | 3–5 shorts per episode, thumbnails, full episodes on YouTube with a playlist |
| **8. Workbench** | Live 3D preview in Script Review, splitting the biggest files, optional Blender hero episodes |

---

### Git Fork Synchronization Strategy
To keep your customized code safely isolated from upstream changes:
1. Always work on the **`develop`** branch:
   ```bash
   git checkout develop
   ```
2. Keep the **`main`** branch completely clean.
3. When syncing upstream updates:
   ```bash
   git checkout main
   git pull origin main
   git checkout develop
   git merge main
   ```
