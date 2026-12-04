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
Use a short folder that stays put, such as `C:\Clipper` (Windows) or `~/Clipper` (Mac, Linux). A long or temporary
folder breaks the speech model on Windows (Windows cannot open paths over 260 characters).
```cmd
git clone https://github.com/RajAnand132/Clipper.git C:\Clipper
cd C:\Clipper
```

### Step 2. Run the setup, once
- **Windows:** double-click **`setup.bat`** (or type `setup.bat` in the folder).
- **Mac / Linux:** `sh setup.sh`

`setup.bat` does all of this by itself, and is safe to run again at any time (what is already there is kept, and a
download that was cut off just carries on):
1. Makes Clipper's own Python environment in `.venv`.
2. Installs the Python packages from `requirements.txt` (section 2.2).
3. Runs **`python -m studio.fetch_assets`**: downloads every model and library (about **5 GB** downloaded the first time, 6 GB kept) into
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
  cmu       missing
  lipsync   missing
  photoreal missing
  animals   missing
  fonts     missing
  instruments missing
  walks     missing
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
| `3d` | Kenney 3D model packs: nature, city (commercial, suburban, roads), car, food, furniture, space, train, castle, pirate, holiday, survival, fantasy town, graveyard, platformer, mini shop, mini dungeon, mini arena, retro urban, modular buildings, toy cars (22 packs); and 6 KayKit packs: city builder, furniture, restaurant, Halloween, space base, dungeon (packed into single .glb files and scaled to match) — about 2,900 models | 100 MB | Trees, rocks, buildings, roads, vehicles, boats, food, furniture in the 3D videos | https://kenney.nl/assets (e.g. https://kenney.nl/assets/nature-kit) · https://github.com/KayKit-Game-Assets | CC0 | `data/assets/models/` |
| `motions` | Quaternius Universal Animation Library 1 and 2 (89 recordings; 43 become movements in `library.json`) | 25 MB | Character movements: drink, talk on the phone, fold arms, chop, swim, sneak, punch, cast a spell... (Motion Vault) | https://opengameart.org/content/universal-animation-library · https://opengameart.org/content/universal-animation-library-2 · https://quaternius.com | CC0 | `data/assets/motions/` |
| `sounds` | 39 sound effects: `swish`, `boom` (HyperFrames) + 37 numbered foley variations from 3 Kenney Audio packs (`impact-sounds`, `rpg-audio`, `interface-sounds`: footsteps on grass/wood/snow/sand, thuds, knocks, bells, door creaks, cloth rustles, set-down, pops, sparkles, clock ticks, tada) | ~5 MB | Scene changes, footsteps, doors, props, and reactions in 3D videos | https://github.com/heygen-com/hyperframes (skills/media-use/audio/assets/sfx) · https://kenney.nl/assets (impact-sounds, rpg-audio, interface-sounds) | Pixabay licence / CC0 (free, no credit) | `data/music/sfx/` |
| `music` | 249 instrumental tracks, 1–3 minutes each, in 16 mood folders (calm, playful, wonder, lullaby, epic, horror, tension, emotional, upbeat, synth, chiptune, quirky, jazz_noir, devotional, world, electronic) | about 1 GB | The music under each scene, chosen by the scene's feeling and its place | https://github.com/0lhi/FreePD (mirror of FreePD.com) | CC0 (public domain, no credit needed) | `data/music/<mood>/` (+ `CREDITS.txt`) |
| `ambient` | 349 background recordings in 18 kinds (birds, rain, wind, water, sea, night insects and frogs, farm, crowd, traffic, station, train, children playing, room, cave, hospital, factory, fire, church), made small on the way (one channel, at most 3 minutes each) | about 300 MB | The quiet sound of the place under each scene | https://bigsoundbank.com (list in `studio/ambient_sounds.json`) | BigSoundBank licence (CC0-like: free, commercial use, no credit needed, not in Content ID) | `data/music/ambient/<kind>/`, and copies of the ones that fit a place in `ambient/places/<place>/` (+ `README.txt`) |
| `piper` | Two offline Spanish voices (Piper davefx, ald); they need `piper-phonemize-fix` 1.2.2 (in `requirements.txt`; this command installs it too if it is missing), which turns their text into speech sounds (MIT, includes espeak-ng, GPL-3.0) | 135 MB | Spanish voices without the internet; the voice picker's offline list | https://github.com/k2-fsa/sherpa-onnx/releases/tag/tts-models (from https://huggingface.co/rhasspy/piper-voices) | Recordings CC0 / Unlicense; Piper MIT | `data/assets/voices/piper/` |
| `cmu` | CMU motion capture in BVH form (2,548 recordings; 82 acted ones become movements) | 1 GB download, about 3 GB unpacked | More character movements: acting like animals, crying, laughing, drums, brushing teeth, peek-a-boo... | https://github.com/sfd158/cmu-mocap (data from https://mocap.cs.cmu.edu) | Free for any use | `data/assets/motions/` |
| `lipsync` | Rhubarb Lip Sync 1.14.0, the version for this computer's system (Windows, Mac or Linux) | about 87 MB | Mouths that move with the real sounds of the voice, in any language (nine mouth shapes, moment by moment) | https://github.com/DanielSWolf/rhubarb-lip-sync/releases/tag/v1.14.0 | MIT (includes PocketSphinx, BSD) | `data/models/rhubarb/` |
| `photoreal` | Poly Haven: 31 sky photos (by time of day and weather) and 30 ground and floor surfaces (grass, leaves, sand, snow, stone, tiles, planks) | about 700 MB downloaded, 80 MB kept (the skies are made 4096 wide on the way) | Real skies with real clouds and real ground and room floors, in each place's own colours (film look only) | https://polyhaven.com (skies: HDRIs → pure skies; textures) | CC0 (no credit needed) | `data/assets/skies/`, `data/assets/surfaces/` |
| `animals` | Quaternius Farm Animals and Animal Pack Vol.2: cow, horse, zebra, pig, sheep, a pug (for "dog") and a cat, with their own walk, run and idle | about 9 MB downloaded, 4 MB kept | Animals the story names that really breathe, walk and run (cow, pig, sheep and zebra are only named with it) | https://opengameart.org/content/lowpoly-animated-farm-animal-pack and /content/animated-animales-low-poly | CC0 (no credit needed) | `data/assets/animals/` |
| `fonts` | Four Hindi caption fonts (Yatra One, Rozha One, Modak, Kalam) and Noto Color Emoji, from Google Fonts | about 27 MB | A Hindi show's caption font (Show settings → Hindi caption font); emoji in headings drawn on any computer | https://github.com/google/fonts (ofl/yatraone, rozhaone, modak, kalam, notocoloremoji) | OFL (no credit needed in videos) | `data/fonts/` |
| `instruments` | VCSL real instrument notes: piano, glockenspiel, marimba, harp, kalimba, vibraphone, xylophone (one loudness of each recorded note, cut to a few seconds) | about 140 MB downloaded, 12 MB kept | Each show's tune and the made-here music played on real instruments (Music page → Show tunes) | https://github.com/sgossner/VCSL | CC0 (no credit needed) | `data/assets/instruments/` |
| `walks` | 100STYLE: 18 walking styles of real people (plain, old, proud, sad, happy, angry, creeping, hurried, heavy, robot, zombie, march, monk, hands in pockets, skipping, tiptoe, penguin, chicken); only the forward walks are read out of the 1.5 GB zip | about 45 MB downloaded, 50 KB kept | Each character's walk fits who they are and how they feel | https://doi.org/10.5281/zenodo.8127870 | **CC BY 4.0: needs a credit line** in the video description or an About page (the line is in `data/assets/motions/WALKS_CREDIT.txt`) | `data/assets/motions/walks.json` |
| *(optional)* | Arabic speech model | 107 MB | Clipping videos in Arabic | In the app: **Settings → Speech models** | CC-BY-4.0 (NVIDIA) | `data/models/` |

