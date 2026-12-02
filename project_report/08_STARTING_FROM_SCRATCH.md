# Clipper — Starting From Scratch: Complete Setup & First-Run Guide

This guide walks through everything needed to set up **Clipper (PeakCut)** on a brand-new computer from scratch, configure AI providers and environment variables, verify all downloaded models and tests, and produce your first short clip and first 3D animated episode.

---

## Setup & First-Run Flow

```mermaid
flowchart TD
    A["1. Install System Tools\nPython 3.10+, Git, FFmpeg, Chrome or Edge"] --> B["2. Clone Repo and Run setup.bat\nCreates .venv, installs pip packages, runs fetch_assets"]
    B --> C["3. Verify Assets\npython -m studio.fetch_assets status"]
    C --> D["4. Configure .env\nAI Provider Key + Optional Encoder / TTS Settings"]
    D --> E["5. Run Verification Tests\npython tests/run.py"]
    E --> F["6. Start Dashboard\nstart.bat -> http://127.0.0.1:8765"]
    F --> G{"Choose Workflow"}
    G -- "Clipping" --> H["Create Job -> Pick Video/Stream -> Render 9:16 Clips"]
    G -- "AI Series Studio" --> I["New Show -> AI Pitches -> Script Review -> Approve -> Episode"]
```

---

## 1. Prerequisites (Install Once)

| Tool | Minimum Version | Purpose |
| :--- | :--- | :--- |
| **Python** | 3.10+ | Runs the FastAPI server, AI orchestration, and FFmpeg pipelines |
| **Git** | Any recent | Clones the repository and manages updates |
| **FFmpeg & FFprobe** | 6.0+ | Video/audio encoding, scene joining, loudness normalization, and clip rendering |
| **Chrome or Edge** | Any recent | Headless WebGL/Three.js rendering for AI Series Studio 3D episodes |

> [!TIP]
> On Windows, ensure `python`, `git`, `ffmpeg`, and `ffprobe` are on your system `PATH` before running `setup.bat`. See [02_USER_GUIDE.md](02_USER_GUIDE.md) Section 1 for direct installer commands (`winget`).

---

## 2. Clone & Automated Asset Setup

```cmd
git clone https://github.com/RajAnand132/Clipper.git C:\Clipper
cd C:\Clipper
setup.bat
```

*(On macOS / Linux, run `sh setup.sh` instead of `setup.bat`.)*

What `setup.bat` does automatically:
1. Creates the `.venv` Python virtual environment.
2. Installs all Python dependencies from `requirements.txt`.
3. Runs `python -m studio.fetch_assets` to download all 10 required asset groups (~6 GB total; see [07_SETUP_AND_ASSETS.md](07_SETUP_AND_ASSETS.md) for exact URLs and licenses):
   - Offline ASR (`sherpa-onnx` Whisper / streaming models)
   - Three.js (`r160`) + 1,900+ CC0 3D models (`Quaternius`, `Kenney`)
   - 135 recorded humanoid movements (`CMU` / `Quaternius`)
   - Rhubarb Lip-Sync binary (`lipsync`)
   - Offline Piper voices + optional Kokoro TTS
   - 247 FreePD CC0 music tracks, 349 ambient beds, and 39 Kenney CC0 SFX files

### Verify Every Asset Group Is Ready
```cmd
.\.venv\Scripts\python -m studio.fetch_assets status
```
Every group should report `ready`. If any single group failed due to a network drop, re-run:
```cmd
.\.venv\Scripts\python -m studio.fetch_assets --only <group-name>
```

---

## 3. Environment Configuration (`.env`)

Create or edit `.env` in the repository root (`Clipper/.env`). Never commit `.env` to Git.

### AI Provider Configuration (Required for Script Writing & Clip Ranking)
```ini
# Choose one: gemini, openai, anthropic, or ollama
PEAKCUT_AI_PROVIDER=gemini
PEAKCUT_AI_MODELS=gemini-2.5-flash,gemini-2.0-flash
PEAKCUT_AI_KEY=your_key_here
```

For **local/offline LLMs** via Ollama:
```ini
PEAKCUT_AI_PROVIDER=ollama
PEAKCUT_AI_MODELS=llama3.2
PEAKCUT_AI_BASE_URL=http://localhost:11434/v1
```

### Optional Performance & Engine Overrides
```ini
# Force hardware or CPU video encoder: qsv, nvenc, amf, or libx264 (auto-detected if omitted)
PEAKCUT_FFMPEG_ENCODER=qsv

# Number of headless Chrome/Edge browsers per 3D scene (default: 1)
PEAKCUT_3D_BROWSERS=1
```

---

## 4. Run the Test Suite

Before your first production render, verify that core modules, 3D scene checks, sound assets, and the queue are healthy:

```cmd
.\.venv\Scripts\python tests\run.py
.\.venv\Scripts\python tests\test_story.py
.\.venv\Scripts\python tests\test_anim3d.py
.\.venv\Scripts\python tests\test_sound.py
.\.venv\Scripts\python tests\test_queue.py
```

---

## 5. Launch & First-Run Checklists

### Start the Server
```cmd
# Normal launch (starts server and opens browser)
start.bat

# Developer mode (auto-reloads on code changes)
start.bat dev
```
Dashboard URL: `http://127.0.0.1:8765`

### Checklist A: Your First Short Clip
1. Open the **New Job** view in the dashboard.
2. Paste a local video path or URL, choose **Vertical 9:16** and caption style.
3. Click **Start Job** — Clipper runs offline ASR, scores viral moments, crops/tracks facecam, and renders ready-to-post `.mp4` shorts.

### Checklist B: Your First 3D Animated Episode
1. Switch to **Series Studio** and click **+ New Show** (choose Show Recipe, Format, language, and cast).
2. In **💡 AI Pitches**, generate pitches (`Set 1`) or enter a **Custom Seed Idea**, select **Cast**, **Places**, **Scene Count (3–25)**, and **Pacing (10s–120s)**, then click **Write Script**.
3. In **📝 Script Review & Approval**, review lines and acting chips. Edit lines if desired, delete unwanted scenes, or click **`+ Add acting`** if any scene shows `⚠️ Not written`.
4. Once the draft badge shows **Ready to make**, click **Approve & Start Full Production** (or **🌙 Start in Queue**).
5. Monitor progress in **🎬 Production** or **🌙 Queue → 🎬 Being made now** (`⏹ Stop`, `▶ Resume production`, `⏹ Stop all`, `▶ Resume all`).
6. When finished, inspect **🔎 What's on screen** on the episode card to verify every mentioned object and action was staged.
