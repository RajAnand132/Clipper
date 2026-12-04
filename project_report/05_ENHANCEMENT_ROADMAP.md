# Clipper — Local Enhancement Roadmap & Future Architecture

This roadmap details actionable plans, architectural extensions, and concrete code modifications to enhance **Clipper** locally. Sections 1–6 cover the **clipping** side: making outputs significantly more visually engaging, supporting 2-to-4 hour long-form videos with high performance, and adding active speaker tracking. Section 7 is the **AI Studio** (3D animated series) roadmap.

---

## 1. Executive Enhancement Matrix

| Feature Area | Enhancement | Impact | Complexity | Target Modules |
| :--- | :--- | :--- | :--- | :--- |
| **Aesthetics** | Modern Viral Captions (Hormozi, MrBeast glow) | High | Medium | `render.py`, `web/index.html` |
| **Aesthetics** | Auto-Emoji & Keyword Highlight Engine | High | Low | `brain.py`, `render.py` |
| **Aesthetics** | Sound Effects (SFX) Audio Layering | High | Medium | `render.py` |
| **Aesthetics** | In-Browser Canvas Clip Trimmer & Crop Adjuster | High | Medium | `web/index.html`, `server.py` |
| **Long Videos** | Chunked Map-Reduce Transcription | Critical | Medium | `transcribe.py`, `jobs.py` |
| **Long Videos** | Hierarchical 2-Stage LLM Slicing | High | Low | `brain.py` |
| **Performance** | GPU Hardware Acceleration (NVENC / QSV / AMF) | High | Low | `render.py`, `.env` |
| **Framing** | Active Speaker Face Tracking (Pan & Scan) | Critical | High | `facecam.py`, `render.py` |
| **Distribution** | X (Twitter) & LinkedIn Video Publishing | Medium | Low | `posting.py` |

---

## 2. Aesthetics: Making Clips More Beautiful & Viral

### 2.1. Modern Viral Subtitle Presets
Modern vertical shorts viewers expect dynamic, animated captions. We can introduce four distinct preset styles into `render.py`:

```mermaid
flowchart LR
    A["Raw Timed Tokens"] --> B{"Style Preset Selected"}
    B -->|Hormozi Box| C["Rounded Dark Box + Neon Yellow Text + Pop Scale"]
    B -->|MrBeast Glow| D["Thick Cyan/Yellow Outline + Multi-Layer Drop Shadow"]
    B -->|Karaoke Bounce| E["Word Jump Animation (Translate Y -15px on active)"]
    B -->|Minimalist Chic| F["Clean Helvetica Neue + Underline on Keyword"]
```

#### Technical Implementation (Advanced ASS / Pillow Frame Generator):
Using Advanced SubStation Alpha (`.ass`) style tags:
- **Pop-in Zoom Effect**: `\t(0, 100, \fscx115\fscy115)\t(100, 200, \fscx100\fscy100)` expands the active word by 15% and bounces it back to 100% within 200ms.
- **Glowing Stroke**: Multi-pass border tags `\blur5\bord8` to create a vivid glow effect behind the text.

### 2.2. Automated Emojis & Keyword Highlights
When a speaker says words like "money", "growth", "danger", or "idea", inserting an animated emoji directly above the text significantly boosts retention.

#### How It Works:
1. In `brain.py`, add a keyword-to-emoji mapping dictionary and prompt instruction:
   ```json
   {
     "text": "The secret to real wealth is compounding",
     "emojis": [{"word": "wealth", "emoji": "💰"}, {"word": "compounding", "emoji": "📈"}]
   }
   ```
2. In `render.py`, load Apple / Twemoji PNG assets from a local `data/emojis/` folder and composite them directly onto the subtitle overlay track at the corresponding timestamp.

### 2.3. Dynamic Audio Sound Effects (SFX)
Auto-insert subtle audio effects at key moments:
- **Whoosh sound** on major scene or camera transitions.
- **Subtle "Pop" / "Click"** when new emoji stickers appear.
- **Low-frequency Bass Boom** at the hook statement.
- Implemented via FFmpeg `amix` and `adelay` audio filtergraphs.

