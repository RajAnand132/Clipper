# Project Overview: Clipper (PeakCut)

## 1. Executive Summary

**Clipper** (built on the open-source PeakCut engine) is an autonomous, self-hosted AI video repurposing platform. It transforms long-form content—such as YouTube podcasts, interviews, gaming streams on Twitch and Kick, or raw video uploads—into viral, captioned 9:16 vertical clips engineered for **YouTube Shorts**, **Instagram Reels**, and **TikTok**.

Unlike closed commercial SaaS tools (such as OpusClip, Munch, or Klap) that charge monthly subscriptions and per-minute transcription fees, Clipper operates entirely under your control:
- **Local & Offline Speech-to-Text**: Speech transcription runs locally on your computer with `sherpa-onnx` and quantized NeMo models ($0 transcription cost, 100% private audio).
- **Bring Your Own Key (BYOK) for LLMs**: Connect directly to Google Gemini, OpenAI, Claude, Groq, Grok, OpenRouter, or completely free local models via Ollama.
- **Direct Multi-Platform Distribution**: Automated OAuth publishing pipeline with rate limiting, daily caps, and spaced scheduling.

Clipper also has a second product inside it, the **AI Studio**: it turns a story idea into a whole **3D animated
episode** (Hindi or English) on your own laptop, for free: script, characters, places, acting, camera, voices,
music, sound effects and captions. Characters, places and things are kept per series and reused, so every episode
stays consistent. See [06_AI_STUDIO.md](06_AI_STUDIO.md).

---

## 2. Target Audience & Use Cases

| Audience | Core Pain Point | Clipper Solution |
|---|---|---|
| **Content Creators & Podcasters** | Editing 1–3 hour episodes into 10+ vertical shorts takes hours of manual scrub, crop, and caption work. | One-click ingestion from YouTube link; AI automatically extracts high-retention moments with word-by-word animated captions. |
| **Live Streamers (Twitch / Kick)** | Best stream moments happen live and require immediate publishing while trends are hot. | Real-time rolling buffer records live streams, detecting excitement via audio loudness peaks and chat velocity spikes. |
| **Clipping Agencies & Growth Marketers** | Managing multiple creators and social channels across TikTok, Shorts, and Reels is complex and expensive. | Multi-creator workspaces with dedicated posting rules, daily upload limits, and automated OAuth distribution. |
| **Animated Series Makers (kids, stories)** | A 3D animated episode needs animators, voice actors, music and weeks of work. | The AI Studio writes the script and the acting, builds the scenes from free 3D models, voices every character and renders the whole episode on a laptop. |
| **Developers & Privacy-Conscious Teams** | Unwilling to send proprietary or unreleased audio/video to third-party cloud clipping servers. | Self-hosted on local hardware or private Linux servers with zero external audio leaks. |

---

## 3. High-Level Capability Map

The following Mermaid diagram illustrates the end-to-end capabilities and functional domains of Clipper:

```mermaid
flowchart TD
    subgraph Ingestion["1. Multi-Source Ingestion"]
        YT["YouTube Videos & Shorts"]
        TW["Twitch Live & VODs"]
        KC["Kick Live Streams"]
        UP["Local Video Uploads (MP4, MOV, MKV)"]
    end

    subgraph Intelligence["2. AI & Audio Intelligence"]
        ASR["Offline Speech-to-Text (sherpa-onnx Parakeet)"]
        LLM["AI Moment Scoring (Gemini / OpenAI / Claude / Ollama)"]
        CV["Gaming Facecam Detection (YuNet / Edge-Variance)"]
        LOUD["Audio Loudness & Pitch Spikes"]
        CHAT["Twitch / Kick Chat Velocity Watcher"]
    end

    subgraph Production["3. Video Rendering & Composition"]
        CROP["9:16 Vertical Cropping & Blur Layouts"]
        SPLIT["Split-Screen & Gameplay Overlays"]
        SUBS["Animated Word-by-Word Captions (Pillow + FFmpeg)"]
        HOOK["AI Hook & Title Overlay"]
    end

    subgraph Distribution["4. Social Publishing & Automation"]
        YTS["YouTube Shorts (Data API v3)"]
        IGR["Instagram Reels (Meta Graph API)"]
        TT["TikTok (Content Posting API)"]
        DL["Direct MP4 Export / Download"]
    end

    subgraph Studio["5. AI Studio: 3D Animated Series"]
        IDEA["Series Ideas & Cast"]
        SCRIPT["Script & Acting (AI)"]
        VAULTS["Character / Place / Thing Vaults"]
        DIRECT["Director & 3D Engine (three.js, headless Chrome)"]
        SOUND["Voices, Music, Sound Effects"]
    end

    Ingestion --> Intelligence
    Intelligence --> Production
    Production --> Distribution
    IDEA --> SCRIPT --> VAULTS --> DIRECT --> SOUND --> Distribution
```

---

## 4. Key Competitive Advantages

1. **Zero Transcription Bills**:
   Commercial clipping services charge \$15–\$60/month based on hours transcribed. Clipper uses local ONNX-accelerated neural networks on your CPU, costing \$0 regardless of video length.
2. **Audio-Only LLM Costs**:
   A 1-hour video produces ~8,000 words of transcript. Sending this to Gemini 2.5 Flash costs less than **\$0.002** per hour of analyzed video.
3. **Dedicated Gaming Mode**:
   Standard clippers center-crop gaming videos, cutting off the streamer's facecam or critical HUD elements. Clipper isolates the webcam rectangle and pins it into the 9:16 gameplay canvas.
4. **Live Stream Snipping**:
   You do not need to wait for a 6-hour stream to finish. Clipper records live into rolling memory buffers and cuts clips on the fly as chat explodes.
5. **No Node.js / NPM Bloat**:
   Built cleanly on Python FastAPI with a vanilla HTML5/CSS3/JavaScript dashboard—zero webpack, vite, or node_modules headaches.
6. **Animated Episodes for Free**:
   The AI Studio makes 3D animated episodes locally: free 3D models (Kenney, CC0), free voices (Edge, Kokoro),
   music and sound effects made on the computer. Only the script and acting use the AI key.
7. **Two-Command Setup**:
   `setup.bat` installs everything (Python packages and every model and library, about 700 MB) and `start.bat`
   starts it; see [07_SETUP_AND_ASSETS.md](07_SETUP_AND_ASSETS.md).