- Fetch one group again on its own: `.\.venv\Scripts\python -m studio.fetch_assets 3d` (or `speech`, `voices`,
  `motions`, `sounds`, `cmu`, `lipsync`, `photoreal`, `animals`, `fonts`, `instruments`, `walks`).
- The CMU collection is part of the full download (the episodes use its acted movements); on its own: `.\.venv\Scripts\python -m studio.fetch_assets cmu`.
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
| [piper-phonemize-fix](https://pypi.org/project/piper-phonemize-fix/) | Turns text into speech sounds for the offline Piper voices (MIT; includes espeak-ng, GPL-3.0). Also installed by `fetch_assets piper` on computers set up before it was added |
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
2. **Characters:** designed once and kept in the series' character vault, each with a chosen voice. Open a character (Edit Look & Voice) to rename it: its look, picture and voice stay, and scripts written with the old name still find it. The bin on a character's card deletes it from the show; episodes already made keep it.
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
In **New Show**, the **🧪 Show Recipe** box has 6 rows of choices. Pick one in each (up to 4 worlds):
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
- **New Show** first asks "Start a new show?", so a stray click starts nothing. (A show's language is chosen there, and changed later in **✏️ Edit**.)
- **Story continuity**: *Episodes follow each other* (each picks up the last ending and open threads) or *Standalone
  episodes* (each a complete new adventure).
- **Build series from this** (your own story) also fills the recipe from your text.
- **⚙️ Fine-tune** (folded): the picture style for AI pictures (the 3D studio uses the recipe's Look), aspect and
  continuity.
- On the show page, the recipe is shown under the title. **✏️ Edit** beside it (or **✏️ Show settings**) changes
  anything chosen when the show was made: title, genre words,
  language, aspect ratio, story continuity, format and recipe. Changes apply to the next episodes; episodes already
  made stay as they are.
- **Pitches are kept** (`data/series/<show>/pitches.json`). **✨ Get 3 more ideas (Set N)** (shown once a set exists; before that, the one button in the middle) asks the AI once and adds a set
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
- **📚 Story plan** (below the pitches): your own stories, Story 1, 2, 3…. ✍️ Write the full story grows a 💭 short idea with a free AI (📋 Copy AI prompt, then paste its answer: read with no AI call) or PeakCut's AI; 🎧 Listen reads a story out with a timeline; 📥 Use this puts it in the idea box; ✍️ Write this script writes it. Each story then shows 📝 Script written · Episode N (with 📄 Open script) → ⏳ Episode N · in production → ✅ Episode N. Stories wait in their order: the one up next is the first not made into an episode, so an episode made from an AI pitch never skips one. The episode number everywhere is the real next one (it counts the episodes being made and queued too). A story with a script locks the idea box until you pick another; a made one keeps its row with greyed-out buttons. The stories are always numbered 1, 2, 3 with no gaps: remove one and the ones after it move up (made stories keep their numbers). Writing the same idea again (Take 2, 3…) tells the AI the takes before it, so each new take goes a clearly different way (new opening, trouble, twist and lines); its card says "told differently from Take 1", and a script from the plan says 📚 Story N · Take 2. Copy buttons turn green ✅ Copied for a moment.
- **AI Pitches** shows one ideas button at a time: the centre one before any ideas, then **✨ Get 3 more ideas (Set N)** at the top.
- **Script Review**: ✨ AI Write Scene rewrites one scene in place from the scenes around it; scenes are not added after a script is written (choose the scene count first, or Re-write Script).
- **Production** shows a **Getting ready** list before the first scene (new characters, acting, things, movements, places), each with a timer. On a resume, the steps already done show ♻️ Reused from before and take no time, and anything the AI could not make the first time is not asked for again. Step-by-step: [10_HOW_TO_START_GUIDE.md](10_HOW_TO_START_GUIDE.md) Step 3b.
- **Next-episode pitches** happen in different places; one always takes the cast somewhere new, and one picks up
  where the last episode ended. Open story threads, rivalries and scores are remembered from episode to episode.
- **📦 Things** (on the show page): the show's own things (a magic lamp, a school bag…) with a 3D picture of each.
  Click a colour dot to change that colour, **Redesign** with a wish ("with a red lid"), add or delete one.
- **Every line in the show's language**: if the AI writes a line in another language (an English narrator line in a
  Hindi show), it is rewritten in the show's language when the script is written and again when production starts
  (one AI request, only when needed), so the voice and the captions never switch language.
- Lines like "सेब टोकरी में हैं" or "the key is on the table" put the thing in the basket or on the table. A line
  that names a character who is not in the scene ("काश राजू यहाँ होता") shows them in a thought bubble.

### The series tabs, in the order an episode goes through them
**💡 AI Pitches → 📝 Script Review & Approval → 🎬 Production → 🎞️ Episodes**, then the show's world (👥 Character
Vault, 📍 Locations, 📦 Things: the objects its stories use, each pictured alone on a plain studio floor, deleted from
the 🗑 on its picture). The show's settings open from **✏️ Edit** beside its tags. Approving a script in Script Review & Approval sends it to Production, where it is followed
(progress, time left, Stop, Resume); Script Review stays free meanwhile, so the next episode's script can be reviewed
and approved (or queued) while one is being made. A slim banner on the other tabs shows the episode being made.

### Every script you write is kept (nothing paid for is lost)
- **Each script is kept beside the others** in `data/series/<series>/drafts.json`: writing a script from another
  suggestion, or from the same one again, or **Re-write Script**, adds a new one and never replaces one. The bar at the
  top of Script Review lists them ("Set 1 · Option 3 · title · time"): pick the one to review and make, delete the ones
  you don't want. Approving one (made now or queued) takes only that one out of the list.
- **On the ideas tab**, pitches are kept in numbered sets (`Set 1`, `Set 2`, ...) and the **AI Pitches** tab header counts ideas across all sets (e.g. `6 ideas for Ep 3`). A suggestion with a script shows **📝 Script written · Open it**, its button says **Write
  another** (a new AI request), and its set chip turns **brown with 📝**. ⏳ is being made, ✅ (green) is finished.
- **Every AI answer is saved the moment it arrives**, by the server, into the script it was asked for: each scene's
  acting (tried up to 3 times by itself), AI Write Scene, adding a scene, and the visual-prompt suggestions. A
  reload, a closed tab or a restart loses nothing; acting still being written when the page closed is asked again.
- **Deleting acting or scenes (`+ Add acting` & Health Gate)**: You can delete individual acting chips or delete a whole scene in Script Review. Any scene missing acting shows **⚠️ Not written** and disables **Approve & Start Full Production** until you click **`+ Add acting`** (or **`↻ Retry`**) or delete that scene.
- **Which episode a script becomes** is decided when you approve it: the next free number (after the finished
  episodes, the ones being made or stopped part-way, and the ones in the overnight queue). With six kept scripts,
  the first one approved is Episode 1, the next one approved Episode 2, and so on. Each tag says which episode it was
  written for ("for Ep 1"); in a continuing story, a script written before the latest episodes were made is marked
  **⚠**: it does not know what happened in them, so check its opening and ending, or write a fresh script.
- **Long scripts** show a running clock on their button (a 12-scene, 60-second Hindi episode takes 2–5 minutes); the
  other Write buttons wait until it is ready.

### When making an episode stops (an error, no internet, PeakCut closed)
Nothing is lost. The script is saved the moment production starts (`data/series/<series>/episodes/ep_NNN/script.json`).
On the stopped episode (the orange banner, the 🎬 Production tab, or its card) you get two buttons:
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
- **🌙 Overnight queue**: in Script Review & Approval press **🌙 Start in Queue** instead of Approve, for as many
  episodes as you like (any series). Open **🌙 Queue** at the top of the AI Series Studio (next to 🎬 Movements) and
  press **Start**. Episodes are made one after the other. If one fails, the reason is written next to it and the
  next one is made. **⏹ Stop** on the one being made pauses the queue. **⏸ Pause after this episode** finishes the
  current one first. The queue pauses by itself when the disk has less than 3 GB free. If PeakCut is closed, the
  queue comes back paused: press Start, and the episode it was making carries on, keeping what it had made.
  Waiting episodes can be moved up or down, opened (📝) or taken out (✕); their scripts stay saved.
  The queue list holds only what waits (and what was made or failed). An episode moves on its own: added → the queue;
  being made (by the queue, or started by hand with Approve or Resume, which takes it out of the queue) → **Being
  made now**; finished by the queue → **Made** in the queue's list. An episode already made is never made again by
  the queue, and one being made cannot be queued. Below the queue, **🎬 Being made now** lists both actively running (`●`) and stopped/interrupted (`⏸`) episodes from any
  series, with progress, time left, **Open**, **⏹ Stop**, **▶ Resume production**, **📝 Open the saved script**, and bulk **⏹ Stop all** / **▶ Resume all** controls.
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

After an episode is made, the finished video is also looked through for what a viewer would notice: a picture that
does not move for more than 3 seconds, a black picture, or more than 4 seconds of silence. Each shows in red under
its scene, with what to do (usually: make that scene again).

### Realistic episodes (roadmap Step 6)
What episodes do now, by themselves:
- **Smooth and clear (2 December, from the first two episodes of a show):** characters rest at least 7 seconds
  between the small steps PeakCut adds, never hop out and straight back, and never stand inside each other; nothing
  stands between the camera and who a shot is about (it is hidden for that moment); the fog never whites out a high
  shot; there is no flash cut, no close-up of something too small to see, and a shot of the place alone lasts at most
  5 seconds before the narration goes on over the characters. Times, places, walls and floors, body parts and worn
  clothes are never made into things; "गाड़ी" in a scene with a cart is that cart; several of one thing stand apart.
- **Characters only say their words:** a line written as "…बैठते हुए कहती हैं कि बेटा…" becomes "(…बैठते हुए) बेटा…":
  the telling is acted, only the words are spoken. The word being said lights up **yellow** in the captions.
- **No shaking picture:** a scared character gives one short shiver as the fright comes, then holds a tense pose; feelings move the body, never where the character stands, so the camera never shakes with them.
- **Smoother pictures (2 December):** the camera eases after people instead of jerking with each step; feelings,
  faces, walks and turns come on smoothly; blinks and glances are natural; things that move fast get a little
  motion blur, like a film camera. With `fetch_assets lipsync`, mouths follow the real sounds of the voice.
- **Real skies and ground (2 December):** with `fetch_assets photoreal`, outdoor scenes in the film look get a real
  photo sky (real clouds, sunsets, night skies, grey rain skies, matched to the time of day and weather, the sun where
  the scene's light comes from) and real ground; rooms get real floors (tiles, terrazzo, planks, parquet). Each place
  keeps its own colours: the photo adds the real detail. The same place keeps the same sky. The toon look, space,
  the plain studio and horror's dark scenes stay as they were.
- **Real animals (2 December):** with `fetch_assets animals`, a dog, cat, horse, cow, pig, sheep or zebra the story
  names is a real animal that breathes, looks about, and runs when it comes in or runs off, life-size, side on like a
  picture book. Two things named one after the other are never put in the same spot. Talking animal characters keep
  their cartoon bodies.
- **Hindi caption font (2 December):** Show settings → **Hindi caption font**: Noto Sans (clear, as before), Yatra One
  (storybook), Modak (bubbly, for little children), Rozha One (bold drama) or Kalam (handwritten). Needs
  `fetch_assets fonts`; without it the captions stay in Noto Sans.
- **Music page (2 December):** Series Studio → **🎵 Music**. *Show tunes*: hear each show's own tune (it opens and
  closes every episode) and pick the instrument it is played on (piano, glockenspiel, marimba, harp, kalimba,
  vibraphone, xylophone, or the old synth); "Chosen for the show" picks one that fits its music. *Tracks by mood*:
  play every track, **turn off** one you do not want (it stays in its folder but is never picked; turn it on again
  any time), **move** one to the mood it fits better, and **add** your own files. Nothing is deleted from there. The
  real instrument sounds need `fetch_assets instruments`; without it the tunes stay on the synth.
- **Walking styles (2 December):** with `fetch_assets walks`, characters walk like real people, and the walk fits who
  they are and how they feel: a king walks proudly, a soldier or a guard marches, an old person walks slowly and
  bent, a thief tiptoes, a robot walks like a robot, a sad character walks with the head down, a happy child skips,
  someone in a hurry rushes. Animals keep their own walk; a run told by the narrator keeps its run. The walks come
  from 100STYLE (CC BY 4.0): when posting, add the credit line from `data/assets/motions/WALKS_CREDIT.txt` to the
  video description (to be added automatically with the posting step).
- **Checks you will see:** each scene's numbers in "What's on screen" (shots, wide-to-close jumps, how much moves),
  and a warning when the picture shakes or stops and jumps. A kept script shows **🔁 Original** or which earlier
  episode it is too like (YouTube can treat repeated stories as reused content); it never blocks Approve.
- **Scenes that follow on:** the next scene in the same place keeps the time of day, the weather and where everyone
  stood. Captions move to the top while a face would be under them. Pauses between lines fit the moment.
- **Voices and captions:** a line marked "(on the phone)" or "(on the loudspeaker)" sounds like it; a monster
  sounds deep. Show settings → **Caption letters**: Hindi in देवनागरी or in Roman letters (Hinglish).
- **Britain:** a show set in London or an English village gets red phone and post boxes, lamps, brick terraces,
  stone walls and hedges. Every episode opens and closes with the show's own tune.
- **What an episode keeps when it is finished (2 December):** the episode and its short, its script, "What's on
  screen", every scene's voices and narration, captions, mouth shapes and 3D description, and any AI pictures and AI
  video clips (with what they were made from; a remake uses them again instead of paying again). Only the big
  per-scene videos are deleted, because they can be made again for free. The show's suggestions (pitches) and kept
  scripts live in the show's own folder and are never touched by this.
- **Production Queue → Completed / Failed:** every episode made (or that failed) in every show, newest first, with
  🎬 Watch and 📝 its script, whether it was started from Approve or from the queue.
- **Nobody stands inside things:** walking to a thing stops clear of it, measured by its real size (a cart is about 5 m with its bullock); sitting on a cart, car or bench puts them on its seat; a long gown or saree folds over the lap when sitting.
- **No two episodes alike:** every episode is built on a different story shape (a chase, a race against time, a
  mystery trail, a plan that goes wrong, a journey, a competition, a mix-up, a rescue, building something, a newcomer,
  a big day, a secret, a role swap, two groups, a flashback, a night adventure), chosen to suit the show and not used
  in its latest episodes; the three ideas offered each have a different one. Inside an episode, scenes are a mix of
  action, chases, travel, discoveries, comedy, montages and quiet moments: at most a third are mainly talk, never two
  in a row, and in every scene the characters are doing something (searching, carrying, building, running).
- **The camera** holds each shot 5–8 seconds and moves slowly (a push in, a drift, an arc, a follow), changing one
  size at a time; scenes change with movement, never a fade: the camera rises away and comes down into the next
  place, goes up into the sky when time passes ("a few days later", night, morning through dawn colours).
- **Acting:** what is in brackets in a line is acted, not read out ("(अपनी पूँछ हिलाते हुए)" wags the tail); what the
  narrator says someone does or feels is acted at those words, with the camera following them; people in a talk face
  each other; each scene opens its own way (already there and busy, arriving from the back, from the side, together,
  or a reveal).
- **Sound:** claps, cloth, bites and steps match what people do; voices have a little room sound indoors and an echo
  in caves, temples and halls; a robot sounds like a robot.
- **The episode** opens with the show's title card (and "last time" from episode 2 on) and ends with "see you in the
  next episode".
- **Music:** `python -m studio.fetch_assets music` puts 136 credit-free tracks in 16 mood folders in
  `data/music/<mood>/`; add your own there too (only music that needs no credit, for now). Each scene's music follows
  its place (a temple sounds devotional, a village bazaar like folk music, a space station like synths, a festival
  upbeat, night soft) and the feeling of its lines; an episode never uses the same track twice.
- **Your own sounds:** Put your own sound recordings in `data/music/sfx/`,
  named as in its `README.txt` (`dog_bark.wav`); several takes of one sound (`dog_bark_2.wav`, `dog_bark_3.wav`) are
  used in turn, so a dog does not bark the same recording every time.

- **No internet for the voices:** a line is spoken by an offline voice of the same language and gender instead
  (Kokoro for Hindi and English, after `python -m studio.fetch_assets voices`; Piper for Spanish, after
  `python -m studio.fetch_assets piper`), so making carries on. With no offline voice for that language it stops and
  Resume carries on later, as before. `PEAKCUT_OFFLINE_VOICE=0` in `.env` turns this off (an episode then always
  keeps its own voices).
- **A finished episode's folder keeps only what is used afterwards:** the episode video, the 9:16 short,
  `script.json` (Script Review, pitches), `onscreen.json` (What's on screen), `progress.json` and the narrator's
  audio. Every working file (each scene's voices, captions, mouth shapes, 3D description, AI pictures and clips,
  scene videos) is deleted once the master and short are made, so a finished episode cannot reuse its scenes. A
  stopped or failed episode keeps everything, so Resume still works.
- **Background sounds:** `python -m studio.fetch_assets ambient` (part of the full download) gets 349 real recordings from BigSoundBank.com (free, no credit needed) into `data/music/ambient/<kind>/`: birds, rain, wind, water, sea, night insects and frogs, farm, crowd, traffic, station, train, children playing, room, cave, hospital, factory, fire, church. Each scene gets the kind that fits its place, time and weather, a different recording per episode. **Your own recordings:** drop any .ogg, .mp3, .wav or .flac into the kind's folder (any name not starting with `bsb_`); when a folder has your own, only yours are used for that kind. For one particular place (a temple, a ghat, an Indian bazaar), drop recordings into `data/music/ambient/places/<place>/` (a folder for each of the 57 places is made for you, 33 of them already holding recordings that fit: beach waves, castle halls, a covered market, forest, jungle birds...; temple, ghat and the others are left for yours); scenes there by day then play those instead of the general kind. Its `night/` folder is for night scenes there (empty: the usual crickets). Rain and wind are still added on top. Your own music works the same way in `data/music/<mood>/`.

Restart PeakCut once after updating so these take effect.

### Movements
Every action a script names is acted out by itself: the hand-made actions first, then 135 movements recorded from
real people (acting like animals, crying, laughing, playing drums, brushing teeth, peek-a-boo...), and anything else
is designed once by the AI and reused in every later episode.

To see or manage them, press **🎬 Movements** at the top of the AI Series Studio (next to **New Show**). It is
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
