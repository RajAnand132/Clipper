"""Actions are acted, never spoken (roadmap Step 6, plan 20 part F).

The script writer sometimes writes what a character does inside the spoken words, without brackets:
    "भौं-भौं! अपनी पूँछ हिलाते हुए मुझे तो यह जादुई फल लगता है!"
The voice then reads "अपनी पूँछ हिलाते हुए" (wagging my tail) aloud and nobody does it. Here such a phrase is put in
brackets, where every stage direction belongs:
    "भौं-भौं! (अपनी पूँछ हिलाते हुए) मुझे तो यह जादुई फल लगता है!"
Brackets are never read aloud (studio/tts.py), the real words stay spoken, and the acting step reads the direction and
has the character do it while speaking.

Only a phrase at the start of what is said (after a greeting, a call or an animal's noise) that describes the
speaker's own body or action is moved; a description that is part of what they say ("यहाँ हवा में तैरते हुए लड्डू",
laddoos floating here) stays.
"""
from __future__ import annotations

import re

# the speaker's own body: a phrase about these is a direction ("अपनी पूँछ हिलाते हुए")
_BODY = (r"पूँछ|पूंछ|पूछ|नाक|जीभ|हाथ|हाथों|सिर|सर|आँख|आंख|आँखें|आंखें|कान|पैर|पैरों|पंख|पंखों|मुँह|मुंह|"
         r"दाँत|दांत|कंधे|कंधा|गर्दन|चोंच|पीठ|पेट|मूँछ|मूंछ|डाली|डाल|ताली|ताल")
# what a character does: hand on the verbs of acting, not of describing something seen
_ACT = (r"हिला|हिलाते|हिलाती|सूंघ|सूँघ|सूंघते|सूँघते|लटक|लटकते|लटकती|हट|हटते|हटती|उछल|उछलते|कूद|कूदते|कूदती|"
        r"नाच|नाचते|नाचती|मुस्कुरा|मुस्कुराते|मुस्कुराती|मुस्करा|हँस|हंस|हँसते|हंसते|हँसती|हंसती|रो|रोते|रोती|"
        r"झुक|झुकते|झुकती|घूम|घूमते|घूमती|दौड़|दौड़ते|दौड़ती|बजा|बजाते|बजाती|खुजा|खुजाते|चाट|चाटते|गुर्रा|गुर्राते|"
        r"फड़फड़ा|फड़फड़ाते|सहला|सहलाते|सहलाती|पकड़|पकड़ते|पकड़ती|उठा|उठाते|उठाती|निकाल|निकालते|निकालती|"
        r"काँप|कांप|काँपते|कांपते|छिप|छिपते|चिल्ला|चिल्लाते|फुसफुसा|फुसफुसाते|आँख मार|इशारा|शरमा|शरमाते|"
        r"मटक|मटकाते|ठुमक|ठुमकते|पलट|पलटते|ताक|ताकते|घूर|घूरते|अकड़|अकड़ते")
_ENDING = r"(?:\S*ते|\S*ती)\s+हुए|\S*ते\s+हुई|\S*ती\s+हुई|\S*कर"
# a leading call, greeting or noise: "भौं-भौं!", "ऊ-ऊ!", "अरे!", "देखो माँ!"
_LEAD = r"^(\s*(?:[^\s!?।]{1,14}(?:\s+[^\s!?।]{1,10})?[!?।]\s*)*)"
_HI = re.compile(_LEAD + r"((?:\S+\s+){0,6}?" + r"(?:" + _ENDING + r"))\s+(?=\S)")
_EN_ACT = (r"wagging|sniffing|scratching|jumping|hopping|hanging|swinging|smiling|grinning|laughing|giggling|crying|"
           r"nodding|waving|clapping|shaking|trembling|stepping back|stepping forward|bowing|shrugging|winking|"
           r"pointing|whispering|stamping|spinning|dancing|flapping|licking|growling|tilting")
_EN = re.compile(_LEAD + r"((?:" + _EN_ACT + r")\b[^,.!?]{0,40}),\s*(?=\S)", re.I)


def _is_direction(phrase: str) -> bool:
    """A phrase about the speaker's own body or action (not a description of something they see)."""
    p = phrase.strip()
    # words of speech (I, me, we, you; a comma; a bracket already there): this is what they say, not what they do
    if re.search(r"[,()]|(?:^|\s)(?:मुझे|मैं|मैंने|हम|हमें|हमने|तुम|तुम्हें|आप|मेरा|मेरी|मेरे|हमारा|हमारी|तुम्हारा)(?:\s|$)", p):
        return False
    if re.match(r"^(?:यहाँ|यहां|वहाँ|वहां|उस|उन|इस|इन|देखो|ये|यह|वह|वो)\b", p):   # "here/there/that…": describing
        return False
    own = re.match(r"^(?:अपनी|अपने|अपना)\s", p) is not None
    body = re.search(_BODY, p) is not None
    act = re.search(r"(?:^|\s)(?:" + _ACT + r")\S*\s+(?:हुए|हुई)\b|(?:^|\s)(?:" + _ACT + r")\S*कर\b|(?:^|\s)\S*(?:डर|घबरा|खुश|उदास)कर\b", p)
    return bool(own or (body and act) or act)


