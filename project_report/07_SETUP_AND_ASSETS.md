# Clipper — Setup System & Downloaded Assets

How a computer is set up, what is downloaded, where it lives, and how to add something new. The step-by-step guide
for people is in [02_USER_GUIDE.md](02_USER_GUIDE.md) (sections 1–4); this chapter is the technical side.

---

## 1. The Two Scripts

| Script | Windows | Mac / Linux | What it does |
| :--- | :--- | :--- | :--- |
| **Setup** (once, safe to repeat) | `setup.bat` | `sh setup.sh` | Makes `.venv`, installs `requirements.txt`, runs `python -m studio.fetch_assets` |
| **Start** | `start.bat` | `sh start.sh` | Starts the server (`python -m studio.server`) and opens http://127.0.0.1:8765 |
| **Start while changing code** | `start.bat dev` | `PEAKCUT_AUTO_RELOAD=1 sh start.sh` | Restarts by itself whenever a code file changes |

Both are part of the code (the `.gitignore` ignores other `.bat` files, with exceptions for these two). VS Code's
**F5** and its "dev" task run the server directly with auto-reload (`.vscode/`, this laptop only).

```mermaid
flowchart LR
    A["Install Python, Git,<br/>FFmpeg, Chrome/Edge"] --> B["git clone"]
    B --> C["setup.bat"]
    C --> C1[".venv"]
    C --> C2["pip install -r requirements.txt"]
    C --> C3["python -m studio.fetch_assets"]
    C3 --> D["data/ folder ready"]
    D --> E["start.bat"]
    E --> F["http://127.0.0.1:8765"]
```

---

## 2. Two Kinds of Downloads

| Kind | Listed in | Installed by | Published with the code? |
| :--- | :--- | :--- | :--- |
| **Python packages** | `requirements.txt` (exact versions) | `pip install -r requirements.txt` | The list is; the packages come from PyPI |
| **Models, voices, libraries, sounds** | `studio/fetch_assets.py` | `python -m studio.fetch_assets` | No: they live in `data/`, which is never published |
| **Programs** (FFmpeg, Chrome/Edge) | checked by `fetch_assets` | by hand (links in the guide) | No |

**The rule** (also in `AGENTS.md`): anything new Clipper downloads is added to `studio/fetch_assets.py`, and any new
Python package to `requirements.txt`, so a new computer gets it from the same two commands.

---

## 3. `studio/fetch_assets.py`

### 3.1 Commands
```cmd
.\.venv\Scripts\python -m studio.fetch_assets            everything missing (speech, 3d, voices, motions, sounds)
.\.venv\Scripts\python -m studio.fetch_assets status     what is there, what is missing, the programs
.\.venv\Scripts\python -m studio.fetch_assets 3d         one group only
.\.venv\Scripts\python -m studio.fetch_assets cmu        only the motion-capture collection (part of the full download) (1 GB download, about 3 GB unpacked)
```
`status` exits with code 1 when something needed is missing, so scripts can check it.

### 3.2 The groups

