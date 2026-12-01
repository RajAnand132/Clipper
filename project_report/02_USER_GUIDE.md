# Clipper — User Guide & Operational Manual

This guide provides an end-to-end operational manual for **Clipper**, from setting up a new computer and local startup to dashboard navigation, AI tuning, multi-platform OAuth connection, and job execution.

---

## 1. Before You Start: Install These Programs

| Program | Why Clipper needs it | Where to get it | Check it with |
| :--- | :--- | :--- | :--- |
| **Python 3.10 or newer** (3.13 is used here) | Runs the server and everything it does | https://www.python.org/downloads/ (on Windows tick **Add python.exe to PATH**) | `python --version` |
| **Git** | Gets the code and updates | https://git-scm.com/downloads | `git --version` |
| **FFmpeg and FFprobe** | Cuts videos, mixes sound, makes every final video | Windows: `winget install Gyan.FFmpeg` · Mac: `brew install ffmpeg` · Linux: `sudo apt install ffmpeg` · https://ffmpeg.org/download.html | `ffmpeg -version` |
| **Chrome or Edge** | Draws the AI Studio's 3D videos (in the background, no window) | Windows already has Edge · https://www.google.com/chrome/ | — |
| **An AI key** | Picks clips; writes scripts, acting and designs | See section 8 | — |

> [!NOTE]
> After installing FFmpeg, open a **new** terminal so it is found. If it still is not found, set its folder in `.env`:
> `PEAKCUT_FFMPEG_DIR=<the folder that holds ffmpeg.exe>`. If Chrome is somewhere unusual, set `PEAKCUT_CHROME` to
> the full path of `chrome.exe`.

Leave about **3 GB** free for Clipper and its downloads, plus room for your videos and episodes.

---

## 2. Setting Up a New Computer

Three things: get the code, run the setup once, start it.

### Step 1. Get the code
Use a short folder that stays put, such as `C:\peakcut` (Windows) or `~/peakcut` (Mac, Linux). A long or temporary
folder breaks the speech model on Windows (Windows cannot open paths over 260 characters).
```cmd
git clone <this repository> C:\peakcut
cd C:\peakcut
```

### Step 2. Run the setup, once
- **Windows:** double-click **`setup.bat`** (or type `setup.bat` in the folder).
- **Mac / Linux:** `sh setup.sh`

`setup.bat` does all of this by itself, and is safe to run again at any time (what is already there is kept, and a
download that was cut off just carries on):
1. Makes Clipper's own Python environment in `.venv`.
2. Installs the Python packages from `requirements.txt` (section 2.2).
3. Runs **`python -m studio.fetch_assets`**: downloads every model and library (about **700 MB** the first time) into
   the `data` folder (section 2.1), then checks FFmpeg and Chrome/Edge and says how to get them if missing.

The same by hand:
```cmd
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m studio.fetch_assets
```

Check what is there at any time:
```cmd
.\.venv\Scripts\python -m studio.fetch_assets status
```
```text
  speech    ready
  3d        ready
  voices    ready
  motions   ready
  sounds    ready
  cmu       missing (optional)
  ffmpeg    found
  ffprobe   found
  Chrome or Edge found
```

### 2.1 What the setup downloads, and from where

All free. Everything goes into the `data` folder, which is never published to GitHub (it also holds your work).

