"""Neural Text-to-Speech Engine for PeakCut/Clipper.
Uses edge-tts to generate studio-grade multi-character voiceovers
and extracts millisecond-exact word boundaries for animated subtitles.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path
import re
import edge_tts

from studio import config

log = logging.getLogger("peakcut.tts")

SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi (हिंदी)",
    "es": "Spanish (Español)",
    "fr": "French (Français)",
    "de": "German (Deutsch)",
    "ja": "Japanese (日本語)"
}

VOICE_CATALOG = [
    # English (US, GB, IN)
    {"id": "en-US-ChristopherNeural", "name": "Christopher (Friendly Narrator)", "lang": "en", "gender": "male"},
    {"id": "en-US-JennyNeural", "name": "Jenny (Warm Female / Motherly)", "lang": "en", "gender": "female"},
    {"id": "en-US-AnaNeural", "name": "Ana (Cute Child / Toddler)", "lang": "en", "gender": "female"},
    {"id": "en-US-EricNeural", "name": "Eric (Playful / Boyish)", "lang": "en", "gender": "male"},
    {"id": "en-US-GuyNeural", "name": "Guy (Casual / Dynamic)", "lang": "en", "gender": "male"},
    {"id": "en-GB-SoniaNeural", "name": "Sonia (British Storybook)", "lang": "en", "gender": "female"},
    {"id": "en-IN-NeerjaNeural", "name": "Neerja (Indian English Female)", "lang": "en", "gender": "female"},
    {"id": "en-IN-PrabhatNeural", "name": "Prabhat (Indian English Male)", "lang": "en", "gender": "male"},
    # Hindi (हिंदी)
    {"id": "hi-IN-MadhurNeural", "name": "Madhur (मधुर - Warm Hindi Narrator)", "lang": "hi", "gender": "male"},
    {"id": "hi-IN-SwaraNeural", "name": "Swara (स्वरा - Expressive Hindi Female)", "lang": "hi", "gender": "female"},
    # Spanish
    {"id": "es-ES-AlvaroNeural", "name": "Alvaro (Spanish Male)", "lang": "es", "gender": "male"},
    {"id": "es-ES-ElviraNeural", "name": "Elvira (Spanish Female)", "lang": "es", "gender": "female"},
    {"id": "es-MX-DaliaNeural", "name": "Dalia (Mexican Spanish Female)", "lang": "es", "gender": "female"},
    # French
    {"id": "fr-FR-HenriNeural", "name": "Henri (French Male)", "lang": "fr", "gender": "male"},
    {"id": "fr-FR-DeniseNeural", "name": "Denise (French Female)", "lang": "fr", "gender": "female"},
    # German
    {"id": "de-DE-ConradNeural", "name": "Conrad (German Male)", "lang": "de", "gender": "male"},
    {"id": "de-DE-KatjaNeural", "name": "Katja (German Female)", "lang": "de", "gender": "female"},
    # Japanese
    {"id": "ja-JP-KeitaNeural", "name": "Keita (Japanese Male)", "lang": "ja", "gender": "male"},
    {"id": "ja-JP-NanamiNeural", "name": "Nanami (Japanese Female)", "lang": "ja", "gender": "female"},
]


def list_voices(lang: str | None = None, extras: bool = False) -> list[dict]:
    """Returns curated voices for character dialogues and narration.
    extras: also the offline Kokoro and Piper voices (studio/kokoro.py, studio/piper.py), last. Only the voice
    picker asks for them, so automatic casting and default narrators never use them."""
    from studio import kokoro, piper
    pool = VOICE_CATALOG + (kokoro.catalog() + piper.catalog() if extras else [])
    if not lang or lang.lower() == "all":
        return pool
    tgt = lang.lower()
    return [v for v in pool if v["lang"].lower() == tgt or tgt in v["id"].lower()]


def default_voice_for_lang(lang: str = "en") -> str:
    """Returns the primary recommended narrator voice for a given language."""
    voices = list_voices(lang)
    if voices:
        return voices[0]["id"]
    return "en-US-ChristopherNeural"


def _split_into_tts_chunks(text: str, max_chars: int = 320) -> list[str]:
    """Splits long text by sentence boundaries into manageable chunks for robust TTS delivery."""
    raw_sentences = re.split(r'([।!?\.\n]+)', text)
    sentences = []
    curr = ""
    for s in raw_sentences:
        if re.match(r'^[।!?\.\n]+$', s):
            curr += s
            if curr.strip():
                sentences.append(curr.strip())
            curr = ""
        else:
            if curr.strip():
                sentences.append(curr.strip())
            curr = s
    if curr.strip():
        sentences.append(curr.strip())

    chunks = []
    current_chunk = ""
    for s in sentences:
        if not s:
            continue
        if len(current_chunk) + len(s) + 1 <= max_chars:
            current_chunk = f"{current_chunk} {s}".strip() if current_chunk else s
        else:
            if current_chunk:
                chunks.append(current_chunk)
            current_chunk = s
    if current_chunk:
        chunks.append(current_chunk)
    return chunks if chunks else [text]


MP3_BYTES_PER_SEC = 48000 / 8  # edge-tts sends 24 kHz 48 kbit/s mono MP3


class VoiceServiceError(RuntimeError):
    """Microsoft's voice service could not be reached (usually the internet): the scene would be silent."""