# A character's line that tells about the character, then their words (2 December):
#   "गाड़ी की पुरानी सीट पर आराम से बैठते हुए बच्चों को समझाते हुए कहती हैं कि बेटा, रास्ता थोड़ा कठिन है"
#   "Dadi smiles at the children and says, Beta, the road is hard"
# The voice read all of it; Dadi said the description of herself. What comes before "कहती हैं कि" / "says" is what she
# does (acted, in brackets), and only what comes after is said.
_SAY_HI = (r"कहता|कहती|कहते|बोलता|बोलती|बोलते|बोला|बोली|बोले|चिल्लाता|चिल्लाती|चिल्लाते|चिल्लाया|चिल्लाई|चीखता|चीखती|"
           r"पूछता|पूछती|पूछते|पूछा|पूछी|समझाता|समझाती|समझाते|फुसफुसाता|फुसफुसाती|फुसफुसाते|बताता|बताती|बताते|"
           r"कहा|कही|पुकारता|पुकारती|गुर्राता|गुर्राती|हँसता|हँसती|हंसता|हंसती")
_REPORTED_HI = re.compile(r"^\s*(?P<front>.{0,260}?)\s*(?:" + _SAY_HI + r")\s*(?:है|हैं|था|थी|थे|हुए|हुई)?\s*(?:कि\s+|[:：]\s*)(?P<said>\S.*)$", re.S)
_REPORTED_EN = re.compile(r"^\s*(?P<front>.{0,200}?)\s*\b(?:says|said|asks|asked|shouts|shouted|whispers|whispered|"
                          r"exclaims|exclaimed|explains|explained|replies|replied|calls out|cries|cried|yells|yelled)\b"
                          r"\s*(?:that\s+|,\s*|:\s*)(?P<said>\S.*)$", re.S | re.I)
_FIRST_PERSON = re.compile(r"(?:^|\s)(?:मैं|मैंने|मुझे|मुझसे|हम|हमने|हमें|तुम|तुम्हें|आप|i|we|you|me|us)(?:\s|$|[,.!?])", re.I)


def unreport(text: str) -> str:
    """A line that tells what its speaker does and then says "कहती हैं कि …" / "says …": the telling becomes the
    stage direction (in brackets: acted, never read aloud), and only the words after it are said. A line where the
    speaker themselves says "मैं कहता हूँ कि" (I say that) is left alone."""
    t = str(text or "")
    if not t.strip():
        return t
    for rx in (_REPORTED_HI, _REPORTED_EN):
        m = rx.match(t)
        if not m:
            continue
        front, said = m.group("front").strip(" ,"), m.group("said").strip()
        if _FIRST_PERSON.search(front) or len(said.split()) < 2:
            continue   # (I say that…; or almost nothing left to say: not a report)
        front = re.sub(r"[()]", "", front).strip()
        front = re.sub(r"\s*(?:और|तथा|फिर|and|then)$", "", front, flags=re.I).strip(" ,")   # ("…smiles and" says)
        return f"({front}) {said}" if front else said
    return t


def bracket(text: str) -> str:
    """The line with a leading action phrase put in brackets; unchanged when it has none."""
    t = str(text or "")
    if not t.strip() or t.lstrip().startswith("("):   # already starts with its direction in brackets
        return t
    m = _HI.match(t)
    if m and _is_direction(m.group(2)) and len(t[m.end():].split()) >= 1:
        phrase, rest = m.group(2).strip(), t[m.end():]
        # one action leading into another ("डरकर पीछे हटते हुए"): the whole of it is the direction
        more = re.match(r"((?:\S+\s+){0,3}?(?:" + _ENDING + r"))\s+(?=\S)", rest)
        while more and re.search(r"(?:^|\s)(?:" + _ACT + r")\S*", more.group(1)):
            phrase, rest = f"{phrase} {more.group(1).strip()}", rest[more.end():]
            more = re.match(r"((?:\S+\s+){0,3}?(?:" + _ENDING + r"))\s+(?=\S)", rest)
        return f"{m.group(1)}({phrase}) {rest}"
    m = _EN.match(t)
    if m:
        return f"{m.group(1)}({m.group(2).strip()}) {t[m.end():]}"
    return t


def fix(script: dict) -> int:
    """Put the directions written into spoken words in brackets, in every line of a script; how many were moved.
    A scene's "dialogue" text follows its lines."""
    moved = 0
    for sc in (script or {}).get("scenes") or []:
        changed = False
        for ln in sc.get("lines") or []:
            if not isinstance(ln, dict) or str(ln.get("speaker", "")).lower() == "narrator":
                continue
            new = bracket(unreport(ln.get("text", "")))
            if new != ln.get("text", ""):
                ln["text"] = new
                moved += 1
                changed = True
        if changed and isinstance(sc.get("dialogue"), str):
            sc["dialogue"] = "\n".join(f"{ln.get('speaker', '')}: {ln.get('text', '')}" for ln in sc.get("lines") or [])
    return moved