### 2.4. In-Browser Interactive Clip Trimmer & Crop Preview
Currently, clip boundaries are chosen entirely by AI. Adding a lightweight HTML5 Canvas tool in `web/index.html` allows users to:
- Drag handles to trim start/end times by $\pm 5$ seconds.
- Drag a visual crop rectangle over the video to manually adjust the facecam or gameplay framing before triggering the final render.

---

## 3. Scaling for Long-Form Videos (2–4 Hour Podcasts & VODs)

Processing a 3-hour podcast currently requires significant memory and can exceed LLM context windows. Below is the architecture for scalable long-video support.

### 3.1. Chunked Map-Reduce Transcription
Instead of loading a 3-hour audio file into memory:
1. **Split**: FFmpeg segments the audio into 10-minute WAV chunks at sentence/silence boundaries (`silencedetect`).
2. **Parallel Map**: `sherpa-onnx` processes chunks concurrently across available CPU threads.
3. **Reduce**: Concatenate timestamps by offsetting each chunk by its starting timestamp.

```mermaid
flowchart TD
    A["3-Hour Audio Track (16kHz WAV)"] --> B["Split at Silence Boundaries<br/>(10-minute segments)"]
    B --> C1["Chunk 1 (0-10m)"]
    B --> C2["Chunk 2 (10-20m)"]
    B --> C3["Chunk 3 (20-30m)"]
    B --> C4["Chunk ..."]
    C1 --> D1["sherpa-onnx Thread 1"]
    C2 --> D2["sherpa-onnx Thread 2"]
    C3 --> D3["sherpa-onnx Thread 3"]
    C4 --> D4["sherpa-onnx Thread 4"]
    D1 --> E["Timestamp Reducer<br/>(Apply Base Time Offsets)"]
    D2 --> E
    D3 --> E
    D4 --> E
    E --> F["Unified Full Transcript with Word-Level Timestamps"]
```

### 3.2. Hierarchical 2-Stage LLM Slicing
Feeding a 3-hour transcript (over 40,000 words) into a single LLM prompt can cause hallucinations and high token costs.
- **Stage 1 (Macro Windowing)**: The full transcript is divided into 5-minute blocks. The LLM evaluates each block's topic and assigns a quick "Virality Density" score (1–10).
- **Stage 2 (Micro Extraction)**: Only the top 20% highest-scoring blocks are fed into the detailed Hook-Story-Payoff extractor for millisecond-precision candidate selection.

### 3.3. GPU Hardware Acceleration (NVENC / QSV / AMF)
> **Built for the AI Studio in roadmap Step 4 (30 November)**: `studio/media.py` finds the encoder once (Quick Sync,
> then NVENC, then AMF, else `libx264`) and every studio encode uses it; a hardware encode that fails is done again
> on the processor. `PEAKCUT_FFMPEG_ENCODER` = `auto` (default), `qsv`, `nvenc`, `amf` or `libx264`. Measured on
> this laptop: Quick Sync works (NVENC needs a newer NVIDIA driver); encode-heavy steps 1.9× faster, a 3D scene
> about 5% (the drawing takes the time). The sketch below is the original idea for the clipping side.

Rendering vertical 1080x1920 video with multiple filtergraphs on CPU (`libx264`) takes ~30–45 seconds per clip. Using hardware encoding cuts this to **3–5 seconds**.

#### Configuration in `.env`:
```env
PEAKCUT_FFMPEG_ENCODER=h264_nvenc   # NVIDIA GPU
# PEAKCUT_FFMPEG_ENCODER=h264_qsv   # Intel QuickSync
# PEAKCUT_FFMPEG_ENCODER=h264_amf   # AMD Radeon
```

#### Code Change in `studio/render.py`:
```python
encoder = os.getenv("PEAKCUT_FFMPEG_ENCODER", "libx264")
if encoder == "h264_nvenc":
    extra_args = ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq"]
else:
    extra_args = ["-c:v", "libx264", "-preset", "fast", "-crf", "20"]
```

---

## 4. Active Speaker Tracking (Pan & Scan)

