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
| **06** | [06_AI_STUDIO.md](06_AI_STUDIO.md) | **AI Studio: 3D Animated Series** | From idea to episode, the Director, the vaults (characters, places, things), what can be acted out, the 3D engine, tests, plan status. |
| **07** | [07_SETUP_AND_ASSETS.md](07_SETUP_AND_ASSETS.md) | **Setup System & Downloaded Assets** | `setup.bat` / `start.bat`, `fetch_assets` groups with every link and licence, safe downloads, the `data/` folder, adding a new download. |

The engineering plans (one per feature, with their status) are in [`../planning/`](../planning/README.md).

---

## Quick Reference & Commands

### Setting up a new computer (once)
Install Python 3.10+, Git, FFmpeg and Chrome/Edge first ([02_USER_GUIDE.md, section 1](02_USER_GUIDE.md)), then:
```cmd
git clone <this repository> C:\peakcut
cd C:\peakcut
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

## What Has Been Developed (status on 29 November 2026)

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
| **5. Ideas and show recipes** (built) | The 🧪 Show Recipe (genre, world, flavour, audience, look, telling) that the whole show follows; ideas from many worlds with their places and their own recipe; pitches as full story plans (story, roles, scene-by-scene outline) kept in sets that never get lost; the story so far kept between episodes (or standalone episodes); ✏️ Show settings to change anything later; 3 new formats; all 57 places in the picker; things in baskets and on tables; absent characters in thought bubbles; the 📦 Things page; no AI call until you ask |
| **6. Realistic episodes** (built 1 December — open items in [plan 20](../planning/20_REALISTIC_EPISODES.md) section 6) | Film-like camera and natural acting, entrances that change, named things clearly seen, the sky following the words, actions acted not spoken, animals that sound and move like animals, music of every kind, real skies and textures and sound effects, YouTube-safe episodes |
| **7. Publishing** | 3–5 shorts per episode, thumbnails, full episodes on YouTube with a playlist |
| **8. Workbench** | Live 3D preview in Script Review, splitting the biggest files, optional Blender hero episodes |

--- | :--- | :--- |
| **Stage 5b** (built) | **Motion Vault:** any action the script names is learned once and kept: built-in actions first, then learned ones, then 135 recorded movements (Quaternius, CMU), then designed by the AI (automatic, no page); new kinds of places designed once and kept. | [plan 14](../planning/14_SHOW_WHAT_IS_SAID.md), [plan 17](../planning/17_MOTION_VAULT.md) |
| **Stage 6** | Living scenes: wind, background people and animals, lighting, tails and ears moving. | plan 14 |
| **Stage 7** | "What's on screen" check per scene, and a full new test episode. | plan 14 |
| **Step 5** (built) | Ideas of every kind (genres, worlds, places) and Show Recipes (one clear way to make a show). | [plan 15](../planning/15_IDEAS_OF_EVERY_KIND.md), [plan 16](../planning/16_SHOW_RECIPES.md) |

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
