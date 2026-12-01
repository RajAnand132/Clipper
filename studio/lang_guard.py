"""Every spoken line in the show's language (a Hindi show never gets an English narrator line).

Now and then the AI script writer slips into English for a line (a narrator line most often), even though the show is
in Hindi; the voice then speaks English and the captions are English. Each line is checked by its letters: a line of
a Hindi show must have Devanagari letters, a Bengali one Bengali letters, and so on; a line of an English (or other
Latin-letter) show must not be written in another alphabet. Lines in the wrong language are rewritten by the AI in one
request (only when there are any), when the script is written and again when production starts.
"""
from __future__ import annotations

import logging
import re

from studio import ai, usage

log = logging.getLogger("peakcut.lang_guard")

# the letters each language is written in
SCRIPTS = {
    "hi": r"[ऀ-ॿ]", "mr": r"[ऀ-ॿ]", "ne": r"[ऀ-ॿ]",
    "bn": r"[ঀ-৿]", "ta": r"[஀-௿]", "ar": r"[؀-ۿ]", "ru": r"[Ѐ-ӿ]",
    "ja": r"[぀-ヿ一-鿿]", "zh": r"[一-鿿]", "ko": r"[가-힯ᄀ-ᇿ]",
}
LATIN = {"en", "es", "fr", "de", "pt", "it"}
NAMES = {"hi": "Hindi (Devanagari letters)", "mr": "Marathi", "ne": "Nepali", "bn": "Bengali", "ta": "Tamil",
         "ar": "Arabic", "ru": "Russian", "ja": "Japanese", "zh": "Chinese", "ko": "Korean", "en": "English",
         "es": "Spanish", "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian"}
_OTHER_ALPHABET = re.compile(r"[Ѐ-ӿ؀-ۿऀ-෿぀-ヿ一-鿿가-힯]")
_LATIN_WORD = re.compile(r"[A-Za-z]{2,}")


def _spoken(text: str) -> str:
    """The words that are said: without stage directions in brackets."""
    return re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", str(text or "")).strip()


def wrong(text: str, lang: str) -> bool:
    """Is this line written in another language than the show's?"""
    t = _spoken(text)
    if not t:
        return False
    lang = (lang or "en").lower()[:2]
    if lang in SCRIPTS:
        # no letter of the show's own alphabet, and real Latin words instead (a name alone is not a slip)
        return not re.search(SCRIPTS[lang], t) and len(_LATIN_WORD.findall(t)) >= 3
    if lang in LATIN:
        return bool(_OTHER_ALPHABET.search(t)) and len(_LATIN_WORD.findall(t)) < 2
    return False


def wrong_lines(script: dict, lang: str) -> list[tuple[int, int]]:
    """(scene index, line index) of every line in the wrong language."""
    out = []
    for i, sc in enumerate((script or {}).get("scenes") or []):
        for j, ln in enumerate(sc.get("lines") or []):
            if isinstance(ln, dict) and wrong(ln.get("text", ""), lang):
                out.append((i, j))
    return out


SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"n": {"type": "INTEGER"}, "text": {"type": "STRING"}},
                                     "required": ["n", "text"]}}


def fix(script: dict, lang: str, title: str = "") -> dict:
    """Rewrite the lines in the wrong language, in place: {"found": n, "fixed": n}. One AI request, only when needed.
    A scene's "dialogue" text is rebuilt from its lines so the two agree."""
    bad = wrong_lines(script, lang)
    if not bad or not ai.ready():
        if bad:
            log.warning("%d line(s) in the wrong language, and no AI to rewrite them", len(bad))
        return {"found": len(bad), "fixed": 0}
    scenes = script["scenes"]
    items = "\n".join(f"{k}. [{scenes[i]['lines'][j].get('speaker', '')}] {scenes[i]['lines'][j].get('text', '')}"
                      for k, (i, j) in enumerate(bad))
    want = NAMES.get((lang or "en").lower()[:2], lang)
    prompt = f"""These lines of the animated series "{title}" must be in {want}, but were written in another language.
Rewrite each line in natural, spoken {want}, keeping its meaning, its feeling and its length; keep names as they are.
Return each line's number "n" and the new "text" only (no speaker, no brackets added).

{items}
"""
    fixed = 0
    for m in ai.models() or []:
        try:
            raw = usage.studio_call(m, prompt, SCHEMA, "Studio: lines in the show's language", title, timeout=45)
            res = raw[0] if isinstance(raw, tuple) else raw
            for it in res or []:
                try:
                    i, j = bad[int(it.get("n"))]
                except (TypeError, ValueError, IndexError):
                    continue
                new = str(it.get("text") or "").strip()
                if new and not wrong(new, lang):
                    scenes[i]["lines"][j]["text"] = new
                    fixed += 1
            break
        except Exception as e:  # noqa: BLE001
            log.warning("rewriting lines in %s with %s failed: %s", want, m, e)
    for i in {i for i, _ in bad}:   # the scene's dialogue text follows its lines
        sc = scenes[i]
        if isinstance(sc.get("dialogue"), str):
            sc["dialogue"] = "\n".join(f"{ln.get('speaker', '')}: {ln.get('text', '')}" for ln in sc.get("lines") or [])
    return {"found": len(bad), "fixed": fixed}