class UnknownVoice(RuntimeError):
    """The voice service answered but made no sound: the voice does not exist (or cannot say this text)."""


_FEMALE_VOICE_NAMES = {"neerja", "swara", "jenny", "aria", "ana", "sonia", "elvira", "dalia", "denise", "katja",
                       "nanami", "ananya", "aarti", "kavya", "pallavi", "shruti", "michelle", "libby", "natasha",
                       "clara", "emma", "ava", "sara", "jane", "nancy", "aashi", "aditi", "kajal", "isha"}


def usable_voice(voice_id: str) -> str:
    """A voice that exists: this one when it is in the catalogue, else one of the same language and the same
    gender (e.g. the made-up 'hi-IN-NeerjaNeural' → 'hi-IN-SwaraNeural')."""
    from studio import kokoro, piper
    if any(v["id"] == voice_id for v in VOICE_CATALOG):
        return voice_id
    vid = str(voice_id or "")
    if piper.is_piper(vid):   # a downloaded Piper voice: kept while it is there, else a voice of its language
        name = vid[len(piper.PREFIX):]
        if name in piper.VOICES and piper.ready(name):
            return vid
        lang, gender = piper.VOICES.get(name, ("es", "male", "", ""))[:2]
        same = [v for v in list_voices(lang) if v["gender"] == gender] or list_voices(lang) or list_voices("en")
        return same[0]["id"]
    if kokoro.is_kokoro(vid):   # an offline voice you picked: kept while its model is there, else a voice like it
        if kokoro.available() and vid[len(kokoro.PREFIX):] in kokoro.VOICES:
            return vid
        _sid, lang, gender, _n = kokoro.VOICES.get(vid[len(kokoro.PREFIX):], (0, "hi", "female", ""))
        same = [v for v in list_voices(lang) if v["gender"] == gender] or list_voices(lang) or list_voices("en")
        return same[0]["id"]
    name = vid.split("-")[-1].replace("Neural", "").lower()
    gender = "female" if name in _FEMALE_VOICE_NAMES else "male"
    cands = [v for v in VOICE_CATALOG if v["id"].startswith(vid[:5])] or list_voices(vid[:2]) or list_voices("en")
    same = [v for v in cands if v["gender"] == gender] or cands
    return same[0]["id"]