| Group | Contents | Size | Source | Licence | Folder in `data/` | Used by |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `speech` | Parakeet TDT 0.6b v2 (int8) | 480 MB | https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2 | CC-BY-4.0 | `models/` | `transcribe.py` (via `fetch_model.py`) |
| `voices` | Kokoro int8, many languages | 132 MB | https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2 | Apache-2.0 | `models/kokoro-int8-multi-lang-v1_0/` | `kokoro.py` |
| `3d` | 22 Kenney packs (nature, city ×3, car, food, furniture, space, train, castle, pirate, holiday, survival, fantasy town, graveyard, platformer, mini-shop, mini-dungeon, mini-arena, retro-urban, modular-buildings, toy-car) and 6 KayKit packs (`KAYKIT_PACKS`: .gltf turned into .glb and scaled by `models.FOREIGN_SCALE`) | 100 MB | https://kenney.nl/assets/{pack} (the site's download button hands out each file) · https://github.com/KayKit-Game-Assets/{repo}/archive/refs/heads/main.zip | CC0 | `assets/models/_zips/` → unpacked to `assets/models/lib/` + `models.json` | `anim3d/models.py`, `web/studio3d/models.js` |
| `motions` | Quaternius Universal Animation Library 1 and 2 (89 clips, glTF); then turned into 43 movements (`assets/motions/library.json`, by `anim3d/motion_library.py`) | 25 MB | https://opengameart.org/sites/default/files/universal_animation_librarystandard.zip · …/universal_animation_library_2standard.zip | CC0 | `assets/motions/source/quaternius/`, `assets/motions/library.json` | Motion Vault (Stage 5b) |
| `sounds` | `swish`, `boom` (HyperFrames) + 37 numbered foley variations from 3 Kenney Audio packs (`impact-sounds`, `rpg-audio`, `interface-sounds`: `step_*_1..3`, `thud_1..3`, `knock_1..3`, `bell_1..2`, `door_creak_1..3`, `rustle_1..3`, `set_down_1..3`, `pop_1..3`, `sparkle_1..2`, `tada`, `clock_tick_1..2`), normalized with ffmpeg | ~5 MB | https://raw.githubusercontent.com/heygen-com/hyperframes/main/skills/media-use/audio/assets/sfx/ · https://kenney.nl/assets/{pack} | Pixabay licence / CC0 | `music/sfx/` (+ `CREDITS.txt`) | `sfx.py` (built-in sounds are used without them) |
| `music` | 249 FreePD instrumental tracks in 16 mood folders (`MUSIC_TRACKS` in `fetch_assets.py`) | about 1 GB | https://raw.githubusercontent.com/0lhi/FreePD/stream/{category}/{file} | CC0 | `music/<mood>/` (+ `CREDITS.txt`) | `soundtrack.py` (`music_track`, `scene_mood`: the scene's feeling and place pick the folder; made-here music when a folder is empty) |
| `ambient` | 349 BigSoundBank.com recordings in 18 kinds (`studio/ambient_sounds.json`, `fetch_ambient`), each cut to the middle 3 minutes, one channel, Vorbis q1 | about 300 MB (about 1.3 GB downloaded) | https://bigsoundbank.com/UPLOAD/ogg/{number}.ogg (licence page https://bigsoundbank.com/licenses.html, checked 1 December 2026) | CC0-like, no credit needed | `music/ambient/<kind>/bsb_<number>.ogg`; copies for 33 places (`_places` in the list) in `music/ambient/places/<place>/` and `<place>/night/`; an empty folder pair for every other place | `soundtrack.ambience_track` (your own files in the kind's folder first, then the downloaded ones, then a close kind, then made here), `sfx.scene_beds` (a place folder with recordings first, its `night/` folder at night; else place, time and weather pick the kind) |
| `piper` | vits-piper es_ES-davefx-medium, es_MX-ald-medium, and `piper-phonemize-fix==1.2.2` installed with pip (`PHONEMIZER`) | 135 MB | https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-{voice}.tar.bz2 | Recordings CC0 / Unlicense (MODEL_CARD on huggingface.co/rhasspy/piper-voices); Piper MIT, sherpa-onnx Apache-2.0 | `assets/voices/piper/` | `piper.py` (voice picker; the offline voice when the online one is unreachable, `tts.offline_voice`) |
| `cmu` | CMU motion capture, BVH (2,548 clips); 82 acted ones are added to `library.json` after the download | 1 GB download, about 3 GB unpacked | https://github.com/sfd158/cmu-mocap/archive/refs/heads/master.zip | Free for any use | `assets/motions/source/cmu/` | Motion Vault (Stage 5b) |
| `lipsync` | Rhubarb Lip Sync 1.14.0 (Windows, macOS or Linux build) | about 87 MB | https://github.com/DanielSWolf/rhubarb-lip-sync/releases/download/v1.14.0/Rhubarb-Lip-Sync-1.14.0-{Windows,macOS,Linux}.zip | MIT (PocketSphinx BSD) | `models/rhubarb/` | `lipsync.py`: each scene's voice → mouth shapes (`<scene>.mouth.json`), the 3D mouths follow them (`runtime.js` `mouthAt`); without it the mouths move from the words' timings |
| `photoreal` | Poly Haven pure-sky photos (31, tone-mapped JPG, made 4096×2048) and 1K ground and floor textures (30: colour, normal, roughness) | about 700 MB down, 80 MB kept | https://dl.polyhaven.org/file/ph-assets/HDRIs/extra/Tonemapped%20JPG/{id}.jpg and the addresses from https://api.polyhaven.com/files/{id} | CC0 | `assets/skies/` (+ `skies.json`: sun place, brightness, horizon colour), `assets/surfaces/<id>/` (+ `surfaces.json`: tile size, average colour) | `anim3d/photoreal.py` picks by place, time and weather; `web/studio3d/photo.js`: the sky dome in the scene's own colours melting into the fog, real ground and floors in the set's own colour; film look only |
| `animals` | Quaternius Farm Animals + Animal Pack Vol.2 (FBX; only the 7 used are kept: cow, horse, zebra, pig, sheep, pug as dog, cat) | about 9 MB down, 4 MB kept | https://opengameart.org/sites/default/files/Farm%20Animals%20by%20%40Quaternius.zip and .../Animal%20Pack%20Vol.2%20by%20%40Quaternius.zip | CC0 | `assets/animals/<name>.fbx` | `anim3d/animals.py` (which ones, their size and colours), `props.look_of` → `{"animal"}`; `web/studio3d/animals.js` reads them with three.js' FBXLoader (vendored, r160) and plays idle / walk / run from the time |
| `fonts` | YatraOne-Regular, RozhaOne-Regular, Modak-Regular, Kalam-Bold, NotoColorEmoji (+ each OFL.txt) | about 27 MB | https://raw.githubusercontent.com/google/fonts/main/ofl/{yatraone,rozhaone,modak,kalam,notocoloremoji}/ | OFL | `fonts/` (the data folder's caption fonts) | `render.HINDI_FONTS` / `hindi_font()` by the series' `caption_font` (Show settings); `render.EMOJI_FONTS` ends with the downloaded Noto Color Emoji; `_Font` measures a downloaded font from the data folder |
| `instruments` | VCSL notes: Upright Piano Yamaha (Sustains, vl2), Glockenspiel (medium), Marimba (med), Folk Harp (Normal v2), Kalimba Tanzania (pluck), Vibraphone and Xylophone (Soft Mallets); each made mono 32 kHz FLAC, a few seconds | about 140 MB downloaded, 12 MB kept | https://github.com/sgossner/VCSL (files listed from the GitHub API, fetched from raw.githubusercontent.com) | CC0 | `assets/instruments/<instrument>/<midi>.flac` + `instruments.json` | `instruments.note()`; `soundtrack._motif` (the show's tune, series `tune_instrument`, else `instruments.tune_for`); `music.real_lead` (made-here melodies; cache `music3_*`) |
| `walks` | 100STYLE `<Style>/<Style>_FW.bvh` for the 18 styles in `walks.STYLES`, read out of the zip by HTTP range requests; each measured into its median step (24 poses) | about 45 MB downloaded, 50 KB kept | https://zenodo.org/records/8127870 (100STYLE.zip) | CC BY 4.0 (credit line: `WALKS_CREDIT.txt`) | `assets/motions/walks.json` | `walks.style_for()` in `director._walk_styles` (each walk segment's `style`, the cast's `walk_styles`); `motion.js styledWalk` |

