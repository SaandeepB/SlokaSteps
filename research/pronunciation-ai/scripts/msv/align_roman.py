"""
align_roman.py -- deterministic Devanagari -> roman mapping onto the MMS_FA dictionary (import only).

The MMS_FA bundle (torchaudio.pipelines.MMS_FA, weights CC-BY-NC 4.0, local research only) aligns
lower-case roman characters. Its dictionary, read from the bundle itself, is
    - a i e n o u t s r m k l d g h y b p w c v j z f ' q x      (+ optional star token '*')
There are no diacritics, so every Sanskrit sound must be spelled with these 27 symbols. The model
was trained on text romanised by a tool this project does not have installed, so the spelling it
expects for Sanskrit is NOT taken from memory: every decision that has a plausible alternative is
chosen by measurement in align_04_mms_mapping.py (the alternative under which the model itself gives
the higher forced-alignment likelihood on confidently reconciled lines wins) and stored in
MSV_ROOT/align/mms_roman_profile.json. BASE_PROFILE below is only the starting point; ALTERNATIVES
lists what is tested.

The mapping is a spelling for an aligner. It is NOT a transliteration standard and NOT a claim about
how any sound is pronounced.

Unit of mapping: one akshara of the reference (fields onset / vowel / mark / coda), so every roman
character keeps the akshara it belongs to and a role:
    'onset'  consonants written before the vowel (may include a consonant that, in speech, closes the
             previous syllable: the reference's orthographic convention)
    'vowel'  the vowel nucleus
    'mark'   anusvara / visarga / candrabindu
    'coda'   consonant(s) with virama kept on this akshara (line end, or before a vowel-initial word)
"""
from __future__ import annotations

import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402

PROFILE_PATH = os.path.join(AC.ALIGN_DIR, "mms_roman_profile.json")

# Starting point. Keys are the phoneme symbols of align_common (CONS / VOWELS values) plus
# 'M' anusvara, 'H' visarga, '~' candrabindu, 'M_homorganic' (see anusvara()).
BASE_PROFILE = {
    # vowels: length written by doubling
    "a": "a", "aa": "aa", "i": "i", "ii": "ii", "u": "u", "uu": "uu",
    "R": "ri", "RR": "rii", "lR": "lri", "lRR": "lrii",
    "e": "e", "ai": "ai", "o": "o", "au": "au",
    # stops: aspirates with h; retroflex = dental spelling (alternative: doubled)
    "k": "k", "kh": "kh", "g": "g", "gh": "gh", "ng": "ng",
    "c": "ch", "ch": "chh", "j": "j", "jh": "jh", "ny": "ny",
    "T": "t", "Th": "th", "D": "d", "Dh": "dh", "N": "n",
    "t": "t", "th": "th", "d": "d", "dh": "dh", "n": "n",
    "p": "p", "ph": "ph", "b": "b", "bh": "bh", "m": "m",
    "y": "y", "r": "r", "l": "l", "v": "v", "sh": "sh", "S": "sh", "s": "s", "h": "h", "L": "l",
    "M": "m", "H": "h", "H_final": "h", "~": "",
    "M_homorganic": False,   # True: anusvara before a stop is written as that stop's class nasal
}
# 'H' = visarga inside a line, 'H_final' = visarga on the last akshara of a line.

# One decision at a time: (name, {symbol: spelling, ...}). Tested against the current best profile.
ALTERNATIVES = [
    ("long vowels single (aa->a, ii->i, uu->u)", {"aa": "a", "ii": "i", "uu": "u", "RR": "ri"}),
    ("long aa single only", {"aa": "a"}),
    ("long ii/uu single only", {"ii": "i", "uu": "u"}),
    ("retroflex stops doubled (tt, tth, dd, ddh)", {"T": "tt", "Th": "tth", "D": "dd", "Dh": "ddh"}),
    ("retroflex nasal doubled (nn)", {"N": "nn"}),
    ("retroflex sibilant ss", {"S": "ss"}),
    ("retroflex sibilant s", {"S": "s"}),
    ("palatal sibilant s", {"sh": "s"}),
    ("palatal stop c / aspirate ch", {"c": "c", "ch": "ch"}),
    ("palatal aspirate ch (stop stays ch)", {"ch": "ch"}),
    ("velar nasal n", {"ng": "n"}),
    ("velar nasal m", {"ng": "m"}),
    ("palatal nasal n", {"ny": "n"}),
    ("vocalic r as r", {"R": "r", "RR": "r"}),
    ("vocalic r as ru", {"R": "ru", "RR": "ruu"}),
    ("anusvara homorganic before stops", {"M_homorganic": True}),
    ("anusvara n", {"M": "n"}),
    ("visarga inside a line dropped", {"H": ""}),
    ("line-final visarga dropped", {"H_final": ""}),
    ("line-final visarga as ha", {"H_final": "ha"}),
    ("anusvara dropped", {"M": ""}),
    ("v as w", {"v": "w"}),
    ("candrabindu n", {"~": "n"}),
    ("aspirates without h (kh->k ...)", {"kh": "k", "gh": "g", "th": "t", "dh": "d", "ph": "p", "bh": "b", "jh": "j"}),
    ("diphthong ai as e / au as o", {"ai": "e", "au": "o"}),
]


def load_profile() -> dict:
    if os.path.exists(PROFILE_PATH):
        return json.load(open(PROFILE_PATH, encoding="utf-8"))["profile"]
    return dict(BASE_PROFILE)


def anusvara(prof: dict, next_cons: str | None) -> str:
    """Spelling of an anusvara given the consonant that follows it (None at a pause / before a vowel)."""
    if prof.get("M_homorganic") and next_cons in AC.STOP_CLASS:
        return prof[AC.HOMORGANIC_NASAL[AC.STOP_CLASS[next_cons]]]
    return prof["M"]


def romanise_line(aks: list[dict], prof: dict) -> list[tuple[str, int, str]]:
    """Reference aksharas of ONE line -> [(roman char, akshara index in the line, role)]."""
    out: list[tuple[str, int, str]] = []
    n = len(aks)
    for k, a in enumerate(aks):
        onset, vowel, post = AC.syl_phonemes(a)
        for c in onset:
            out += [(ch, k, "onset") for ch in prof[c]]
        out += [(ch, k, "vowel") for ch in prof[vowel]]
        nxt = None
        if a.get("coda"):
            cs = AC.cons_symbols(a["coda"])
            nxt = cs[0] if cs else None
        elif k + 1 < n:
            on2 = AC.syl_phonemes(aks[k + 1])[0]
            nxt = on2[0] if on2 else None
        for p in post:
            if p == "M":
                out += [(ch, k, "mark") for ch in anusvara(prof, nxt)]
            elif p == "H":
                out += [(ch, k, "mark") for ch in prof["H_final" if k == n - 1 else "H"]]
            elif p == "~":
                out += [(ch, k, "mark") for ch in prof[p]]
            else:
                out += [(ch, k, "coda") for ch in prof[p]]
    return out


def roman_string(aks: list[dict], prof: dict) -> str:
    return "".join(ch for ch, _k, _r in romanise_line(aks, prof))