| Group | What | Size | Used for | Downloaded from | Licence | Lands in |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `speech` | English speech model (Parakeet TDT 0.6b v2, int8) | 480 MB | Speech to text for finding clips | https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2 | CC-BY-4.0 (NVIDIA) | `data/models/` |
| `voices` | Kokoro voices (int8, many languages) | 132 MB | The extra voice option for Hindi and English | https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2 | Apache-2.0 | `data/models/` |
| `3d` | Kenney 3D model packs: nature, city (commercial, suburban, roads), car, food, furniture, space, train, castle, pirate, holiday, survival, fantasy town, graveyard, platformer (16 packs, about 1,900 models) | 70 MB | Trees, rocks, buildings, roads, vehicles, boats, food, furniture in the 3D videos | https://kenney.nl/assets (e.g. https://kenney.nl/assets/nature-kit) | CC0 | `data/assets/models/` |
| `motions` | Quaternius Universal Animation Library 1 and 2 (89 recordings; 43 become movements in `library.json`) | 25 MB | Character movements: drink, talk on the phone, fold arms, chop, swim, sneak, punch, cast a spell... (Motion Vault) | https://opengameart.org/content/universal-animation-library · https://opengameart.org/content/universal-animation-library-2 · https://quaternius.com | CC0 | `data/assets/motions/` |
| `sounds` | Two sound effects: swish, boom (made quieter to match the built-in sounds) | < 1 MB | Scene changes in the 3D videos | https://github.com/heygen-com/hyperframes (skills/media-use/audio/assets/sfx) | Pixabay licence (free, no credit) | `data/music/sfx/` |
| `cmu` *(optional)* | CMU motion capture in BVH form (2,548 recordings; 82 acted ones become movements) | 1 GB download, about 3 GB unpacked | More character movements: acting like animals, crying, laughing, drums, brushing teeth, peek-a-boo... | https://github.com/sfd158/cmu-mocap (data from https://mocap.cs.cmu.edu) | Free for any use | `data/assets/motions/` |
| *(optional)* | Arabic speech model | 107 MB | Clipping videos in Arabic | In the app: **Settings → Speech models** | CC-BY-4.0 (NVIDIA) | `data/models/` |

- Fetch one group again on its own: `.\.venv\Scripts\python -m studio.fetch_assets 3d` (or `speech`, `voices`,
  `motions`, `sounds`, `cmu`).
- The optional CMU collection is only fetched when asked for: `.\.venv\Scripts\python -m studio.fetch_assets cmu`.
- Already inside the code, nothing to download: caption fonts (`studio/fonts/`), the facecam finder
  (`studio/models/`, OpenCV YuNet), the 3D engine (`web/studio3d/vendor/`, three.js).
- Anything new Clipper ever needs to download is added to `studio/fetch_assets.py`, so this one command always
  covers everything.

### 2.2 The Python packages (`requirements.txt`)

Each is pinned to an exact version so every computer runs the same. The setup installs them.

