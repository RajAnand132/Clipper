"""Names and words in Hindi letters, for Hindi shows (2 December).

The Hindi voices say a name written in English letters ("Kallu") badly, and the captions then show English letters in
the middle of Hindi. So every character of a Hindi show gets one Hindi spelling (name_hi: Kallu -> कल्लू), saved with
the character (the owner can change it in the Character Vault). The script writer is told those spellings, and before
any voice is made every line is tidied: a name in English letters becomes its Hindi spelling, and any other word in
English letters (a slip like "बिलkul", or "OK") is spelled in Hindi letters. The captions come from the same words,
so they are all Hindi too.

Spellings come from the AI once per character (it knows "Chotu" is छोटू, not चोटू); without an AI, from the rules
below (readable, not always how a person would write it)."""
from __future__ import annotations

import logging
import re

from studio import ai, memory, usage

log = logging.getLogger("peakcut.hindi_names")

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
LATIN_RUN = re.compile(r"[A-Za-z]+")

# whole words people write in English letters, and how they are written in Hindi
WORDS = {"ji": "जी", "jee": "जी", "uncle": "अंकल", "aunty": "आंटी", "auntie": "आंटी", "dadi": "दादी", "dada": "दादा",
         "nani": "नानी", "nana": "नाना", "bhai": "भाई", "didi": "दीदी", "chacha": "चाचा", "chachi": "चाची",
         "mama": "मामा", "mausi": "मौसी", "baba": "बाबा", "lal": "लाल", "ok": "ओके", "okay": "ओके", "tv": "टीवी",
         "mr": "मिस्टर", "mrs": "मिसेज़", "miss": "मिस", "sir": "सर", "madam": "मैडम", "raja": "राजा",
         "rani": "रानी", "halwai": "हलवाई", "kul": "कुल", "bilkul": "बिल्कुल", "chotu": "छोटू", "chhotu": "छोटू",
         "kallu": "कल्लू", "bhalu": "भालू", "raju": "राजू", "meera": "मीरा", "golu": "गोलू", "pinky": "पिंकी"}

# Roman letters to Devanagari, longest first (consonants, then vowels as letters and as signs)
_CONS = [("chh", "छ"), ("kh", "ख"), ("gh", "घ"), ("ch", "च"), ("jh", "झ"), ("th", "थ"), ("dh", "ध"), ("ph", "फ"),
         ("bh", "भ"), ("sh", "श"), ("k", "क"), ("g", "ग"), ("c", "क"), ("j", "ज"), ("t", "ट"), ("d", "ड"),
         ("n", "न"), ("p", "प"), ("b", "ब"), ("m", "म"), ("y", "य"), ("r", "र"), ("l", "ल"), ("v", "व"),
         ("w", "व"), ("s", "स"), ("h", "ह"), ("f", "फ़"), ("z", "ज़"), ("q", "क़"), ("x", "क्स")]
_VOW = [("aa", "आ", "ा"), ("ee", "ई", "ी"), ("oo", "ऊ", "ू"), ("ai", "ऐ", "ै"), ("au", "औ", "ौ"), ("ou", "औ", "ौ"),
        ("a", "अ", ""), ("i", "इ", "ि"), ("u", "उ", "ु"), ("e", "ए", "े"), ("o", "ओ", "ो")]
_HALANT = "्"


def to_devanagari(word: str) -> str:
    """One word in English letters spelled in Hindi letters: "Kallu" -> "कल्लू", "Bhooton" -> "भूटन"."""
    w = str(word or "").lower()
    if not w:
        return ""
    if w in WORDS:
        return WORDS[w]
    out, i, after_cons = [], 0, False
    while i < len(w):
        for r, full, sign in _VOW:
            if w.startswith(r, i):
                end = i + len(r) == len(w)
                if after_cons:   # a vowel after a consonant is a sign (a: none); a name ending in a, u or i is long
                    out.append("ा" if (r == "a" and end and len(w) > 3) else "ू" if (r == "u" and end)
                               else "ी" if (r == "i" and end) else sign)
                else:
                    out.append("ऊ" if (r == "u" and end) else full)
                i += len(r)
                after_cons = False
                break
        else:
            nxt = w[i + 1:i + 2]
            if w[i] in "nm" and out and not after_cons and nxt and nxt not in "aeiouy" and nxt != w[i] and i + 1 < len(w):
                out.append("ं")   # "n" or "m" before another consonant is the dot above (Chintoo -> चिंटू)
                i += 1
                continue
            for r, letter in _CONS:
                if w.startswith(r, i):
                    if after_cons:
                        out.append(_HALANT)   # two consonants together: joined
                    out.append(letter)
                    i += len(r)
                    after_cons = True
                    break
            else:
                i += 1   # anything else (a digit, an apostrophe) is left out
                after_cons = False
    s = "".join(out)
    return s[:-1] if s.endswith(_HALANT) else s