In multi-person podcasts or interviews (e.g., Joe Rogan, Lex Fridman), static center-cropping often cuts between speakers or captures empty space between them. Active Speaker Tracking dynamically pans the camera to whoever is currently talking.

```mermaid
flowchart LR
    A["Raw 16:9 Video"] --> B["Face Detection (OpenCV YuNet)"]
    B --> C["Audio Voice Activity Detection (VAD)"]
    C --> D["Identify Active Speaker Bounding Box"]
    D --> E["Kalman Filter / EMA Smooth Panning"]
    E --> F["Dynamic 9:16 Crop Window"]
    F --> G["Final Focused Vertical Output"]
```

### 4.1. Algorithmic Workflow
1. **Face Detection**: At each frame (or every 5th frame), detect all human faces with bounding boxes:
   $$B_i = (x_i, y_i, w_i, h_i)$$
2. **Audio-Visual Association**:
   - Determine who is speaking by matching audio energy with facial landmark motion (mouth aspect ratio $MAR$).
   - If Speaker A is speaking, target their bounding box center $X_{\text{target}}$.
3. **Smooth Exponential Panning (EMA)**:
   Avoid jerky camera jumps by smoothing the horizontal crop position $X_t$ using an Exponential Moving Average:
   $$X_t = \alpha \cdot X_{\text{target}} + (1 - \alpha) \cdot X_{t-1} \quad (\alpha \approx 0.08)$$
4. **FFmpeg `crop` filter**: Pass the smooth trajectory $(X_t, Y_t)$ into FFmpeg using dynamic expression evaluation.

---

## 5. Multi-Platform Expansion (X / Twitter & LinkedIn)

To complement YouTube Shorts, TikTok, and Instagram, Clipper can expand to professional and micro-blogging video feeds:

### 5.1. X (Twitter) Video API
- Uses Twitter API v2 chunked media upload (`INIT`, `APPEND`, `FINALIZE`).
- Enables auto-posting vertical clips with tweet copy, hashtags, and thread links to the full video.

### 5.2. LinkedIn Video API
- Uses the LinkedIn Assets API (`registerUpload` and chunked PUT).
- Tailors AI-generated copy to professional takeaways, leadership summaries, and business insights.

---

## 6. Implementation Roadmap Timeline

```mermaid
flowchart TD
    subgraph Milestone1["Milestone 1: Visual Beautification (Weeks 1-2)"]
        M1_1["Implement Hormozi & MrBeast Subtitle Presets in render.py"]
        M1_2["Add Auto-Emoji & Keyword Highlight Engine in brain.py"]
        M1_3["Add NVENC Hardware Encoder Support in render.py"]
    end

    subgraph Milestone2["Milestone 2: Long-Video Architecture (Weeks 3-4)"]
        M2_1["Chunked Silence-Aware Audio Splitter in transcribe.py"]
        M2_2["2-Stage Macro/Micro LLM Slicing in brain.py"]
        M2_3["In-Browser Interactive Crop & Trim Canvas in web/index.html"]
    end

    subgraph Milestone3["Milestone 3: Advanced AI & Tracking (Weeks 5-6)"]
        M3_1["OpenCV YuNet Active Speaker Tracking in facecam.py"]
        M3_2["Kalman Filter Smooth Pan & Scan Renderer"]
        M3_3["Twitter/X and LinkedIn Publishing Integrations in posting.py"]
    end

    Milestone1 --> Milestone2
    Milestone2 --> Milestone3
```

---

## 7. AI Studio Roadmap (3D Animated Series)

Status on 2 December 2026. Each step has its own plan in [`../planning/`](../planning/README.md); what the AI Studio
does today is in [06_AI_STUDIO.md](06_AI_STUDIO.md).

```mermaid
flowchart LR
    S1["Stages 1–5<br/>built"] --> S5b["Stage 5b<br/>Motion Vault<br/>(built)"]
    S5b --> S6["Stage 6<br/>Living scenes"]
    S6 --> S7["Stage 7<br/>What's on screen<br/>+ new episode"]
    S7 --> P15["Plan 15<br/>Ideas of every kind<br/>(built)"]
    S7 --> P16["Plan 16<br/>Show Recipes<br/>(built)"]
    P16 --> P20["Plan 20<br/>Realistic episodes<br/>(built)"]
```

