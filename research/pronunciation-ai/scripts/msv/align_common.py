"""
align_common.py -- shared helpers of the MSV study ALIGNMENT stage (2026-12-12).

Import only; run nothing from here. All outputs of this stage go to MSV_ROOT/align (outside the repo).

What lives here
  * paths and constants used by every align_*.py script,
  * load_reference(): reference.json (+ optional reference_addenda.json) flattened to lines / aksharas,
  * a Devanagari -> phoneme-symbol parse built on text_scan.syllabify (imported unchanged),
  * canonical akshara keys (spelling-neutral) and a graded akshara distance for the coarse DP,
  * the ASR breath groups: the greedy token stream cut at the front end's pauses and re-segmented
    into aksharas with the SAME syllabifier as the reference,
  * small numeric helpers (percentiles, JSON dump).

Rights: the recording is a commercial release (private local study), the Su-srota weights have no
licence and the MMS_FA weights are CC-BY-NC 4.0. Nothing here copies code from the Su-srota
repository; everything is written for this project.
"""
from __future__ import annotations

import json
import os
import sys
import unicodedata

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for _p in (HERE, SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import text_scan as TS  # noqa: E402  (reference stage's syllabifier, imported unchanged)

ML_ROOT = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
MSV_ROOT = os.path.join(ML_ROOT, "msv")
ASR_DIR = os.path.join(MSV_ROOT, "asr")
TEXT_DIR = os.path.join(MSV_ROOT, "text")
ALIGN_DIR = os.path.join(MSV_ROOT, "align")
WAV_16K = os.path.join(MSV_ROOT, "audio", "msv_16k_mono.wav")
REFERENCE = os.path.join(TEXT_DIR, "reference.json")
ADDENDA = os.path.join(ALIGN_DIR, "reference_addenda.json")
DURATION_S = 1785.84
CTC_STRIDE_S = 0.04     # Su-srota emissions (front end, measured)
MMS_STRIDE_S = 0.02     # MMS_FA emissions (wav2vec2 stride 320 samples)

VIRAMA, NUKTA, ANUSVARA, VISARGA, CANDRABINDU, OM = "्", "़", "ं", "ः", "ँ", "ॐ"

# ---------------------------------------------------------------------------------------------
# Devanagari -> phoneme symbols (internal ASCII symbols, one per sound; NOT a romanisation scheme
# for people -- the mapping to the MMS dictionary is in align_roman.py)
# ---------------------------------------------------------------------------------------------
CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "c", "छ": "ch", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "T", "ठ": "Th", "ड": "D", "ढ": "Dh", "ण": "N",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "S", "स": "s", "ह": "h", "ळ": "L",
}
VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "R", "ॠ": "RR", "ऌ": "lR", "ॡ": "lRR",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऍ": "e", "ऑ": "o", "ऎ": "e", "ऒ": "o",
}
NASALS = {"ng", "ny", "N", "n", "m"}
STOP_CLASS = {}
for _cls, _members in {"k": ["k", "kh", "g", "gh"], "c": ["c", "ch", "j", "jh"], "T": ["T", "Th", "D", "Dh"],
                       "t": ["t", "th", "d", "dh"], "p": ["p", "ph", "b", "bh"]}.items():
    for _m in _members:
        STOP_CLASS[_m] = _cls
HOMORGANIC_NASAL = {"k": "ng", "c": "ny", "T": "N", "t": "n", "p": "m"}
# coarse classes for "near miss" scoring: de-aspirated, retroflex -> dental, the three sibilants together
COARSE = {"kh": "k", "gh": "g", "ch": "c", "jh": "j", "Th": "t", "T": "t", "Dh": "d", "D": "d", "th": "t", "dh": "d",
          "N": "n", "ph": "p", "bh": "b", "sh": "s", "S": "s", "L": "l"}
VOWEL_QUALITY = {"a": "a", "aa": "a", "i": "i", "ii": "i", "u": "u", "uu": "u", "R": "R", "RR": "R"}


def cons_symbols(cluster: str) -> list[str]:
    """Consonant cluster as written ('क्ल', 'त्स', 'म्') -> phoneme symbols ['k','l']."""
    return [CONS[ch] for ch in cluster if ch in CONS]