The Arabic speech model (107 MB) stays optional and is added in the app (**Settings → Speech models**,
`fetch_model.py`).

### 3.3 How it downloads safely
- **Whole or nothing:** each file is written to `<name>.part` and renamed only when complete; archives unpack into
  a `.part` folder that is moved into place only when whole. A cut-off download never leaves a broken file.
- **Skip what is there:** each group checks its files first, so running it again only fetches what is missing.
- **Archives cannot write outside their folder:** every name inside a zip or tar is checked first.
- **One group failing does not stop the others;** the summary at the end says which failed.
- **A connection that goes quiet for 60 s** gives up instead of hanging.

### 3.4 Checked on 29 November 2026
- On an empty data folder, the command started downloading (stopped on purpose, to avoid fetching 700 MB again).
- All 23 download addresses answered (HTTP 200).
- The installed Python packages match `requirements.txt` exactly; `pip check` found no broken packages.
- Every Python import in `studio/` is covered by `requirements.txt` (the only others come with FastAPI, or belong to
  the one-time Colab tool `tools/export_arabic_model.py`).

---

## 4. What Is Already Inside the Code (Nothing to Download)

| What | Where | Licence |
| :--- | :--- | :--- |
| Caption fonts (Anton, Poppins, Noto Sans Devanagari, ...) | `studio/fonts/` | SIL Open Font License / Apache |
| Facecam finder (OpenCV YuNet) | `studio/models/face_detection_yunet_2023mar.onnx` | MIT |
| 3D engine (three.js r160, glTF loader) | `web/studio3d/vendor/` | MIT |
| Most sound effects, and music for an empty mood folder | made with numpy at run time (`music.py`, `sfx.py`) | — |

---

## 5. The `data/` Folder

```text
data/
├── models/                       speech model, Kokoro voices (fetch_assets)
├── assets/
│   ├── models/_zips/             Kenney packs as downloaded (fetch_assets 3d)
│   ├── models/lib/               unpacked models + models.json catalogue
│   ├── motions/source/           Quaternius and CMU motion recordings
│   ├── motions/library.json      the recordings turned into movements our characters play
│   ├── motions/vault.json        movements the AI designed (learned once, kept)
│   ├── motions/state.json        how often each movement is used; recorded ones turned off
│   └── motions/previews/         a movement's little looping preview, made when ▶ Preview is pressed
├── music/sfx/                    your own sound files win over the built-in ones
├── fonts/                        caption fonts, copied from studio/fonts on start
├── series/                       AI Studio: series, episodes, characters, places, things
├── production_queue.json         the 🌙 overnight queue (episodes waiting, made, failed)
├── render_speed.json             how fast this computer makes each kind of episode (for the time left)
├── users/                        clipping: videos and clips per user
├── peakcut.db                    the database
└── ai.json                       the AI settings saved in the dashboard (your key)
```

Moving to a new laptop: copy `data/` and `.env` (your work, settings and the downloads), then run `setup.bat`; it
only fetches what is missing.

---

## 6. Adding Something New to Download

1. Add a group (or extend one) in `studio/fetch_assets.py`: the address, a `have_...()` check, and a `fetch_...()`
   that uses `_download` / `_unzip` (whole-or-nothing).
2. Add it to `GROUPS` (and to `EVERYTHING` unless it is optional and large).
3. Add a row to the table in [02_USER_GUIDE.md](02_USER_GUIDE.md) section 2.1 and in section 3.2 above.
4. Run `.\.venv\Scripts\python -m studio.fetch_assets status` to check it shows up.