| Step | What it brings | Status |
| :--- | :--- | :--- |
| **Plan 14, Stages 1–5** | Fixes; the 3D model library; the script writes the acting; things kept and placed, camera goes to who is named; actions with things (pick, give, eat, open), doors, boats, night falling | **Built** |
| **Stage 5b: Motion Vault** (plan 17, merged into 14) | Any action the script names: built-in first, then learned ones, then 135 recorded movements (Quaternius, CMU), then designed by the AI; each new one is kept and reused (automatic, no page); new kinds of places designed once and kept | **Built** |
| **Stage 6: Living scenes** (roadmap Step 1) | Flowing water and waterfalls; town traffic with headlights and a traffic signal; riding a car, auto, bus, tractor, cart, scooter or bicycle; wind in the grass; people, hens, birds and fish in the background; sun rays, lanterns at night; eyelids, eyes that follow, swaying tails, ears and capes; balls that roll | **Built** |
| **Roadmap Step 2: Better bodies and journeys** | Elbows and knees (the 125 recorded movements rebuilt with them), squash and stretch, journeys down a road to a far place with travelling cameras | **Built** |
| **Stage 7: The check** (roadmap Step 3) | "What's on screen" per scene (everything mentioned, shown or not, with why) | **Built** (the full test episode made and checked) |
| **Roadmap Step 4: Faster making and better control** (plans 18, 10, 02, 08) | One video encoder for every step; the next scene's voices made while one is drawn; frames handed on while the next is drawn; ⏹ Stop keeping everything; time left per format, look and height; the 🌙 overnight queue | **Built** |
| **Plan 15: Ideas of every kind** (roadmap Step 5) | Ideas from 13 worlds with their places and their own recipe, pitches that travel as full story plans kept in sets, the story so far kept between episodes, kid-safe current affairs, 3 new formats; 3 December: New Show places, 📋 Copy AI prompt and the 📚 Story plan (own stories tagged with the episode each became, 🎧 Listen); 4 December: one real "next episode" number everywhere (counts episodes in production and the queue), the Story plan as a queue that moves up by itself, made stories locked with ✅ Made / ⏳ In production, a 📄 Open script tag, one ideas button, adding scenes removed (✨ AI Write Scene fixed), "Getting ready" steps before Scene 1, narrator lines kept as the narrator | **Built** |
| **Plan 16: Show Recipes** (roadmap Step 5) | One clear way to make a show: 6 choices (genre, world, flavour, audience, look, telling) driving everything; a Recipe dialog per show | **Built** |
| **Plan 14 Stage 4 leftovers** (roadmap Step 5) | The 📦 Things page (preview, recolour, redesign); characters named but absent shown in a thought bubble; things in or on containers | **Built** |
| **Plan 20: Realistic episodes** (roadmap Step 6) | Film-like camera (long steady shots that move), natural acting on a budget, five ways to open a scene, stage directions acted not read, narration acted, animals in several takes, foley and room sound, a robot voice, scene changes by movement (no fades), title card and ending, a YouTube and child-safety rule for every story, checks for still or black pictures and silences; on 2 December: steadier camera, smooth head turns & talking arms, skirt/kitchen/container/vanish fixes, `studio_plain` movement previews, light motion blur, mouth shapes from the voice (Rhubarb), smoothness & originality checks, continuity in the same place, captions off faces, acted pauses, phone/megaphone/monster voices, Hinglish captions, Britain's look, consistent show tune, `39` SFX wavs (`CC0` Kenney variations), `247` FreePD tracks, `349` ambient beds, Piper offline voices, and parallel Production Queue hub; on 4 December (plan 21 part 0, from Episode 1): nobody walks through anybody or any thing, road walks side by side at a walking pace with no sliding feet, close shots keep the whole head, scenery in the way left out of the shot, things held at the side; also 4 December (plan 21 parts 1–2): people at different depths in six layouts, and characters with their own build, face, hair and clothes, living objects, no two alike in a show | **Built** (open items: plan 20 section 6; plan 21 part 3, the GPU, waits for the owner) |

