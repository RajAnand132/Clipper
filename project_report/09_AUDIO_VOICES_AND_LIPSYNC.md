# Clipper — Audio, Voices, Lip-Sync, Music & Sound Effects

This document covers the voice synthesis, stage-direction filtering, viseme lip-sync, music, ambient soundscapes, and sound-effect systems used by **AI Series Studio** and the **Clipping** pipeline.

---

## Audio & Lip-Sync Pipeline

```mermaid
flowchart LR
    L["Scene Dialogue Line\n(with optional [stage cues])"] --> D["directions.py\nStrip [cues] from speech\nKeep cues for acting.py"]
    D --> TTS["Voice Synthesis\nEdge Neural · Kokoro · Piper"]
    TTS --> WAV["Voice WAV + Word Timings"]
    WAV --> LS["lipsync.py (Rhubarb)\nGenerate viseme timings"]
    WAV --> SFX["sfx.py + music.py + soundtrack.py\nMatch 39 CC0 SFX + 247 Music + 349 Ambience"]
    LS --> R3D["web/studio3d/runtime.js\nDrive character mouth shapes frame by frame"]
    SFX --> MIX["FFmpeg Audio Mix & Loudness Balance"]
    WAV --> MIX
    MIX --> OUT["Final Episode Audio Track"]
```

---

## 1. Speech Synthesis Engines (`tts.py`, `kokoro.py`, `piper.py`)

Each character in the **Character Vault** has an assigned voice ID, pitch/rate profile, and language setting (Hindi, English, or Hinglish):

| Engine | Module | Online / Offline | Best Used For |
| :--- | :--- | :--- | :--- |
| **Edge Neural TTS** | `studio/tts.py` | Online (free) | Primary Hindi (`hi-IN-*`), English (`en-*`), and Hinglish voices with natural prosody and word boundary timings |
| **Piper TTS** | `studio/piper.py` | Offline (local) | Reliable fallback when offline or when Edge TTS is unreachable |
| **Kokoro TTS** | `studio/kokoro.py` | Offline (local) | High-clarity English neural voices when installed in `data/` |

### Stage-Direction Separation (`studio/directions.py`)
- Scripts often include inline stage cues (e.g., `[laughs softly]` or `[whispers]`).
- `directions.py` strips bracketed cues before sending text to TTS so characters do not speak stage notes aloud, while preserving the cues for `anim3d/acting.py`.

---

## 2. Viseme Lip-Sync (`studio/lipsync.py`)

- Every generated voice clip is analyzed by **Rhubarb Lip-Sync** (downloaded via `fetch_assets` into `data/`).
- `lipsync.py` outputs timestamped mouth shapes (visemes `A`–`H` and `X` rest) aligned to the exact audio frames.
- `web/studio3d/runtime.js` interpolates the character's mouth geometry smoothly across those visemes at render time.

---

## 3. Music, Ambient Beds & Sound Effects

All audio assets are CC0 / royalty-free and managed by `studio/fetch_assets.py` (see [07_SETUP_AND_ASSETS.md](07_SETUP_AND_ASSETS.md)):

| Layer | Module | Assets in `data/` | How It Works |
| :--- | :--- | :--- | :--- |
| **Background Music** | `studio/music.py` | **247 FreePD CC0 tracks** (`data/music/`) | Matches mood/genre from the Show Recipe and scene tone; generates multiple variations per scene |
| **Ambient Beds** | `studio/soundtrack.py` | **349 ambient beds** | Adds continuous environment beds (night crickets, wind, market chatter, rain, river flow) |
| **Sound Effects (SFX)** | `studio/sfx.py` | **39 Kenney CC0 `.wav` files** (`data/music/sfx/`) | Triggered automatically from action keywords and scene events (footsteps, doors, splashes, thuds, sparkles, impacts) |

### Verification
Run the dedicated sound test suite at any time to verify SFX variation loading, music selection, and asset presence:
```cmd
.\.venv\Scripts\python tests\test_sound.py
```
