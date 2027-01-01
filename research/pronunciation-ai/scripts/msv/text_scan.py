"""
text_scan.py -- Devanagari scansion: aksharas, laghu/guru weights, pada split, metre guess.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).
Importable (scan_line, scan_verse, split_danda_lines) and a CLI.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I text_scan.py "<devanagari verse, lines separated by danda>"      # table
  python -I text_scan.py --json "<devanagari>"                               # JSON
  python -I text_scan.py --prose "<devanagari>"                              # no pada/metre
  python -I text_scan.py --selftest [--fixtures /Users/bodas/SlokaSteps/ml/msv/text]

Weight rules implemented (as stated in en.wikipedia "Sanskrit prosody", section "Light and
heavy syllables", which cites Coulson 1976 p.21): a syllable is laghu only if its vowel is
short (a i u r-vocalic l-vocalic) and is followed by at most one consonant before the next
vowel; a syllable with anusvara or visarga is guru; everything else is guru (long vowel
aa ii uu rr-vocalic e ai o au, or short vowel before a consonant cluster). Clusters are
counted across word AND pada boundaries inside one danda-delimited line, never across a
danda. A short vowel closed by a consonant at the very end of a line is reported guru with
reason "final-consonant". The pada-final syllable is flagged isPadaFinal (anceps: metres
do not constrain it); its computed weight is still reported.

NOT implemented (documented weaknesses): the optional licence that keeps a short vowel
light before pr/hr/br/kr; resyllabified text output (a word-final halanta consonant before
a vowel-initial word is kept in the text of the akshara it is written with); mora-based
metres (arya etc.); Vedic accents.

Metre patterns come from gana strings. The gana table is the one in en.wikipedia "Sanskrit
prosody" (section "Gana"); each metre's gana sequence was read by the script author from
the definition line of Kedarabhatta's Vrttaratnakara chapter 3 as given on sa.wikisource
(sutra number in METRES below) -- the definition lines are themselves composed in the
metre they define, which is what --selftest checks.

This file imports common_text.py (read-only) for the project's normalisation; the
syllabifier here is separate because common_text.segment_aksharas is orthographic only.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True  # run with `python -I`: keep bytecode caches out of the repo
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import common_text as ct  # noqa: E402

# --------------------------------------------------------------------------- characters

VIRAMA = "्"
NUKTA = "़"
ANUSVARA = "ं"
VISARGA = "ः"
CANDRABINDU = "ँ"
AVAGRAHA = "ऽ"
OM = "ॐ"
DANDA = "।"
DDANDA = "॥"

INDEP_VOWELS = {
    "अ": "short", "आ": "long", "इ": "short", "ई": "long", "उ": "short", "ऊ": "long",
    "ऋ": "short", "ॠ": "long", "ऌ": "short", "ॡ": "long",
    "ए": "long", "ऐ": "long", "ओ": "long", "औ": "long",
    "ऍ": "long", "ऑ": "long", "ऎ": "short", "ऒ": "short",
}
MATRA_TO_VOWEL = {
    "ा": "आ", "ि": "इ", "ी": "ई", "ु": "उ", "ू": "ऊ", "ृ": "ऋ", "ॄ": "ॠ", "ॢ": "ऌ", "ॣ": "ॡ",
    "े": "ए", "ै": "ऐ", "ो": "ओ", "ौ": "औ", "ॅ": "ऍ", "ॉ": "ऑ", "ॆ": "ऎ", "ॊ": "ऒ",
}


def _is_consonant(ch: str) -> bool:
    o = ord(ch)
    return 0x0915 <= o <= 0x0939 or 0x0958 <= o <= 0x095F or 0x0978 <= o <= 0x097F


_KEEP = re.compile(r"[^ऀ-ॣॐॱ-ॿ ]")
_ZW = re.compile("[​‌‍﻿]")
_WS = re.compile(r"\s+")


def clean_line(text: str) -> str:
    """NFC; drop zero-width chars, dandas, digits, avagraha, Vedic accents and every
    non-Devanagari character; keep letters, marks, OM and single spaces."""
    text = unicodedata.normalize("NFC", text)
    text = _ZW.sub("", text)
    text = text.replace(AVAGRAHA, "")
    text = re.sub("[॑-॔]", "", text)
    text = _WS.sub(" ", text)
    text = _KEEP.sub(" ", text)
    return _WS.sub(" ", text).strip()


def split_danda_lines(text: str) -> list[str]:
    """Split a verse into danda / double-danda delimited lines (ASCII | also accepted).
    Newlines inside a danda-delimited line are treated as spaces."""
    text = unicodedata.normalize("NFC", text)
    parts = re.split("[" + DANDA + DDANDA + r"|]+", text)
    out = []
    for p in parts:
        p = re.sub(r"[0-9०-९.]+", " ", p)
        if clean_line(p):
            out.append(_WS.sub(" ", p).strip())
    return out


# --------------------------------------------------------------------------- syllabifier


def _tokenise_word(word: str) -> list[dict]:
    toks: list[dict] = []
    i, n = 0, len(word)
    while i < n:
        ch = word[i]
        if _is_consonant(ch):
            txt = ch
            i += 1
            if i < n and word[i] == NUKTA:
                txt += word[i]
                i += 1
            if i < n and word[i] == VIRAMA:
                toks.append({"t": "C", "text": txt + VIRAMA})
                i += 1
            elif i < n and word[i] in MATRA_TO_VOWEL:
                toks.append({"t": "C", "text": txt})
                toks.append({"t": "V", "vowel": MATRA_TO_VOWEL[word[i]], "text": word[i], "indep": False})
                i += 1
            else:
                toks.append({"t": "C", "text": txt})
                toks.append({"t": "V", "vowel": "अ", "text": "", "indep": False})
        elif ch in INDEP_VOWELS:
            toks.append({"t": "V", "vowel": ch, "text": ch, "indep": True})
            i += 1
        elif ch == OM:
            toks.append({"t": "V", "vowel": "ओ", "text": ch, "indep": True, "om": True})
            i += 1
        elif ch == ANUSVARA:
            toks.append({"t": "M", "mark": "anusvara", "text": ch})
            i += 1
        elif ch == VISARGA:
            toks.append({"t": "M", "mark": "visarga", "text": ch})
            i += 1
        elif ch == CANDRABINDU:
            toks.append({"t": "M", "mark": "candrabindu", "text": ch})
            i += 1
        else:  # stray matra / virama / unknown sign: keep the text, no phonetic content
            toks.append({"t": "X", "text": ch})
            i += 1
    return toks


def syllabify(text: str) -> tuple[str, list[str], list[dict]]:
    """Return (clean string, words, aksharas) for ONE line (no danda inside).

    Invariant: "".join(a["text"] for a in aksharas) == clean.replace(" ", "").
    """
    clean = clean_line(text)
    words = clean.split()
    syls: list[dict] = []
    pending: list[str] = []  # consonant texts since the last nucleus
    for wi, word in enumerate(words):
        for tok in _tokenise_word(word):
            t = tok["t"]
            if t == "C":
                pending.append(tok["text"])
            elif t == "V":
                n_cons = len(pending)
                if syls:
                    syls[-1]["followCons"] = n_cons
                if tok["indep"] and pending and syls:
                    # halanta consonant(s) written before a vowel-initial word (or OM):
                    # keep them in the text of the akshara they were written with.
                    syls[-1]["text"] += "".join(pending)
                    syls[-1]["coda"] = "".join(pending)
                    onset = ""
                else:
                    onset = "".join(pending)
                pending = []
                syls.append(
                    {
                        "text": onset + tok["text"],
                        "onset": onset,
                        "vowel": tok["vowel"],
                        "vowelLength": "long" if tok.get("om") else INDEP_VOWELS[tok["vowel"]],
                        "mark": "",
                        "coda": "",
                        "followCons": 0,
                        "wordIndex": wi,
                        "isOm": bool(tok.get("om")),
                    }
                )
            elif t == "M":
                if syls and not pending:
                    syls[-1]["text"] += tok["text"]
                    if tok["mark"] in ("anusvara", "visarga"):
                        syls[-1]["mark"] = tok["mark"]
                elif syls:
                    syls[-1]["text"] += "".join(pending) + tok["text"]
                    pending = []
            else:  # "X"
                if syls and not pending:
                    syls[-1]["text"] += tok["text"]
                else:
                    pending.append(tok["text"])
    if pending:
        if syls:
            syls[-1]["text"] += "".join(pending)
            syls[-1]["coda"] = syls[-1]["coda"] + "".join(pending)
            syls[-1]["followCons"] = len(pending)
            syls[-1]["lineFinalCoda"] = True
        pending = []
    n = len(syls)
    for i, s in enumerate(syls):
        s["isWordFinal"] = i == n - 1 or syls[i + 1]["wordIndex"] != s["wordIndex"]
        s["isLineFinal"] = i == n - 1
        reasons = []
        if s["vowelLength"] == "long":
            reasons.append("long-vowel")
        if s["mark"]:
            reasons.append(s["mark"])
        if s["isOm"]:
            reasons.append("om")
        if s["followCons"] >= 2 and not s.get("lineFinalCoda"):
            reasons.append("conjunct-follows")
        elif s.get("lineFinalCoda") and s["followCons"] >= 1:
            reasons.append("final-consonant")
        s["weight"] = "guru" if reasons else "laghu"
        s["weightReason"] = "+".join(reasons) if reasons else "short-open"
        s["isPadaFinal"] = False
        s.pop("lineFinalCoda", None)
        s.pop("isOm", None)
    return clean, words, syls


def pattern_of(syls: list[dict]) -> str:
    """G/L string; a syllable flagged extraMetrical (verse-initial OM) is left out."""
    return "".join("G" if s["weight"] == "guru" else "L" for s in syls if not s.get("extraMetrical"))


def _is_om_syllable(s: dict, words: list[str]) -> bool:
    return bool(words) and s["wordIndex"] == 0 and words[0] in (OM, "ओं", "ओम्") and s["vowel"] == "ओ"


# --------------------------------------------------------------------------- metres

GANA = {"ya": "LGG", "ma": "GGG", "ta": "GGL", "ra": "GLG", "ja": "LGL", "bha": "GLL", "na": "LLL", "sa": "LLG",
        "la": "L", "ga": "G"}

# name: (gana sequence, Vrttaratnakara sutra on sa.wikisource chapter 3, class by syllables per pada)
METRES = {
    "indravajra": ("ta ta ja ga ga", "3.28", "trishtubh"),
    "upendravajra": ("ja ta ja ga ga", "3.29", "trishtubh"),
    "shalini": ("ma ta ta ga ga", "3.34", "trishtubh"),
    "rathoddhata": ("ra na ra la ga", "3.38", "trishtubh"),
    "svagata": ("ra na bha ga ga", "3.39", "trishtubh"),
    "vamshastha": ("ja ta ja ra", "3.46", "jagati"),
    "indravamsha": ("ta ta ja ra", "3.47", "jagati"),
    "totaka": ("sa sa sa sa", "3.48", "jagati"),
    "drutavilambita": ("na bha bha ra", "3.49", "jagati"),
    "bhujangaprayata": ("ya ya ya ya", "3.55", "jagati"),
    "sragvini": ("ra ra ra ra", "3.56", "jagati"),
    "praharshini": ("ma na ja ra ga", "3.70", "atijagati"),
    "vasantatilaka": ("ta bha ja ja ga ga", "3.79", "shakvari"),
    "malini": ("na na ma ya ya", "3.87", "atishakvari"),
    "shikharini": ("ya ma na sa bha la ga", "3.93", "atyashti"),
    "prthvi": ("ja sa ja sa ya la ga", "3.94", "atyashti"),
    "harini": ("na sa ma ra sa la ga", "3.96", "atyashti"),
    "mandakranta": ("ma bha na ta ta ga ga", "3.97", "atyashti"),
    "shardulavikridita": ("ma sa ja sa ta ta ga", "3.101", "atidhriti"),
    "sragdhara": ("ma ra bha na ya ya ya", "3.104", "prakriti"),
}
PATTERNS = {name: "".join(GANA[g] for g in spec[0].split()) for name, spec in METRES.items()}
CLASS_BY_LEN = {8: "anushtubh", 11: "trishtubh", 12: "jagati", 13: "atijagati", 14: "shakvari", 15: "atishakvari",
                17: "atyashti", 19: "atidhriti", 21: "prakriti"}
PADA_LENGTHS = sorted(CLASS_BY_LEN)


def match_pada(pat: str) -> dict:
    """Best named pattern for one pada pattern; the last syllable is anceps (ignored)."""
    best = None
    for name, ref in PATTERNS.items():
        if len(ref) != len(pat):
            continue
        mism = [i + 1 for i in range(len(ref) - 1) if ref[i] != pat[i]]
        if best is None or len(mism) < len(best["mismatchPositions"]):
            best = {"name": name, "mismatchPositions": mism}
    if best is None:
        return {"name": None, "exact": False, "mismatchPositions": []}
    best["exact"] = not best["mismatchPositions"]
    return best


_ODD_FORMS = {"LGG": "pathya", "LLL": "na-vipula", "GLL": "bha-vipula", "GGG": "ma-vipula", "GLG": "ra-vipula"}


def shloka_check(pat: str, even: bool) -> dict:
    """Anushtubh (shloka) pada form from syllables 5-7 only (8-syllable padas).

    Even padas: the cadence u - u x ("iambic ending", en.wikipedia "Shloka") -> form "even";
    anything else "even-irregular". Odd padas: u - - = "pathya"; the four vipula names the
    article gives (na / bha / ma / ra = paeanic u u u, choriambic - u u, molossic - - -,
    trochaic - u -) are assigned from syllables 5-7 alone; the further restrictions on
    syllables 1-4 and the caesura rules are NOT checked. Anything else: "odd-irregular".
    ok = the pada is one of the recognised forms."""
    if len(pat) != 8:
        return {"form": f"{len(pat)}-syllable-pada", "ok": False}
    mid = pat[4:7]
    if even:
        ok = mid == "LGL"
        return {"form": "even" if ok else "even-irregular", "ok": ok}
    form = _ODD_FORMS.get(mid, "odd-irregular")
    return {"form": form, "ok": form != "odd-irregular"}


def _split_equal(syls: list[dict], length: int) -> list[list[dict]]:
    return [syls[i:i + length] for i in range(0, len(syls), length)]


def _score_split(line_syls: list[list[dict]], length: int) -> tuple[float, list[list[dict]]]:
    padas: list[list[dict]] = []
    for syls in line_syls:
        padas.extend(_split_equal(syls, length))
    score = 0.0
    for k, p in enumerate(padas):
        pat = pattern_of(p)
        if length == 8:
            form = shloka_check(pat, even=(k % 2 == 1))["form"]
            score += 1.0 if form in ("pathya", "even") else (0.8 if form.endswith("vipula") else 0.55)
        else:
            m = match_pada(pat)
            if m["name"] is None:
                score += 0.0
            elif m["exact"]:
                score += 1.0
            else:
                score += max(0.0, 0.9 - 0.2 * len(m["mismatchPositions"]))
    return score / max(1, len(padas)), padas


def _split_irregular_anushtubh(syls: list[dict]) -> list[list[dict]]:
    """Line of 15-18 syllables in an otherwise 16-per-line verse: cut once, at a word end
    nearest the middle, preferring a cut that leaves an 8-syllable pada."""
    n = len(syls)
    cands = [k for k in range(6, n - 5) if syls[k - 1]["isWordFinal"]]
    if not cands:
        cands = [n // 2]

    def cost(k: int) -> tuple:
        return (0 if (k == 8 or n - k == 8) else 1, abs(k - n / 2))

    k = min(cands, key=cost)
    return [syls[:k], syls[k:]]


def scan_verse(lines: list[str], prose: bool = False) -> dict:
    """Scan one verse given its danda-delimited lines. Returns
    {metre, metreClass, metreNotes[], syllableCount, lines:[{text, clean, words, pattern, padas:[{pattern,
    match?, aksharas:[...] }]}]}"""
    scanned = []
    for ln in lines:
        clean, words, syls = syllabify(ln)
        scanned.append({"text": ln, "clean": clean, "words": words, "syls": syls, "all": syls})
    notes: list[str] = []
    # A verse-initial OM that breaks the count is treated as extra-metrical: it stays in the
    # first pada's akshara list (flagged) but is not counted in the pattern or the pada split.
    if (not prose and scanned and scanned[0]["syls"] and _is_om_syllable(scanned[0]["syls"][0], scanned[0]["words"])):
        counts0 = [len(s["syls"]) for s in scanned]
        fits = any(all(c % L == 0 and 1 <= c // L <= 4 for c in counts0) for L in PADA_LENGTHS)
        counts1 = [counts0[0] - 1] + counts0[1:]
        fits1 = any(all(c % L == 0 and 1 <= c // L <= 4 for c in counts1) for L in PADA_LENGTHS)
        if not fits and fits1:
            scanned[0]["syls"][0]["extraMetrical"] = True
            scanned[0]["om"] = scanned[0]["syls"][0]
            scanned[0]["syls"] = scanned[0]["syls"][1:]
            notes.append("verse-initial OM treated as extra-metrical")
    counts = [len(s["syls"]) for s in scanned]
    total = sum(counts)
    metre, mclass = "unknown", None
    padas_per_line: list[list[list[dict]]] = []
    forms: list = []  # one entry per pada, in order (anushtubh form / named pattern / None)

    if prose or total == 0:
        metre = "prose"
        padas_per_line = [[s["syls"]] if s["syls"] else [] for s in scanned]
    else:
        feasible = [L for L in PADA_LENGTHS if all(c % L == 0 and 1 <= c // L <= 4 for c in counts)]
        best = None
        for L in feasible:
            sc, _ = _score_split([s["syls"] for s in scanned], L)
            # exact named long-metre fit beats the generic 8-syllable reading on a tie
            key = (round(sc, 6), L)
            if best is None or key > best[0]:
                best = (key, L)
        if best is not None:
            L = best[1]
            padas_per_line = [_split_equal(s["syls"], L) for s in scanned]
        elif (all(14 <= c <= 18 or c in (7, 8, 9) for c in counts)
              and 2 * sum(1 for c in counts if c in (16, 8)) >= len(counts)):
            # mostly regular 8/16-syllable lines with an odd one: irregular anushtubh
            L = 8
            for s in scanned:
                c = len(s["syls"])
                if c == 16:
                    padas_per_line.append(_split_equal(s["syls"], 8))
                elif c in (7, 8, 9):
                    padas_per_line.append([s["syls"]])
                    if c != 8:
                        notes.append(f"line with {c} syllables kept as one irregular anushtubh pada")
                else:
                    padas_per_line.append(_split_irregular_anushtubh(s["syls"]))
                    notes.append(f"line has {c} syllables (expected 16): split at a word end, irregular pada")
        else:
            L = None
            padas_per_line = [[s["syls"]] for s in scanned]
            notes.append("syllables per line " + str(counts) + " fit no supported pada length")

        if L == 8:
            metre, mclass = "anushtubh", "anushtubh"
            k = 0
            for lp in padas_per_line:
                for p in lp:
                    chk = shloka_check(pattern_of(p), even=(k % 2 == 1))
                    forms.append(chk["form"])
                    if len(p) != 8:
                        notes.append(f"pada {k + 1}: {len(p)} syllables")
                    elif not chk["ok"]:
                        notes.append(f"pada {k + 1}: {chk['form']} ({pattern_of(p)})")
                    k += 1
        elif L is not None:
            mclass = CLASS_BY_LEN[L]
            names = []
            k = 0
            for lp in padas_per_line:
                for p in lp:
                    m = match_pada(pattern_of(p))
                    k += 1
                    forms.append(m["name"] if m["name"] and m["exact"] else None)
                    if m["name"] and m["exact"]:
                        names.append(m["name"])
                    else:
                        names.append(None)
                        near = f"nearest {m['name']} differs at {m['mismatchPositions']}" if m["name"] else "no pattern"
                        notes.append(f"pada {k}: {pattern_of(p)} matches no known {L}-syllable pattern ({near})")
            uniq = set(names)
            if None in uniq:
                metre = mclass + "-unidentified"
            elif len(uniq) == 1:
                metre = names[0]
            elif uniq <= {"indravajra", "upendravajra"}:
                metre = "upajati"
            elif uniq <= {"vamshastha", "indravamsha"}:
                metre = "upajati-jagati"
            else:
                metre = mclass + "-mixed"
                notes.append("padas in different named patterns: " + ",".join(str(x) for x in names))

    out_lines = []
    fi = 0
    for s, lp in zip(scanned, padas_per_line):
        padas = []
        for pi, p in enumerate(lp):
            if p and metre != "prose":
                p[-1]["isPadaFinal"] = True
            if pi == 0 and s.get("om") is not None:
                p = [s["om"]] + p
            padas.append({"pattern": pattern_of(p), "form": forms[fi] if fi < len(forms) else None, "aksharas": p})
            fi += 1
        if not lp and s.get("om") is not None:
            padas.append({"pattern": "", "form": None, "aksharas": [s["om"]]})
        out_lines.append(
            {"text": s["text"], "clean": s["clean"], "words": s["words"], "pattern": pattern_of(s["all"]),
             "padas": padas}
        )
    return {"metre": metre, "metreClass": mclass, "metreNotes": notes, "syllableCount": total,
            "syllablesPerLine": counts, "lines": out_lines}


def scan_line(text: str) -> dict:
    """Scan a single line as prose (no pada split)."""
    return scan_verse([text], prose=True)["lines"][0]


def scan_text(text: str, prose: bool = False) -> dict:
    """Scan a whole verse given as one string (danda separated lines)."""
    return scan_verse(split_danda_lines(text), prose=prose)


# --------------------------------------------------------------------------- self test

IAST_SHLOKA_CASES = [
    # (iast odd pada, scansion as printed in en.wikipedia "Shloka" (u = light, - = heavy), the vipula
    #  the article cites it for; the second is given as a further example in the same sentence)
    ("tapaḥsvādhyāyanirataṃ", "u---uuu-", "na-vipula"),
    ("manyur dehāvadhir ayaṃ", "----uuu-", "na-vipula"),
    ("yiyakṣamāṇenāhūtaḥ", "u-u-----", "ma-vipula"),
]


def _wikitext(path: str) -> str:
    d = json.load(open(path, encoding="utf-8"))
    return next(iter(d["query"]["pages"].values()))["revisions"][0]["slots"]["main"]["*"]


def selftest(fixtures: str) -> int:
    results = {"tests": [], "summary": {}}
    n_pass = n_fail = 0

    def record(group: str, name: str, ok: bool, detail: str) -> None:
        nonlocal n_pass, n_fail
        n_pass += ok
        n_fail += not ok
        results["tests"].append({"group": group, "name": name, "pass": bool(ok), "detail": detail})
        print(("PASS " if ok else "FAIL ") + f"[{group}] {name}: {detail}")

    # 1. Vrttaratnakara definitions are composed in the metre they define.
    vr = _wikitext(os.path.join(fixtures, "raw/wikisource_vrttaratnakara/page.json"))
    sutras = {}
    for m in re.finditer(r"^(.*?)॥\s*३\.([०-९]+)\s*॥", vr, re.M):
        num = "3." + "".join(str("०१२३४५६७८९".index(c)) for c in m.group(2))
        sutras[num] = m.group(1).strip(" ()")
    for name, (ganas, sutra, _cls) in METRES.items():
        line = sutras.get(sutra)
        if line is None:
            record("vrttaratnakara", name, False, f"sutra {sutra} not found in fixture")
            continue
        _c, _w, syls = syllabify(line)
        pat = pattern_of(syls)
        ref = PATTERNS[name]
        if len(pat) != len(ref):
            record("vrttaratnakara", name, False,
                   f"sutra {sutra}: scanned {len(pat)} syllables {pat}, expected {len(ref)} {ref}")
            continue
        mism = [i + 1 for i in range(len(ref) - 1) if ref[i] != pat[i]]
        record("vrttaratnakara", name, not mism,
               f"sutra {sutra} ({ganas}): scanned {pat} expected {ref}" + (f" mismatch at {mism}" if mism else ""))

    # 2. Meghaduta 1 as quoted in en.wikipedia "Mandakranta metre" (stated metre: mandakranta).
    mk = _wikitext(os.path.join(fixtures, "raw/wikipedia_prosody/Mandākrāntā_metre.json"))
    dev = re.findall(r"\{\{lang\|sa\|([^}]*)\}\}", mk)
    megh = [d for d in dev if len(clean_line(d)) > 30]
    megh = megh[-4:] if len(megh) >= 5 else megh[:4]
    verse = scan_verse(split_danda_lines(" ".join(megh)))
    record("wikipedia-mandakranta", "Meghaduta 1.1 metre guess", verse["metre"] == "mandakranta",
           f"guessed {verse['metre']}; syllables per line {verse['syllablesPerLine']}; notes {verse['metreNotes']}")
    mdef = [d for d in dev if "मन्दाक्रान्ता" in d and len(clean_line(d)) > 20]
    if mdef:
        _c, _w, syls = syllabify(mdef[0])
        pat = pattern_of(syls)
        ref = PATTERNS["mandakranta"]
        ok = len(pat) == len(ref) and all(ref[i] == pat[i] for i in range(len(ref) - 1))
        record("wikipedia-mandakranta", "definition line as printed on Wikipedia", ok, f"scanned {pat} expected {ref}")
    for nm, sym in (("mandakranta", "– – – – | u u u u u – | – u – – u – x"),
                    ("shalini", "– – – – | – u – – u – x"),
                    ("sragdhara", "– – – – u – – | u u u u u u – | – u – – u – x")):
        present = sym in mk
        conv = "".join({"–": "G", "u": "L", "x": "x"}.get(c, "") for c in sym)
        ours = PATTERNS[nm][:-1] + "x"
        record("wikipedia-mandakranta", f"{nm} pattern equals the article's printed scheme", present and conv == ours,
               f"article scheme present={present}; article {conv}; table {ours}")

    # 3. Shloka padas whose scansion is printed in en.wikipedia "Shloka" (IAST -> Devanagari by
    #    indic_transliteration; no hand typing of Devanagari).
    sh = _wikitext(os.path.join(fixtures, "raw/wikipedia_prosody/Shloka.json"))
    try:
        from indic_transliteration import sanscript
    except Exception as exc:  # noqa: BLE001
        sanscript = None
        record("wikipedia-shloka", "indic_transliteration import", False, repr(exc))
    if sanscript is not None:
        for iast, sym, vip in IAST_SHLOKA_CASES:
            in_article = iast in sh
            dv = sanscript.transliterate(iast, sanscript.IAST, sanscript.DEVANAGARI)
            _c, _w, syls = syllabify(dv)
            pat = pattern_of(syls)
            ref = sym.replace("u", "L").replace("-", "G")
            record("wikipedia-shloka", iast, in_article and pat == ref,
                   f"in article={in_article}; scanned {pat} expected {ref}")
            form = shloka_check(pat, even=False)["form"]
            record("wikipedia-shloka", iast + " odd-pada form", form == vip, f"classified {form}, article: {vip}")

    # 4. Agreement with the project's orthographic segmenter on the same fixture lines.
    same = diff = 0
    examples = []
    for num, line in sorted(sutras.items()):
        mine = [s["text"] for s in syllabify(line)[2]]
        theirs = ct.segment_aksharas(line)
        if mine == theirs:
            same += 1
        else:
            diff += 1
            if len(examples) < 5:
                examples.append({"sutra": num, "text_scan": mine, "common_text": theirs})
    record("consistency", "akshara segmentation equals common_text.segment_aksharas on Vrttaratnakara ch.3 lines",
           diff == 0, f"identical on {same} of {same + diff} lines; differing: {examples}")

    # 5. Join invariant.
    bad = 0
    for num, line in sutras.items():
        clean, _w, syls = syllabify(line)
        if "".join(s["text"] for s in syls) != clean.replace(" ", ""):
            bad += 1
    record("consistency", "akshara texts concatenate back to the cleaned line", bad == 0,
           f"{len(sutras) - bad} of {len(sutras)} lines")

    results["summary"] = {"pass": n_pass, "fail": n_fail, "total": n_pass + n_fail}
    print(f"SELFTEST pass={n_pass} fail={n_fail} total={n_pass + n_fail}")
    out = os.path.join(fixtures, "scan_selftest.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=1)
    print("wrote", out)
    return 0


# --------------------------------------------------------------------------- CLI


def _print_table(res: dict) -> None:
    print(f"metre: {res['metre']}   class: {res['metreClass']}   syllables: {res['syllableCount']} "
          f"per line {res['syllablesPerLine']}")
    for note in res["metreNotes"]:
        print("  note:", note)
    for li, line in enumerate(res["lines"]):
        print(f"line {li + 1}: {line['text']}")
        for pi, pada in enumerate(line["padas"]):
            aks = " ".join(a["text"] for a in pada["aksharas"])
            form = f" ({pada['form']})" if pada.get("form") else ""
            print(f"  pada {pi + 1} [{len(pada['aksharas'])}] {pada['pattern']}{form}  {aks}")
            for a in pada["aksharas"]:
                flag = " (pada-final, anceps)" if a["isPadaFinal"] else ""
                print(f"      {a['text']}\t{a['vowel']}\t{a['vowelLength']}\t{a['weight']}\t{a['weightReason']}{flag}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Devanagari scansion (aksharas, laghu/guru, metre guess)")
    ap.add_argument("text", nargs="?", help="Devanagari text; '-' or omitted reads stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--prose", action="store_true", help="no pada split / metre guess")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--fixtures", default="/Users/bodas/SlokaSteps/ml/msv/text",
                    help="folder that holds raw/ fetched by text_fetch.py (selftest only)")
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    if a.selftest:
        return selftest(a.fixtures)
    text = sys.stdin.read() if a.text in (None, "-") else a.text
    res = scan_text(text, prose=a.prose)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        _print_table(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