async def _stream_tts_chunk(chunk_text: str, voice_id: str, retries: int = 5, rate: str = "+0%",
                            pitch: str = "+0Hz") -> tuple[bytes, list[dict], float]:
    """Synthesizes a single chunk with automatic retry and word boundary capture.
    Raises UnknownVoice when the service makes no sound for this voice, VoiceServiceError when it cannot be
    reached after waiting about half a minute (2, 4, 8, 16 s between tries)."""
    last = None
    for attempt in range(retries):
        try:
            communicate = edge_tts.Communicate(chunk_text, voice_id, rate=rate, pitch=pitch, boundary="WordBoundary")
            audio_bytes = bytearray()
            words = []
            max_end = 0.0
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_bytes.extend(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    st = chunk["offset"] / 10_000_000.0
                    dur = chunk["duration"] / 10_000_000.0
                    end = st + dur
                    if end > max_end:
                        max_end = end
                    words.append({
                        "w": chunk["text"],
                        "s": round(st, 3),
                        "e": round(end, 3)
                    })
            if audio_bytes:
                # the real length of the audio (it ends in silence after the last word), so the next chunk's
                # words line up with the sound instead of drifting earlier and earlier
                return bytes(audio_bytes), words, max(max_end, len(audio_bytes) / MP3_BYTES_PER_SEC)
            last = UnknownVoice("no audio")
        except Exception as e:
            log.warning("TTS chunk attempt %d failed for voice %s: %s", attempt + 1, voice_id, e)
            last = UnknownVoice(str(e)) if "No audio was received" in str(e) else e
        if isinstance(last, UnknownVoice) and attempt >= 1:   # asked twice, no sound: not the internet
            raise last
        if attempt < retries - 1:
            await asyncio.sleep(2.0 * 2 ** attempt if not isinstance(last, UnknownVoice) else 1.0)
    if isinstance(last, UnknownVoice):
        raise last
    raise VoiceServiceError(f"Could not reach the voice service: {last}")


async def _stream_tts(text: str, voice_id: str, out_audio: Path, rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    """Robust multi-chunk TTS stream processing with offset-tracked word boundaries."""
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    chunks = _split_into_tts_chunks(text, max_chars=320)
    all_words = []
    current_time_offset = 0.0

    with open(out_audio, "wb") as f_out:
        for chunk in chunks:
            raw_audio, chunk_words, chunk_duration = await _stream_tts_chunk(chunk, voice_id, rate=rate, pitch=pitch)
            if raw_audio:   # (a chunk that fails raises: a line is never left half-said)
                f_out.write(raw_audio)
                for w in chunk_words:
                    all_words.append({
                        "w": w["w"],
                        "s": round(w["s"] + current_time_offset, 3),
                        "e": round(w["e"] + current_time_offset, 3)
                    })
                current_time_offset += chunk_duration
            else:
                log.error("Failed to synthesize chunk: %s", chunk[:40])

    return all_words


def offline_voice(voice_id: str) -> str | None:
    """An offline voice for when the online one cannot be reached: Kokoro for Hindi and English, Piper for Spanish;
    the same gender where there is one. None when nothing for that language is downloaded, or when
    PEAKCUT_OFFLINE_VOICE=0 (then making stops and waits for the internet, as before)."""
    from studio import kokoro, piper
    if str(config.env("PEAKCUT_OFFLINE_VOICE") or "1").strip() in ("0", "false", "no", "off"):
        return None
    vid = str(voice_id or "")
    known = next((v for v in VOICE_CATALOG if v["id"] == vid), None)
    lang = (known or {}).get("lang") or vid[:2].lower()
    name = vid.split("-")[-1].replace("Neural", "").lower()
    gender = (known or {}).get("gender") or ("female" if name in _FEMALE_VOICE_NAMES else "male")
    pool = [v for v in kokoro.catalog() + piper.catalog() if v["lang"] == lang]
    pick = next((v for v in pool if v["gender"] == gender), pool[0] if pool else None)
    return pick["id"] if pick else None


def synthesize_scene_voice(text: str, voice_id: str, out_audio: Path, rate: str = "+0%", pitch: str = "+0Hz") -> list[dict]:
    """Synchronous wrapper to synthesize speech and extract word boundaries."""
    if not text.strip():
        return []
    from studio import kokoro, piper
    if piper.is_piper(voice_id):
        voice_id = usable_voice(voice_id)   # (the voice may have been removed since it was picked)
        if piper.is_piper(voice_id):
            try:
                return piper.synthesize(text, voice_id, out_audio, rate=_pct(rate), pitch=_hz(pitch))
            except Exception as e:  # noqa: BLE001
                log.error("Piper voice %s failed: %s", voice_id, e)
                return []
    if kokoro.is_kokoro(voice_id):
        voice_id = usable_voice(voice_id)   # the model folder may have been removed since the voice was picked
        if kokoro.is_kokoro(voice_id):
            try:
                return kokoro.synthesize(text, voice_id, out_audio, rate=_pct(rate), pitch=_hz(pitch))
            except Exception as e:  # noqa: BLE001
                log.error("Kokoro voice %s failed: %s", voice_id, e)
                return []
    try:
        return asyncio.run(_stream_tts(text, voice_id, out_audio, rate=_pct(rate), pitch=_hz(pitch)))
    except UnknownVoice:
        # a voice that does not exist (an AI may invent one): a real voice of the same language and gender
        alt = usable_voice(voice_id)
        if alt != voice_id:
            log.warning("voice %s does not exist; using %s", voice_id, alt)
            try:
                return asyncio.run(_stream_tts(text, alt, out_audio, rate=_pct(rate), pitch=_hz(pitch)))
            except UnknownVoice:
                pass
        log.error("no sound for this line with voice %s: %.40s", voice_id, text)
        return []
    except VoiceServiceError:
        # no internet (or the service refuses for a while): an offline voice of the same language and gender says
        # it, when one is downloaded (plan 19 Ext 3D); else the caller stops instead of making silent scenes
        alt = offline_voice(voice_id)
        if not alt:
            raise
        log.warning("voice service unreachable: %s speaks with the offline voice %s", voice_id, alt)
        return synthesize_scene_voice(text, alt, out_audio, rate=rate, pitch=pitch)
    except Exception as e:  # noqa: BLE001
        log.error("TTS synthesis error with voice %s: %s", voice_id, e)
        return []


async def stream_narration(text: str, voice_id: str, keep: Path):
    """Reads a text out and hands the sound over piece by piece, so playing starts after the first sentence instead
    of after the whole text is made. The next piece is asked for while one plays (it is ready before it is
    needed); a piece the service sends back empty is asked for once more on its own. When it all came through, the sound is kept in `keep`, so the next listen
    starts at once. With no internet, an offline voice (when one is downloaded) makes the whole text first."""
    pieces = _split_into_tts_chunks(text, max_chars=320)
    # only the piece playing and the next one are asked for at the same time: the free voice service answers
    # "no audio" when it is asked for many at once
    jobs: list = [None] * len(pieces)
    def ask(i):
        if i < len(pieces) and jobs[i] is None:
            jobs[i] = asyncio.ensure_future(_stream_tts_chunk(pieces[i], voice_id, retries=3))
    got = bytearray()
    try:
        for i in range(len(pieces)):
            ask(i); ask(i + 1)
            try:
                sound = (await jobs[i])[0]
            except Exception as e:  # noqa: BLE001
                if i:   # half of it was already played: ask once more on its own, then skip or stop
                    try:
                        await asyncio.sleep(1.0)
                        sound = (await _stream_tts_chunk(pieces[i], voice_id, retries=3))[0]
                    except Exception as e2:  # noqa: BLE001
                        if not re.search(r"\w", pieces[i]):   # (only marks, nothing to say: go on)
                            continue
                        log.error("narration stopped after %d of %d pieces: %s", i, len(pieces), e2)
                        return
                    got.extend(sound)
                    yield sound
                    continue
                alt = offline_voice(voice_id)
                if not alt:
                    raise
                log.warning("voice service unreachable (%s): the offline voice %s reads it", e, alt)
                keep.parent.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(synthesize_scene_voice, text, alt, keep)
                if keep.is_file():
                    yield keep.read_bytes()
                return
            got.extend(sound)
            yield sound
        keep.parent.mkdir(parents=True, exist_ok=True)
        part = keep.with_suffix(".part")
        part.write_bytes(bytes(got))
        part.replace(keep)
    finally:
        for job in jobs:
            if job is not None:
                job.cancel()


def synthesize_narrative_audio(text: str, voice_id: str, out_audio: Path) -> Path | None:
    """Synthesizes a director / showrunner context walkthrough into an MP3 audio file."""
    if not text or not text.strip():
        return None
    try:
        out_audio.parent.mkdir(parents=True, exist_ok=True)
        synthesize_scene_voice(text, voice_id, out_audio)
        if out_audio.is_file() and out_audio.stat().st_size > 1000:
            return out_audio
    except Exception as e:
        log.error("Failed to synthesize narrative audio: %s", e)
    return None



# ---------------------------------------------------------------- multi-speaker scenes

def _pct(v) -> str:
    """'-8%', -8, '−8' -> '-8%' (what edge-tts accepts)."""
    try:
        n = int(round(float(str(v).replace("%", "").replace("−", "-").strip() or 0)))
    except ValueError:
        n = 0
    n = max(-50, min(50, n))
    return f"{n:+d}%"


def _hz(v) -> str:
    try:
        n = int(round(float(str(v).lower().replace("hz", "").replace("−", "-").strip() or 0)))
    except ValueError:
        n = 0
    n = max(-40, min(40, n))
    return f"{n:+d}Hz"


def _add(a: str, b: str, unit: str) -> str:
    conv = _pct if unit == "%" else _hz
    return conv(int(conv(a)[:-len(unit)]) + int(conv(b)[:-len(unit)]))


EMOTION_PROSODY = {  # small, believable nudges on top of the voice's own settings
    "whisper": ("-12%", "-4Hz"), "scared": ("+8%", "+6Hz"), "excited": ("+10%", "+5Hz"), "sad": ("-10%", "-3Hz"),
    "angry": ("+6%", "-2Hz"), "calm": ("-6%", "+0Hz"), "happy": ("+5%", "+3Hz"), "mysterious": ("-8%", "-3Hz"),
}


# a character's voice made to fit what they are (plan 20 part I): ffmpeg filters, each ending in ","; the length
# of the line never changes (the mouth and the captions keep their times)
VOICE_FX = {
    "robot": "flanger=delay=1.5:depth=1.2:speed=9:regen=40,aecho=0.8:0.7:9:0.35,",
    # on the phone: only the middle of the voice comes through, a little squeezed
    "phone": "highpass=f=320,lowpass=f=3300,acompressor=threshold=-20dB:ratio=4:attack=5:release=60,volume=1.5,",
    # through a megaphone or loudspeaker: thin, a little crunchy, with the place answering back
    "megaphone": "highpass=f=550,lowpass=f=4200,acrusher=bits=9:mix=0.22,aecho=0.8:0.45:45:0.22,volume=1.4,",
    # a monster (a demon, a giant): the voice a lot deeper, the same length (asetrate x0.8 then atempo x1.25)
    "monster": "asetrate=48000*0.8,aresample=48000,atempo=1.25,bass=g=5,aecho=0.8:0.55:22:0.25,",
}


# how long the pause after a line is (plan 20 part M, acted delivery): not the same 0.35 s after every line, but what
# a storyteller would leave — a beat after a question, a long one after "…" (a reveal is coming), quick back-and-forth
# when they are excited, scared or angry, a short breath when the same one goes on talking, a little more when the
# narrator hands over to a character or back
_QUICK = {"excited", "scared", "angry", "surprised"}


def pause_after(lines: list[dict], i: int, gap: float = 0.35) -> float:
    ln = lines[i]
    nxt = next((x for x in lines[i + 1:] if str(x.get("text") or "").strip()), None)
    if nxt is None:
        return gap
    text = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", str(ln.get("text") or "")).strip()
    who, then = str(ln.get("speaker") or "").lower(), str(nxt.get("speaker") or "").lower()
    if text.endswith(("...", "…")):
        return 0.75
    if text.endswith(("?", "？")):
        return 0.5
    if str(nxt.get("emotion") or "").lower() in _QUICK and str(ln.get("emotion") or "").lower() in _QUICK:
        return 0.2
    if who == then:
        return 0.25
    if "narrator" in (who, then):
        return 0.45
    return gap


def synthesize_lines(lines: list[dict], out_audio: Path, gap: float = 0.35,
                     on_line=None) -> tuple[list[dict], list[tuple[float, float]]]:
    """Speak a scene line by line, each in its own voice, joined with short natural pauses.

    lines: [{"text", "voice_id", "rate"?, "pitch"?, "emotion"?}]
    on_line(done, total): told after each line (the progress panel: "Recording voices · 4 / 15")
    Returns (words with times on the joined track, [(start, end) of every line]).
    """
    from studio.concat import NO_WINDOW, _get_duration
    import subprocess
    from studio import animals
    out_audio.parent.mkdir(parents=True, exist_ok=True)
    parts, words, spans = [], [], []      # parts: (file, length, pause after it)
    fx_of = {}                            # part number: the voice effect on it (VOICE_FX)
    t = 0.0
    for i, ln in enumerate(lines):
        text = animals.stage_free(ln.get("text") or "")     # "(धीरे से)" and "[laughs]" are directions, not words
        if not text:
            continue
        start = t
        said = text
        g = pause_after(lines, i, gap)   # this line's own pause after it (acted delivery)
        # an animal's noises ("भौं-भौं!", "म्याऊँ") are its real sound, then whatever it says in words
        if ln.get("animal"):
            noises, said = animals.split_line(text, ln["animal"])
            clip, marks = animals.noise_clip(noises) if noises else (None, [])
            if clip is not None and len(clip):
                import soundfile as _sf
                part = out_audio.with_name(f"{out_audio.stem}_l{i:02d}_animal.wav")
                _sf.write(str(part), clip, animals.sfx.SR, subtype="PCM_16")
                dur = len(clip) / animals.sfx.SR
                # the noise shows as a word (captions, the mouth moves with each bark) but is not a sound cue again
                words += [{"w": w, "s": round(s + t, 3), "e": round(e + t, 3), "fx": True} for w, s, e in marks]
                parts.append((part, dur, 0.18 if said else g))
                t += dur + (0.18 if said else g)
        if said:
            rate, pitch = ln.get("rate", "+0%"), ln.get("pitch", "+0Hz")
            emo = EMOTION_PROSODY.get(str(ln.get("emotion", "")).lower())
            if emo:
                rate, pitch = _add(rate, emo[0], "%"), _add(pitch, emo[1], "Hz")
            part = out_audio.with_name(f"{out_audio.stem}_l{i:02d}.mp3")
            w = synthesize_scene_voice(said, ln.get("voice_id") or "en-US-ChristopherNeural", part, rate=rate, pitch=pitch)
            if part.is_file() and part.stat().st_size >= 500:
                dur = _get_duration(part) or (max((x["e"] for x in w), default=0.0) + 0.3)
                words += [{"w": x["w"], "s": round(x["s"] + t, 3), "e": round(x["e"] + t, 3)} for x in w]
                if ln.get("voice_fx") in VOICE_FX:   # (cut back to the line's own length: an echo's tail would push
                    fx_of[len(parts)] = VOICE_FX[ln["voice_fx"]] + f"atrim=0:{dur:.3f},"   # every later word late)
                parts.append((part, dur, g))
                t += dur + g
        if t > start:
            spans.append((round(start, 3), round(t - g, 3)))
        if on_line:
            try:
                on_line(i + 1, len(lines))
            except Exception:  # noqa: BLE001  (a progress report never stops the voices)
                pass
    if not parts:
        return [], []
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p, _d, _g in parts:
        cmd += ["-i", str(p)]
    chain = "".join(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,{fx_of.get(i, '')}apad=pad_dur={parts[i][2] if i < len(parts) - 1 else 0.01}[a{i}];"
                    for i in range(len(parts)))
    chain += "".join(f"[a{i}]" for i in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1[out]"
    cmd += ["-filter_complex", chain, "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "128k", str(out_audio)]
    r = subprocess.run(cmd, capture_output=True, text=True, creationflags=NO_WINDOW, timeout=180)
    if r.returncode != 0:
        log.error("joining scene lines failed: %s", r.stderr[-300:])
        return [], []
    for p, _d, _g in parts:
        p.unlink(missing_ok=True)
    return words, spans


_FEMALE = re.compile(r"\b(woman|women|girl|female|she|her|mother|mom|mum|maa|aunt|queen|princess|lady|sister|"
                     r"grandma|granny|daughter|wife|witch|goddess|actress|hen|cow|mare|didi|ladki|aurat|rani)\b", re.I)
_CHILD = re.compile(r"\b(child|kid|baby|toddler|little|tiny|cub|chick|puppy|kitten|bachcha|chhota|chhotu)\b", re.I)


def guess_gender(*texts: str) -> str:
    t = " ".join(x for x in texts if x)
    return "female" if _FEMALE.search(t) else "male"


def pick_voice(lang: str, hint: str = "", taken: set | None = None) -> str:
    """A voice in the language that suits the character (female/male/child from its description) and is not
    already used by someone else in the cast, so every character sounds different."""
    taken = taken or set()
    voices = list_voices(lang) or list_voices("en")
    want = guess_gender(hint)
    child = bool(_CHILD.search(hint or ""))
    ranked = sorted(voices, key=lambda v: (v["id"] in taken, v["gender"] != want,
                                           child != ("Child" in v["name"] or "Boyish" in v["name"])))
    return ranked[0]["id"] if ranked else default_voice_for_lang(lang)


_OLD = re.compile(r"\b(old|elder|aged|grand\w*)\b|दादा|दादी|नाना|नानी|बूढ़|बुजुर्ग", re.I)
_BIG = re.compile(r"bear|elephant|lion|tiger|bull|cow|gorilla|giant|dragon|dino|wolf|भालू|हाथी|शेर|बाघ|बैल|गाय|दानव", re.I)
_SMALL = re.compile(r"mouse|rat|bird|chick|rabbit|bunny|squirrel|kitten|puppy|fairy|spirit|frog|duck|parrot|monkey|"
                    r"चूहा|चिड़िया|खरगोश|गिलहरी|परी|मेंढक|तोता|बंदर", re.I)
_FUN_FAST = re.compile(r"mischievous|playful|funny|hyper|excited|cheeky|silly|energetic|trickster|curious|शरारती|चंचल|मज़ाकिया", re.I)
_DARK_SCARY = re.compile(r"ghost|villain|evil|scary|monster|witch|vampire|zombie|dark|creepy|demon|भूत|चुड़ैल|राक्षस|डरावना", re.I)
_WISE_CALM = re.compile(r"wise|king|queen|mentor|teacher|priest|calm|hero|brave|noble|राजा|रानी|गुरु|शांत|बहादुर", re.I)
_ROBOT = re.compile(r"robot|android|cyborg|ai|bot|रोबोट", re.I)


def cast_voice(lang: str, hint: str = "", used: list | None = None, preferred_voice: str = "") -> dict:
    """Cast a voice for a character: a voice in the language that matches who they are, plus their own pitch and
    speed (a big bear deeper and slower, a child or a mouse higher and quicker, a ghost eerie and low).
    Languages with few voices (Hindi has two) still give every character a different sound: repeats of a voice
    are spaced cleanly apart.
    used: the {voice_id, voice_rate, voice_pitch} already given to the rest of the cast."""
    used = list(used or [])
    voices = list_voices(lang) or list_voices("en")
    want = guess_gender(hint)
    child, old = bool(_CHILD.search(hint or "")), bool(_OLD.search(hint or ""))
    big, small = bool(_BIG.search(hint or "")), bool(_SMALL.search(hint or ""))
    fun, dark = bool(_FUN_FAST.search(hint or "")), bool(_DARK_SCARY.search(hint or ""))
    wise, robot = bool(_WISE_CALM.search(hint or "")), bool(_ROBOT.search(hint or ""))

    if preferred_voice and any(v["id"] == preferred_voice for v in voices):
        voice = preferred_voice
    else:
        same_gender = [v for v in voices if v["gender"] == want] or voices
        if child:   # a child voice when the language has one; otherwise a lifted female voice, as cartoons do
            kids = [v for v in voices if "Child" in v["name"] or "Boyish" in v["name"]]
            same_gender = kids or [v for v in voices if v["gender"] == "female"] or same_gender
        counts = {v["id"]: sum(1 for u in used if u.get("voice_id") == v["id"]) for v in same_gender}
        voice = min(same_gender, key=lambda v: (counts[v["id"]], same_gender.index(v)))["id"]

    rate, pitch = 0, 0
    if big:
        rate, pitch = -8, -16
    elif dark:
        rate, pitch = -10, -14
    elif small:
        rate, pitch = 10, 22
    elif child:
        rate, pitch = 8, 16 if want == "male" else 12
    elif old:
        rate, pitch = -12, -6
    elif robot:
        rate, pitch = 4, -4
    elif wise:
        rate, pitch = -4, -6
    if fun:
        rate += 5
        pitch += 6

    # every character must sound clearly different from the others and from the narrator (2 December: three
    # children on one voice 6-8 Hz apart sounded the same). Two characters on one voice need at least
    # MIN_PITCH_GAP between them; the voice that suits them is tried at its own pitch first, then clearly higher or
    # lower, and only then (when that voice has no clear room left) another voice of the same kind: the offline
    # voices (Kokoro) when they are downloaded, which gives Hindi four more.
    base_rate, base_pitch = rate, pitch
    pool = [voice]
    if not preferred_voice:
        pool += [v["id"] for v in list_voices(lang, extras=True)
                 if v.get("extra") and v["id"] != voice and v["gender"] == next((x["gender"] for x in voices if x["id"] == voice), want)]
    for vid in pool:
        for dp, dr in VOICE_STEPS:
            cand = {"voice_id": vid, "voice_rate": _pct(max(-30, min(30, base_rate + dr))),
                    "voice_pitch": _hz(max(-30, min(40, base_pitch + dp)))}
            if not any(voices_close(cand, u) for u in used):
                return cand
    # still none: any free pitch of those voices (nearest to the suiting one), then the language's other voices
    others = [v["id"] for v in voices if v["id"] not in pool]
    for vid in pool + others:
        for p_ in sorted(range(-30, 41, 2), key=lambda x: abs(x - base_pitch)):
            cand = {"voice_id": vid, "voice_rate": _pct(max(-30, min(30, base_rate + (p_ - base_pitch) // 3))),
                    "voice_pitch": _hz(p_)}
            if not any(voices_close(cand, u) for u in used):
                return cand
    return {"voice_id": voice, "voice_rate": _pct(base_rate + 6), "voice_pitch": _hz(base_pitch + 18)}   # (a crowd)


MIN_PITCH_GAP = 12   # Hz: two characters on one voice closer than this sound like the same person
VOICE_STEPS = [(0, 0), (14, 6), (-14, -6), (28, 10), (-28, -10)]   # (pitch Hz, speed %) away from the suiting sound


def voices_close(a: dict, b: dict) -> bool:
    """Whether two characters' voices would be hard to tell apart: the same voice, pitched less than MIN_PITCH_GAP
    apart."""
    if not a or not b or a.get("voice_id") != b.get("voice_id"):
        return False
    return abs(_hz_num(a.get("voice_pitch")) - _hz_num(b.get("voice_pitch"))) < MIN_PITCH_GAP


def _hz_num(v) -> int:
    try:
        return int(re.sub(r"[^\d+-]", "", str(v or "0")) or 0)
    except ValueError:
        return 0


def spread_voices(chars: list, lang: str, narrator: str) -> list:
    """A show's characters, each made clearly different from the ones before it and from the narrator (in order:
    the first keeps theirs). A character too close to someone keeps their voice when it has clear room, else gets
    the nearest clearly different one. Returns the names changed; the characters are changed in place."""
    used = [{"voice_id": narrator, "voice_rate": "+0%", "voice_pitch": "+0Hz"}]
    changed = []
    for c in chars:
        if not isinstance(c, dict) or not c.get("name"):
            continue
        mine = {"voice_id": c.get("voice_id"), "voice_rate": c.get("voice_rate") or "+0%", "voice_pitch": c.get("voice_pitch") or "+0Hz"}
        if not c.get("voice_id") or any(voices_close(mine, u) for u in used):
            hint = " ".join(str(c.get(k) or "") for k in ("name", "species", "gender", "age", "visual_anchor", "personality"))
            v = cast_voice(lang, hint, used, preferred_voice=str(c.get("voice_id") or ""))
            if any(voices_close(v, u) for u in used):   # that voice has no clear room left: any suiting one
                v = cast_voice(lang, hint, used)
            c.update(v)
            mine = v
            changed.append(c["name"])
        used.append(mine)
    return changed