def name_hindi(c: dict) -> str:
    """A character's Hindi spelling: the saved one, else spelled by the rules word by word."""
    if str(c.get("name_hi") or "").strip():
        return str(c["name_hi"]).strip()
    name = str(c.get("name") or "")
    if DEVANAGARI.search(name):
        return name
    return " ".join(to_devanagari(p) for p in name.split() if p)


SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {"name": {"type": "STRING"}, "hindi": {"type": "STRING"}},
                                     "required": ["name", "hindi"]}}


def ensure(series_id: str) -> dict:
    """Every character of a Hindi show has its Hindi spelling saved (one AI request for the ones without; the rules
    when there is no AI). Returns {English name: Hindi spelling} for the whole cast."""
    s = memory.get_series(series_id) or {}
    if (s.get("default_language") or "").lower()[:2] != "hi":
        return {}
    chars = s.get("characters") or []
    missing = [c for c in chars if not str(c.get("name_hi") or "").strip() and not DEVANAGARI.search(str(c.get("name") or ""))]
    got: dict[str, str] = {}
    if missing and ai.ready():
        who = "\n".join(f"- {c.get('name')} ({c.get('species') or ''}; {str(c.get('visual_anchor') or '')[:80]})" for c in missing)
        prompt = f"""These are characters of a Hindi cartoon. Write each name the way it is written in Hindi
(Devanagari), so a Hindi voice says it right: "Chotu" is छोटू, "Dadi Ji" is दादी जी, "Halwai Uncle" is हलवाई अंकल.
Keep the name as it is (do not translate it into another name). Return each "name" as given and its "hindi".

{who}
"""
        for m in ai.models() or []:
            try:
                raw = usage.studio_call(m, prompt, SCHEMA, "Studio: names in Hindi letters", s.get("title", ""), timeout=45)
                res = raw[0] if isinstance(raw, tuple) else raw
                for it in res or []:
                    h = str(it.get("hindi") or "").strip()
                    if h and DEVANAGARI.search(h) and not LATIN_RUN.search(h):
                        got[str(it.get("name") or "").strip().lower()] = h
                break
            except Exception as e:  # noqa: BLE001  (the rules spell them instead)
                log.warning("Hindi spellings of the names with %s failed: %s", m, e)
    for c in missing:
        h = got.get(str(c.get("name") or "").strip().lower()) or name_hindi(c)
        if h and c.get("id"):
            memory.add_character(series_id, {"id": c["id"], "name_hi": h})
            c["name_hi"] = h
    return {str(c.get("name") or ""): name_hindi(c) for c in chars if c.get("name")}


def fix_script(script: dict, names: dict) -> int:
    """In a Hindi show's script, every name in English letters becomes its Hindi spelling and every other word in
    English letters is spelled in Hindi letters, in the spoken words (stage directions in brackets stay as they
    are). Returns how many words were changed. The scene's "dialogue" follows its lines."""
    by_len = sorted(((k, v) for k, v in names.items() if k and v), key=lambda kv: -len(kv[0]))
    changed = [0]

    def spoken(text: str) -> str:
        for en, hi in by_len:   # whole names first ("Dadi Ji" before "Dadi"), any letter case
            text, n = re.subn(rf"(?<![A-Za-z]){re.escape(en)}(?![A-Za-z])", hi, text, flags=re.I)
            changed[0] += n

        def word(m):
            changed[0] += 1
            return to_devanagari(m.group(0))
        return LATIN_RUN.sub(word, text)

    def line(text: str) -> str:
        parts = re.split(r"(\([^)]*\)|\[[^\]]*\])", str(text or ""))   # directions in brackets are left alone
        return "".join(p if p.startswith(("(", "[")) else spoken(p) for p in parts)

    for sc in script.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        touched = False
        for ln in sc.get("lines") or []:
            if isinstance(ln, dict) and LATIN_RUN.search(re.sub(r"\([^)]*\)|\[[^\]]*\]", "", str(ln.get("text") or ""))):
                ln["text"] = line(ln["text"])
                touched = True
        if touched and isinstance(sc.get("dialogue"), str):
            sc["dialogue"] = "\n".join(f"{ln.get('speaker', '')}: {ln.get('text', '')}" for ln in sc.get("lines") or [])
    return changed[0]