def syl_phonemes(s: dict) -> tuple[tuple, str, tuple]:
    """One akshara (reference akshara or text_scan syllable) -> (onset symbols, vowel symbol, post symbols).
    post = anusvara 'M' / visarga 'H' / candrabindu '~' followed by coda consonants."""
    onset = tuple(cons_symbols(s.get("onset", "")))
    vowel = VOWELS.get(s.get("vowel", ""), "a")
    post = []
    if s.get("mark") == "anusvara":
        post.append("M")
    elif s.get("mark") == "visarga":
        post.append("H")
    if CANDRABINDU in s.get("text", ""):
        post.append("~")
    if s.get("text", "").startswith(OM):
        post.append("m")
    post += cons_symbols(s.get("coda", ""))
    return onset, vowel, tuple(post)


def canonical_keys(syls: list[dict]) -> list[tuple]:
    """Spelling-neutral akshara keys for ONE phrase (a line or a breath group), same length as syls.

    Neutralised (they are spellings of the same sounds, so they must not count as differences):
      * class nasal + homorganic stop written in the next akshara  ==  anusvara on this akshara
        ('...म्ब' / '...ंब', 'ङ्ग' / 'ंग', 'न्त' / 'ंत'),
      * phrase-final 'म्'  ==  anusvara,
      * a second, repeated vowel sign or mark emitted by the ASR is ignored by the syllabifier itself.
    Everything else is kept (visarga, sibilant doubling, vowel length, aspiration ...).
    """
    ph = [list(map(list, syl_phonemes(s))) for s in syls]  # [onset, [vowel], post] as lists
    keys_on = [list(p[0]) for p in ph]
    keys_v = [syl_phonemes(s)[1] for s in syls]
    keys_post = [list(syl_phonemes(s)[2]) for s in syls]
    n = len(syls)
    for k in range(n):
        on = keys_on[k]
        if k > 0 and len(on) >= 2 and on[0] in NASALS and on[1] in STOP_CLASS and HOMORGANIC_NASAL[STOP_CLASS[on[1]]] == on[0]:
            # nasal + homorganic stop: move the nasal to the previous akshara as anusvara
            if not keys_post[k - 1]:
                keys_on[k] = on[1:]
                keys_post[k - 1] = ["M"]
        post = keys_post[k]
        if post and post[-1] == "m" and (k == n - 1) and len(post) == 1:
            keys_post[k] = ["M"]
        if post == ["m"] and k < n - 1 and keys_on[k + 1] and keys_on[k + 1][0] in STOP_CLASS and STOP_CLASS[keys_on[k + 1][0]] == "p":
            keys_post[k] = ["M"]
    return [(tuple(keys_on[k]), keys_v[k], tuple(keys_post[k])) for k in range(n)]


def key_distance(a: tuple, b: tuple) -> float:
    """Graded distance in [0, 1] between two canonical akshara keys (0 = same)."""
    if a == b:
        return 0.0
    (ao, av, ap), (bo, bv, bp) = a, b
    if ao == bo:
        oc = 0.0
    else:
        ca, cb = tuple(COARSE.get(x, x) for x in ao), tuple(COARSE.get(x, x) for x in bo)
        if ca == cb or (ca and cb and (ca[-1] == cb[-1])) or (ca and cb and (ca[-len(cb):] == cb or cb[-len(ca):] == ca)):
            oc = 0.5
        else:
            oc = 1.0
    if av == bv:
        vc = 0.0
    elif VOWEL_QUALITY.get(av, av) == VOWEL_QUALITY.get(bv, bv):
        vc = 0.5
    else:
        vc = 1.0
    pc = 0.0 if ap == bp else 1.0
    return 0.45 * oc + 0.40 * vc + 0.15 * pc


def key_str(k: tuple) -> str:
    return "".join(k[0]) + k[1] + "".join(k[2])


# ---------------------------------------------------------------------------------------------
# reference
# ---------------------------------------------------------------------------------------------