| Package | What it does in Clipper |
| :--- | :--- |
| [fastapi](https://pypi.org/project/fastapi/), [uvicorn](https://pypi.org/project/uvicorn/), [python-multipart](https://pypi.org/project/python-multipart/) | The web server and file uploads |
| [httpx](https://pypi.org/project/httpx/) | Talking to AI services, and downloading |
| [SQLAlchemy](https://pypi.org/project/SQLAlchemy/), [psycopg / psycopg-binary](https://pypi.org/project/psycopg/) | The database (SQLite on your computer, PostgreSQL on a server) |
| [yt-dlp](https://pypi.org/project/yt-dlp/) | Downloading videos from YouTube, Twitch, Kick |
| [sherpa-onnx](https://pypi.org/project/sherpa-onnx/) | Speech to text, and the Kokoro voices |
| [edge-tts](https://pypi.org/project/edge-tts/) | The main voices for AI Studio episodes |
| [numpy](https://pypi.org/project/numpy/), [soundfile](https://pypi.org/project/soundfile/) | Sound: music, effects, mixing |
| [pillow](https://pypi.org/project/pillow/) | Pictures: thumbnails, caption images |
| [websockets](https://pypi.org/project/websockets/) | Driving Chrome/Edge to draw the 3D videos |
| [opencv-python-headless](https://pypi.org/project/opencv-python-headless/) | Finding a streamer's facecam |

---

## 3. Starting Clipper

| Way | How | Notes |
| :--- | :--- | :--- |
| **A. `start.bat`** (recommended) | Double-click `start.bat` (Mac/Linux: `sh start.sh`) | Starts the server and opens http://127.0.0.1:8765 after a few seconds. Close the window to stop. |
| **B. `start.bat dev`** (while changing code) | Type `start.bat dev` in the Clipper folder | Same, but restarts by itself whenever a code file changes (`PEAKCUT_AUTO_RELOAD=1`), and does not open the browser each time. |
| **C. VS Code (F5)** | Press **F5**, or **Tasks: Run Task → Run Clipper Dev Server** | Uses the settings in `.vscode/` (this laptop only). |
| **D. By hand** | `.\.venv\Scripts\python -m studio.server` | The plain command the others run. |

Then open **http://127.0.0.1:8765**. There is no sign-in on your own computer. On first use, open the **AI** page,
choose the service, paste the key and press **Save and test**.

---

## 4. Moving to a New Laptop

1. On the new laptop: install the programs (section 1), get the code and run `setup.bat` (section 2).
2. To keep your work, copy from the old Clipper folder into the new one:
   - the **`data`** folder: series, episodes, characters, places, things, videos, clips, settings, AI key (and the
     downloads, so the setup has less to fetch);
   - the **`.env`** file, if you made one.
3. Run `setup.bat` once more (it only fetches what is missing), then `start.bat`.
4. Check **Settings → Storage** shows the right folder.

---

## 5. End-to-End User Journey

```mermaid
flowchart LR
    A["1. Launch Server<br/>(http://127.0.0.1:8765)"] --> B["2. Input Source<br/>(YouTube / Twitch / File)"]
    B --> C["3. Configure Settings<br/>(Clip Length / Subtitles / Ratio)"]
    C --> D["4. Automated Pipeline<br/>(Download -> ASR -> AI Scoring)"]
    D --> E["5. Review & Preview<br/>(Watch Candidates & Virality Score)"]
    E --> F["6. Render Video<br/>(Facecam Crop + Styled Captions)"]
    F --> G["7. Publish / Export<br/>(YouTube Shorts, TikTok, Reels, MP4)"]
```

---

## 6. Web Dashboard Walkthrough

Once the server is running, open your browser and navigate to:
```
http://127.0.0.1:8765
```

The user interface is lightweight, responsive, and completely dependency-free (pure HTML5, CSS3, and vanilla JavaScript).

```
+------------------------------------------------------------------------------------+
|  C L I P P E R                     [ Settings ]  [ Accounts ]  [ Server Status: OK]|
+------------------------------------------------------------------------------------+
|  [ + New Job ]   [ Feed / Clips ]   [ Live Monitor ]   [ Creators ]                |
+------------------------------------------------------------------------------------+
|                                                                                    |
|  Source Input:                                                                     |
|  [ https://www.youtube.com/watch?v=...                                     ] [GO]  |
|  -- OR -- Drag and drop MP4 / MOV video file here                                  |
|                                                                                    |
|  Options:                                                                          |
|  Aspect Ratio:   (o) 9:16 Vertical   ( ) 1:1 Square   ( ) 16:9 Landscape           |
|  Facecam Detect: [x] Auto-detect Gaming Facecam & Split Layout                     |
|  Clip Duration:  Min: [ 30s ]   Max: [ 60s ]   Target Count: [ 5 ]                 |
|  Captions Style: [ Bold Yellow Pop-in  v ]   Language: [ Auto-Detect (Whisper) v ] |
|                                                                                    |
+------------------------------------------------------------------------------------+
|  ACTIVE QUEUE / RECENT RUNS                                                        |
|  #104  "Lex Fridman Podcast #450"   [========== 65% Transcribing ==========]       |
|  #103  "Valorant Highlights Stream" [ DONE: 4 Clips Ready ] [ View Clips -> ]      |
+------------------------------------------------------------------------------------+
```

### Dashboard Tabs & Sections:
1. **New Job**: Ingest videos via URL (YouTube, Twitch, Kick, Twitter/X, direct video links) or direct file upload.
2. **Feed / Clips**: Gallery of all detected high-virality clips, organized with their hook titles, viral score (1-10), transcription text, and direct video preview players.
3. **Live Monitor**: Ingest and monitor live Twitch or YouTube streams with automated chatter velocity tracking and real-time highlight clipping.
4. **Creators**: Configure creator profiles, predefined templates (custom subtitle fonts, branding watermarks, target aspect ratios).
5. **Settings**: Adjust AI providers, models, local model paths, and rendering concurrency.

---

## 7. Job Configuration & Options

When creating a clipping job, Clipper allows granular control over output parameters:

| Parameter | Options / Range | Default | Purpose |
| :--- | :--- | :--- | :--- |
| **Source Type** | URL or Local File Upload | URL | Specifies video ingestion method |
| **Aspect Ratio** | `9:16` (Vertical), `1:1` (Square), `16:9` (Widescreen) | `9:16` | Optimized for TikTok, YouTube Shorts, and IG Reels |
| **Layout Mode** | `center_crop`, `facecam_split`, `blur_pad`, `fit` | `auto` | `facecam_split` isolates the streamer webcam at the top and gameplay at the bottom |
| **Target Clip Length**| Min: 15s - Max: 180s | 30s - 60s | Constrains the LLM when choosing start/end boundary points |
| **Clip Count** | 1 to 20 clips | 5 | Desired number of viral segments extracted per source video |
| **Subtitle Style** | `classic`, `bold_yellow`, `karaoke_box`, `minimal` | `bold_yellow` | Visual typography style for rendered captions |
| **Speech Language** | `auto`, `en`, `es`, `fr`, `de`, `hi`, etc. | `auto` | Language hint for the speech-to-text model |

---

## 8. AI Engine Configuration

Clipper relies on an LLM to read the full timestamped transcript and identify the most viral, captivating segments.

### Configuring Providers & Models
In your root `.env` or in the web UI under **Settings**:
```env
# AI Provider: 'gemini', 'openai', 'anthropic', or 'ollama'
PEAKCUT_AI_PROVIDER=gemini

# Primary and Fallback Models (comma-separated)
PEAKCUT_AI_MODELS=gemini-2.5-flash,gemini-3.5-flash-lite

# API Key
PEAKCUT_AI_KEY=your_api_key_here
```

### Using Local LLMs (Ollama / vLLM)
To run 100% offline without sending transcripts to third-party APIs:
1. Start Ollama with your chosen model: `ollama run llama3.2`
2. Update `.env`:
   ```env
   PEAKCUT_AI_PROVIDER=ollama
   PEAKCUT_AI_MODELS=llama3.2
   PEAKCUT_AI_BASE_URL=http://localhost:11434/v1
   ```

---

## 9. Social Accounts & Automated Publishing

Clipper includes a built-in OAuth2 manager and publishing queue for multi-platform distribution:

### Supported Platforms:
- **YouTube Shorts**: Direct upload via YouTube Data API v3 (`video.upload`, `privacyStatus: public/unlisted`).
- **TikTok**: Direct upload via TikTok Content Posting API.
- **Instagram Reels**: Direct upload via Meta Graph API (Instagram Professional Account linked to a Facebook Page).

### Setting Up OAuth:
1. Navigate to **Connected Accounts** in the web dashboard.
2. Click **Connect YouTube**, **Connect TikTok**, or **Connect Instagram**.
3. Authenticate in the browser window and grant video publishing permissions.
4. Tokens are stored encrypted in the local SQLite database (`data/peakcut.db`) and automatically refreshed using OAuth refresh tokens.

### Publishing Schedule & Rate Limiting:
- Set daily maximum upload limits per platform (e.g., max 3 Shorts/day).
- Configure spacing intervals (e.g., minimum 4 hours between uploads) to prevent algorithm spam penalties.

---

## 10. AI Studio: Animated Series (3D Kids Episodes)

The AI Studio makes whole 3D animated episodes (Hindi or English) on this laptop, free.

1. **Series:** create a series from its **Show Recipe** (below) and an idea. The AI suggests ideas and a cast.
2. **Characters:** designed once and kept in the series' character vault, each with a chosen voice.
3. **Episode:** the AI writes the script scene by scene, then the **acting** for each scene: who walks where, who
   picks, gives, eats or opens what, who gets into a boat, where the camera looks. The acting chips under each line
   show it; anything that cannot be shown yet is listed, not faked.
4. **Places and things:** 57 place kits built from the 3D model library; places are kept in the location
   vault, things in the Prop Vault (a library model, a built-in one, or designed by the AI from shapes).
5. **Make:** voices, music (several versions per scene), sound effects, the 3D scenes and captions are made and joined
   into the episode. A stopped production can be **resumed** from where it stopped.

Scenes are alive: grass moves in the wind, people and birds pass in the background, lanterns light up at night, and
characters blink, look at whoever talks and sway their tails and ears. Characters bend their elbows and knees, and
when a story says they set off somewhere ("पहाड़ की ओर चल पड़े"), they walk down a road to it while the camera
travels with them.

What the 3D scenes can act out today (plan 14, Stages 1–5): walking in and out (also through doors), picking
from trees, holding, giving, eating, peeling, throwing, opening doors and gates, pushing, sitting, sleeping,
clapping, falling, hiding, climbing, running, getting into a boat and rowing it, getting into a car, auto-rickshaw,
bus, tractor, bullock cart, scooter or bicycle and driving off, closing a door, kicking a ball, catching, reading,
cooking, batting, a high five, shaking hands, flying, namaste, saluting, praying, singing, sitting on a bench, chair,
sofa, stool, log or charpai (and getting up again), pointing, hugging,
looking at things,
plus night falling, evening, morning, "a few days later" and "suddenly" from the narration. Towns have traffic behind
the actors (with headlights at night and a traffic signal); rivers flow and waterfalls pour.

### Show Recipe: what kind of show it is (roadmap Step 5)
In **New 3D Series**, the **🧪 Show Recipe** box has 6 rows of choices. Pick one in each (up to 4 worlds):
- **Genre** (Adventure, Comedy, Mystery & Detective, Spooky, Sports, Space, Robots & AI, Festival, Bedtime, Kids News…),
- **World** (Village & Jungle, Today's City, Futuristic City, Space, Sea & Pirates, Ancient India… or Mixed),
- **Flavour** (Funny, Heartwarming, Exciting, Spooky, Calm, Inspiring),
- **Audience** (Toddlers, Kids, Big Kids, Family, Teens, Grown-ups),
- **Look** (Real Film, Bright Toon, Warm Storybook, Noir B&W, Sci-Fi Glow, Pop…),
- **Telling** (Dialogue, Narrated, Narrator + Dialogue).

The story, the places, the music, the pace, the voices' speed, the colours and the captions all follow it. Choices
that don't fit are greyed out (nothing scary for toddlers). **🎲 Surprise me** picks a recipe that fits together. Picking a
**Video Format** fills the recipe in for you; change any row after.

- **Ideas on the right** follow the recipe. Press **✨ Get ideas** (one AI request for 4 ideas; nothing is asked of
  the AI just by opening the form or changing the recipe). Each idea shows **📍 Places**; **↻ More ideas** brings worlds
  you haven't seen yet. Each idea card shows its own **Recipe**: **Use This Blueprint** (or **AI Suggest Whole Series**)
  sets all 6 recipe rows on the left from it, fills the title, genre words and cast, and puts its places in the show's
  Locations.
- **New 3D Series** first asks "Start a new 3D series?", so a stray click starts nothing.
- **Story continuity**: *Episodes follow each other* (each picks up the last ending and open threads) or *Standalone
  episodes* (each a complete new adventure).
- **Build series from this** (your own story) also fills the recipe from your text.
- **⚙️ Fine-tune** (folded): the picture style for AI pictures (the 3D studio uses the recipe's Look), aspect and
  continuity.
- On the show page, the recipe is shown under the title. **✏️ Edit** beside it (or **✏️ Show settings**) changes
  anything chosen when the show was made: title, genre words,
  language, aspect ratio, story continuity, format and recipe. Changes apply to the next episodes; episodes already
  made stay as they are.
- **Pitches are kept** (`data/series/<show>/pitches.json`). **Refresh AI Ideas** asks the AI once and adds a set
  (Set 1, Set 2…, listed beside the button) for the episode length chosen on the page (quick pick, number of scenes,
  pacing): the set keeps that length, its outline is planned for it, and clicking the set brings that length back;
  switch between the sets to compare them, see which recipe each was made with, **✏️ Edit** a pitch
  (saved at once) or delete a set. A reload or switching shows loses nothing and calls no AI. Sets belong to the show
  and are never deleted by making an episode. As soon as an episode is approved from a pitch, its set turns **green**
  (⏳) and the pitch says "⏳ In production as Episode N" (its write button is off while the episode is being made or
  stopped part-way); once the episode is finished it says "✅ Made as Episode N" and can be used again. Every set stays
  to use for later episodes.
- **Each pitch is a full story plan**: open **📜 The full story** on its card for the whole story, who does what
  (3–5 characters) and a scene-by-scene outline with a place for each moment. The script is written to follow it.
- **Next-episode pitches** happen in different places; one always takes the cast somewhere new, and one picks up
  where the last episode ended. Open story threads, rivalries and scores are remembered from episode to episode.
- **📦 Things** (on the show page): the show's own things (a magic lamp, a school bag…) with a 3D picture of each.
  Click a colour dot to change that colour, **Redesign** with a wish ("with a red lid"), add or delete one.
- **Every line in the show's language**: if the AI writes a line in another language (an English narrator line in a
  Hindi show), it is rewritten in the show's language when the script is written and again when production starts
  (one AI request, only when needed), so the voice and the captions never switch language.
- Lines like "सेब टोकरी में हैं" or "the key is on the table" put the thing in the basket or on the table. A line
  that names a character who is not in the scene ("काश राजू यहाँ होता") shows them in a thought bubble.

### When making an episode stops (an error, no internet, PeakCut closed)
Nothing is lost. The script is saved the moment production starts (`data/series/<series>/episodes/ep_NNN/script.json`).
On the stopped episode (the orange banner, the Script Review tab, or its card) you get two buttons:
- **▶ Resume production**: carries on with the same script; every scene already finished, every scene's voices, its 3D
  animation (even part-drawn, in 150-frame pieces) and the music are reused; only what is missing is made.
- **📝 Open the saved script**: puts the script back in Script Review (no AI calls), with **▶ Resume production ·
  Episode N** and **🌙 Resume in Queue** (not "Approve & Start") and a line saying how many scenes are already made. Change what you like and approve
  it again: scenes you did not change keep their finished video, voices and animation (even if PeakCut was updated in
  between); only the scenes you changed are made again, and a scene whose words did not change keeps its voices.

### Stop, time left and the overnight queue
- **⏹ Stop** (in the production panel while an episode is made): it stops within a few seconds. Finished scenes, their
  voices and the part of the current scene already drawn are all kept. The episode shows **Stopped by you** with
  **▶ Resume production**, **📝 Open the saved script** and **🌙 Queue it**.
- **Time left** gets better with every episode: the studio remembers how fast this laptop makes each kind of episode
  (format, look and drawing size) and uses the episode's own speed once its first scene is done.
- **🌙 Overnight queue**: in Script Review press **🌙 Add to the overnight queue** instead of Approve, for as many
  episodes as you like (any series). Open **🌙 Queue** at the top of the AI Series Studio (next to 🎬 Movements) and
  press **Start**. Episodes are made one after the other. If one fails, the reason is written next to it and the
  next one is made. **⏹ Stop** on the one being made pauses the queue. **⏸ Pause after this episode** finishes the
  current one first. The queue pauses by itself when the disk has less than 3 GB free. If PeakCut is closed, the
  queue comes back paused: press Start, and the episode it was making carries on, keeping what it had made.
  Waiting episodes can be moved up or down, opened (📝) or taken out (✕); their scripts stay saved.
  The queue list holds only what waits (and what was made or failed). An episode moves on its own: added → the queue;
  being made (by the queue, or started by hand with Approve or Resume, which takes it out of the queue) → **Being
  made now**; finished by the queue → **Made** in the queue's list. An episode already made is never made again by
  the queue, and one being made cannot be queued. Below the queue, **🎬 Being made now** lists every episode being made, from any
  series, with its progress and time left: **Open** goes straight to its series' production panel, **⏹ Stop** stops it.
- **Faster encoding** needs nothing from you: the graphics chip's video encoder is used when it works (Intel Quick
  Sync on this laptop), else the processor's. To force one, set `PEAKCUT_FFMPEG_ENCODER` in `.env` (`qsv`, `nvenc`,
  `amf` or `libx264`).

### What's on screen
On a finished episode, press **🔎 What's on screen**. For every scene it lists what is shown (the place, who is there,
the things, the acting, the movements, night falling, a journey) and what is not, each with why: acting the studio
could not do, a thing with no design yet, or a character named in a line who is not in the scene. At the top it
says how many of the things the lines mention are shown. Things and actions the lines mention but nobody planned are
filled in by themselves before the episode is made, where the studio can. Episodes made before 30 November do not
have it.

### Movements
Every action a script names is acted out by itself: the hand-made actions first, then 135 movements recorded from
real people (acting like animals, crying, laughing, playing drums, brushing teeth, peek-a-boo...), and anything else
is designed once by the AI and reused in every later episode.

To see or manage them, press **🎬 Movements** at the top of the AI Series Studio (next to **New 3D Series**). It is
one page for the whole studio, not tied to any series:
- **✨ Designed by the AI**, newest first: the movements your stories needed, with when they were made and how often
  they were used. **Rename**, **Redo** (the AI designs it again) or **Delete** one.
- **🎥 Recorded from real people**: the 135 recordings (10 more added 30 November: carrying a load, sprinting, an overarm throw or bowling, climbing onto a wall, squatting, picking from a table, pushing hard, on guard with a sword, a disco dance, a zombie sway); **Turn off** one you do not like.
- **Generate a new movement**: its name and a sentence that uses it. If a recording already fits, that is used.
- **✋ Hand-made actions** (52): the ones the studio acts with things and with each other (pick, give, open and
  close a door, board and drive, high five, hug, namaste...). Each card says what it does and its other words.
- **▶ Preview** plays a small looping picture of a character doing it. It is made only when you press it (a few
  seconds the first time), then kept. A hand-made action is shown in a short scene with what it needs: a partner
  for a high five or a hug, the door for close, a car for drive, a boat on a river for row.

### New kinds of places
When a story goes somewhere none of the 57 place kits fits (a volcano lab, an ice palace, a candy land), the place is
designed once by the AI before the episode is made and kept in **📍 Locations**, so it looks the same in every
episode. Change its set there like any other place.

## 11. Troubleshooting & Common Issues

### Issue 0: "Something is missing" (a model, voices, 3D models, movements)
- **Solution**: run `setup.bat` again, or `.\.venv\Scripts\python -m studio.fetch_assets status` to see what is
  missing and `.\.venv\Scripts\python -m studio.fetch_assets` to get it. A cut-off download carries on.

### Issue 1: "FFmpeg not found or tools.missing() returns ['ffmpeg']"
- **Cause**: FFmpeg binaries are not in system PATH or are blocked.
- **Solution**: Open `.env` and set:
  ```env
  PEAKCUT_FFMPEG_DIR=D:\Program Files\ffmpeg\bin
  ```
  Restart the dev server.

### Issue 2: "AI Model 404 / Model is no longer available"
- **Cause**: Using deprecated model names like `gemini-2.5-flash-lite`.
- **Solution**: Update `.env` and `data/ai.json` to use supported model IDs:
  ```env
  PEAKCUT_AI_MODELS=gemini-2.5-flash,gemini-3.5-flash-lite
  ```

### Issue 3: "Speech model download stalled or slow"
- **Cause**: First-time execution downloads the `sherpa-onnx` Parakeet TDT INT8 speech model (~480 MB) to `data/models/`.
- **Solution**: Allow the download to finish. It only occurs once. Once cached locally in `data/models/`, all future speech recognition runs 100% offline.

### Issue 4: "The 3D videos fail: no browser found"
- **Solution**: install Chrome (Edge also works), or set `PEAKCUT_CHROME` in `.env` to the full path of `chrome.exe`.

### Issue 5: "Port 8765 already in use"
- **Cause**: Another instance of Clipper or Uvicorn is running.
- **Solution**:
  ```powershell
  # Find process occupying port 8765
  Get-NetTCPConnection -LocalPort 8765 | Select-Object OwningProcess
  # Terminate the process
  Stop-Process -Id <PID> -Force
  ```