def load_reference(with_addenda: bool = True) -> dict:
    """Flatten reference.json (and reference_addenda.json when present).

    Returns {"sections", "lines": [...], "aks": [...], "lineById": {...}}
      line: {idx, id, unitId, sectionId, part, kind, metre, inBase, source ('reference'|'addenda'), text, words,
             variants, a0, a1 (half-open range into aks), padaStarts [offsets inside the line]}
      aks : the reference akshara dicts, each extended with lineIdx, posInLine, padaIndex, posInPada, key
            (canonical key computed over its line).
    """
    R = json.load(open(REFERENCE, encoding="utf-8"))
    sections = [(s, "reference") for s in R["sections"]]
    if with_addenda and os.path.exists(ADDENDA):
        A = json.load(open(ADDENDA, encoding="utf-8"))
        sections += [(s, "addenda") for s in A.get("sections", [])]
    lines, aks = [], []
    for sec, src in sections:
        for u in sec["verses"]:
            for ln in u["lines"]:
                a0 = len(aks)
                pada_starts = []
                la = []
                for pi, p in enumerate(ln["padas"]):
                    pada_starts.append(len(la))
                    for qi, a in enumerate(p["aksharas"]):
                        b = dict(a)
                        b.update(lineIdx=len(lines), posInLine=len(la), padaIndex=pi, posInPada=qi,
                                 padaForm=p.get("form"))
                        la.append(b)
                for b, k in zip(la, canonical_keys(la)):
                    b["key"] = k
                aks.extend(la)
                lines.append({
                    "idx": len(lines), "id": ln["id"], "unitId": u["id"], "sectionId": sec["id"], "part": sec["part"],
                    "kind": u["kind"], "metre": u.get("metre"), "inBase": u.get("inBase", True), "source": src,
                    "labelType": u.get("labelType"), "proseType": u.get("proseType"),
                    "text": ln["text"], "words": ln["words"], "variants": ln.get("variants", []),
                    "a0": a0, "a1": len(aks), "padaStarts": pada_starts,
                    "nLinesInUnit": len(u["lines"]), "lineNoInUnit": int(ln["id"].rsplit(".", 1)[1]),
                })
    return {"raw": R, "lines": lines, "aks": aks, "lineById": {ln["id"]: ln for ln in lines}}


# ---------------------------------------------------------------------------------------------
# ASR breath groups
# ---------------------------------------------------------------------------------------------

def load_pauses() -> list[dict]:
    return json.load(open(os.path.join(ASR_DIR, "msv_pauses.json"), encoding="utf-8"))["pauses"]


def major_pauses(pauses: list[dict] | None = None) -> list[dict]:
    """The front end's pauses of class 'breath' or 'long' (>= 0.30 s), in time order."""
    pauses = pauses if pauses is not None else load_pauses()
    return [p for p in pauses if p["class"] in ("breath", "long")]


def breath_groups() -> list[dict]:
    """Voiced stretches between consecutive major pauses: [{g, startS, endS, pauseBefore, pauseAfter}]
    (startS = end of the previous pause, endS = start of the next pause; None at the file ends)."""
    mp = major_pauses()
    out = []
    for i in range(len(mp) + 1):
        s = mp[i - 1]["endS"] if i > 0 else 0.0
        e = mp[i]["startS"] if i < len(mp) else DURATION_S
        if e - s < 0.05:
            continue
        out.append({"g": len(out), "startS": round(s, 3), "endS": round(e, 3),
                    "pauseBefore": mp[i - 1]["i"] if i > 0 else None, "pauseAfter": mp[i]["i"] if i < len(mp) else None})
    return out


def asr_aksharas() -> tuple[list[dict], list[dict], list[dict]]:
    """Greedy token stream -> aksharas, segmented per breath group with text_scan.syllabify
    (the reference's own syllabifier, so both sides follow one convention).

    Returns (groups, tokens, hyp). Each hyp akshara:
      {h, g (group), text, onset, vowel, mark, coda, key, tok0, tok1, startFrame, startS (first token's start),
       peakS, minPosterior, irregular}
    """
    S = json.load(open(os.path.join(ASR_DIR, "msv_token_stream.json"), encoding="utf-8"))
    toks = S["tokens"]
    mp = major_pauses()
    mids = [0.5 * (p["startS"] + p["endS"]) for p in mp]
    groups = breath_groups()
    # group index of every token: number of pause midpoints before its peak
    bounds = np.array(mids)
    tg = np.searchsorted(bounds, np.array([t["peakS"] for t in toks]), side="right")
    # the first group in breath_groups() may be missing when the file starts inside a pause
    first_gap = 0 if (mp and mp[0]["startS"] >= 0.05) else 1
    by_group: dict[int, list[int]] = {}
    for ti, gi in enumerate(tg):
        by_group.setdefault(int(gi) - first_gap, []).append(ti)
    hyp: list[dict] = []
    for g in groups:
        tis = by_group.get(g["g"], [])
        g["tokens"] = [tis[0], tis[-1]] if tis else None
        chars, owner = [], []
        for ti in tis:
            for ch in toks[ti]["piece"].replace("▁", " "):
                chars.append(ch)
                owner.append(ti)
        text = "".join(chars)
        g["decoded"] = " ".join(text.split())
        clean, _words, syls = TS.syllabify(text)
        flat = clean.replace(" ", "")
        # owners of the characters that survived clean_line (two-pointer walk)
        own_flat, j = [], 0
        for ch in flat:
            while j < len(chars) and chars[j] != ch:
                j += 1
            own_flat.append(owner[j] if j < len(chars) else (owner[-1] if owner else -1))
            j += 1
        pos = 0
        g["h0"] = len(hyp)
        keys = canonical_keys(syls)
        for s, k in zip(syls, keys):
            n = len(s["text"])
            t0, t1 = own_flat[pos], own_flat[pos + n - 1]
            pos += n
            bare = s["onset"] + (s["vowel"] if s["text"].startswith(s["vowel"]) else "")
            irregular = any(ch in "ािीुूृॄेैोौ्" for ch in s["text"][len(s["onset"]) + 1:]) and len(s["text"]) > len(s["onset"]) + 2
            hyp.append({
                "h": len(hyp), "g": g["g"], "text": s["text"], "onset": s["onset"], "vowel": s["vowel"], "mark": s["mark"],
                "coda": s["coda"], "key": k, "tok0": t0, "tok1": t1,
                "startFrame": toks[t0]["startFrame"], "startS": toks[t0]["startS"], "peakS": toks[t0]["peakS"],
                "minPosterior": float(min(toks[t]["maxPosterior"] for t in range(t0, t1 + 1))),
                "irregular": bool(irregular), "_bare": bare,
            })
        g["h1"] = len(hyp)
    return groups, toks, hyp


# ---------------------------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------------------------

def pct(x, q) -> float:
    x = np.asarray(x, dtype=np.float64)
    return float(np.percentile(x, q)) if x.size else float("nan")


def dump(obj, path: str, indent: int | None = 1) -> None:
    def default(o):
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            return float(o)
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, tuple):
            return list(o)
        raise TypeError(type(o))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent, default=default)
    os.replace(tmp, path)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


# ---------------------------------------------------------------------------------------------
# forced alignment (torchaudio.functional.forced_align: an algorithm, no weights)
# ---------------------------------------------------------------------------------------------

def forced_align(lp: np.ndarray, targets: list[int]):
    """CTC forced alignment of `targets` (column indices, blank = 0 never included) to log-prob rows lp [T, C].

    Returns (spans, total) with spans = [(startFrame, endFrameExclusive, meanPosterior)] one per target
    (frames on which the best path emits that target; blank frames between targets belong to nobody)
    and total = log-likelihood of the best path (sum of its per-frame log-probabilities).
    Returns (None, -inf) when the target cannot fit into T frames.
    """
    import torch
    import torchaudio.functional as AF

    T, L = lp.shape[0], len(targets)
    reps = sum(1 for a, b in zip(targets, targets[1:]) if a == b)
    if L == 0 or T < L + reps:
        return None, float("-inf")
    em = torch.from_numpy(np.ascontiguousarray(lp, dtype=np.float32)).unsqueeze(0)
    tg = torch.tensor([targets], dtype=torch.int32)
    path, scores = AF.forced_align(em, tg, blank=0)
    sp = AF.merge_tokens(path[0], scores[0].exp(), blank=0)
    assert len(sp) == L, (len(sp), L)
    return [(int(s.start), int(s.end), float(s.score)) for s in sp], float(scores[0].sum())


def load_ctc_emissions() -> np.ndarray:
    return np.load(os.path.join(ASR_DIR, "msv_emissions_lp257.f16.npy")).astype(np.float32)


def load_mms_emissions(tag: str = "") -> tuple[np.ndarray, list[str]]:
    lp = np.load(os.path.join(ALIGN_DIR, f"mms_emissions_lp28{tag}.f16.npy")).astype(np.float32)
    meta = json.load(open(os.path.join(ALIGN_DIR, "mms_emissions_meta.json"), encoding="utf-8"))
    return lp, meta["labels"]
