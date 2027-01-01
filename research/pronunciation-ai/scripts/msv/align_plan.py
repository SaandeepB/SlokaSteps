"""
align_plan.py -- shared machinery for the "as recited" plan and the two forced aligners of the MSV
ALIGNMENT stage (import only).

A PLAN says, for every breath group (voiced stretch between two pauses >= 0.30 s found by the front
end), which reference aksharas are recited in it, in order.

This module holds
  * the text plumbing: spaced text of a run of aksharas, tokenisation for the Su-srota emissions,
    romanisation for the MMS emissions, application of variant readings (with a fresh scansion),
  * the two forced aligners (aligner A = Su-srota CTC emissions, aligner B = MMS_FA emissions),
  * the SUPPORT measure used for every "is this text really there?" decision.

Why a support measure and not just likelihood: both models have stretches where the blank swamps
every other output although the right pieces are still the best NON-blank candidates, in order
(measured: see the calibration in align_03_recited.py). In such a stretch the likelihood of ANY longer
text is lower than that of a shorter one, so likelihood cannot test presence. Support = the share of a
text's aligned targets that are the top non-blank output on at least one frame of their span. Correct
and wrong texts are separated by it (calibration numbers are stored in as_recited.json).

OM: the Su-srota vocabulary has an OM piece that the decoder never emitted in this recording; what it
emits where the text has OM is letters, sometimes fused onto the preceding syllable. Each aligner
therefore tries a small list of OM spellings and keeps the one with the best likelihood. This is a
spelling choice for an aligner, not a statement about how OM is pronounced.
"""
from __future__ import annotations

import difflib
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402
import align_roman as AR  # noqa: E402
import fe_common as FE  # noqa: E402  (front end: SentencePiece loader, column convention)
import text_scan as TS  # noqa: E402

WINDOW_MARGIN_S = 0.24          # both aligners see the breath group plus this much on either side
# Su-srota spellings of OM, as explicit vocabulary pieces (the tokenizer would merge a vowel sign into
# the preceding consonant's piece, but the model emits it on its own). 'ो...' = OM heard as a vowel sign
# continuing the previous syllable, 'ओ...' = as an independent vowel; the nasal as m, anusvara or n.
SU_OM = [["ॐ"], ["ओ", "म्"], ["ओ", "ं"], ["ओ", "न्"], ["ओ", "न"], ["ो", "म्"], ["ो", "ं"], ["ो", "न्"], ["ो", "न"]]
MMS_OM = ["om", "on", "o"]
_MATRAS = "ािीुूृॄेैोौ"


# ---------------------------------------------------------------------------------------------
# emissions
# ---------------------------------------------------------------------------------------------

class Susrota:
    """Saved Su-srota emissions + the model's own Sanskrit SentencePiece tokenizer.

    Two tolerances are built in, because neither is a matter of sound:
      * word spacing: the tokenizer has separate pieces for word-initial and word-internal text
        ('▁स' / 'स'). The reference's spacing need not be the model's. Every target piece is therefore
        scored on the SUM of the probabilities of its two spellings (logaddexp of the two columns);
      * a bare '▁' piece (emitted by the tokenizer before a character that has no word-initial piece)
        carries no sound and is dropped from the targets.
    """

    def __init__(self) -> None:
        self.sp = FE.load_sa_sentencepiece()
        self.pieces = ["<blank>"] + [self.sp.id_to_piece(i) for i in range(self.sp.get_piece_size())]
        col = {p: i for i, p in enumerate(self.pieces)}
        lp = AC.load_ctc_emissions()
        m = lp.copy()
        self.n_twins = 0
        for p, c in col.items():
            if c == 0 or p == "▁":
                continue
            twin = p[1:] if p.startswith("▁") else "▁" + p
            if twin in col and twin != "▁":
                m[:, c] = np.logaddexp(lp[:, c], lp[:, col[twin]])
                self.n_twins += 1
        self.lp = m
        self.col = col
        self.stride = AC.CTC_STRIDE_S
        self.nb_max = m[:, 1:].max(axis=1)          # best non-blank log-prob per frame

    def targets(self, text: str) -> tuple[list[int], list[list[int]]]:
        """Spaced Devanagari text -> (target columns, for every target the indices of the NON-SPACE
        characters of `text` it covers)."""
        pieces = self.sp.encode(text, out_type=str)
        flat = text.replace(" ", "")
        cols, cover = [], []
        pos = 0
        for p in pieces:
            body = p.replace("▁", "")
            if not body:
                continue
            idx = []
            for ch in body:
                j = pos
                while j < len(flat) and flat[j] != ch and j < pos + 3:   # tolerate a normalised character
                    j += 1
                if j < len(flat) and flat[j] == ch:
                    idx.append(j)
                    pos = j + 1
                else:
                    idx.append(min(pos, len(flat) - 1))
            cols.append(self.col.get(p, 1))
            cover.append(idx)
        return cols, cover

    def frames(self, t0: float, t1: float) -> tuple[int, int]:
        return max(0, int(np.floor(t0 / self.stride))), min(self.lp.shape[0], int(np.ceil(t1 / self.stride)))


class Mms:
    def __init__(self, tag: str = "") -> None:
        self.lp, self.labels = AC.load_mms_emissions(tag)
        self.col = {c: i for i, c in enumerate(self.labels)}
        self.prof = AR.load_profile()
        self.stride = AC.MMS_STRIDE_S
        self.nb_max = self.lp[:, 1:].max(axis=1)

    def frames(self, t0: float, t1: float) -> tuple[int, int]:
        return max(0, int(np.floor(t0 / self.stride))), min(self.lp.shape[0], int(np.ceil(t1 / self.stride)))

    def greedy(self, t0: float, t1: float) -> str:
        f0, f1 = self.frames(t0, t1)
        g = self.lp[f0:f1].argmax(1)
        out, prev = [], 0
        for c in g:
            if c != prev and c != 0:
                out.append(self.labels[int(c)])
            prev = c
        return "".join(out)


# ---------------------------------------------------------------------------------------------
# aligner A: Su-srota
# ---------------------------------------------------------------------------------------------

def spaced_text(aks: list[dict]) -> tuple[str, list[int]]:
    """Aksharas -> (text with single spaces at word ends, owner akshara index of every NON-SPACE char).
    The reference's akshara text can straddle a word boundary ('त्स' in '...त् स...'): the space is then
    written before the akshara, where the tokenizer's word start matters least."""
    parts, owner = [], []
    for k, a in enumerate(aks):
        t = a["text"]
        if k > 0 and (aks[k - 1].get("isWordFinal") or aks[k - 1].get("lineKey") != a.get("lineKey")):
            parts.append(" ")
        parts.append(t)
        owner += [k] * len(t)
    return "".join(parts), owner


def _stretch_targets(S: Susrota, aks: list[dict], k0: int, split: bool):
    """Targets of a run of non-OM aksharas: (cols, cover [akshara indices per target], split flags).
    split=True: a piece that begins inside one akshara and ends inside the next ('ान' = vowel sign +
    next consonant) is cut at the akshara boundary and each part is tokenised on its own, so that every
    akshara gets a target that starts with it. Such targets are sub-threshold outputs for the model
    (it emitted the merged piece); they are flagged."""
    text, owner = spaced_text(aks)
    cols, cover = S.targets(text)
    flat = text.replace(" ", "")
    o_cols, o_cov, o_split = [], [], []
    for c, idx in zip(cols, cover):
        ks = [k0 + owner[min(j, len(owner) - 1)] for j in idx]
        uniq = []
        for k in ks:
            if not uniq or uniq[-1] != k:
                uniq.append(k)
        if len(uniq) == 1 or not split:
            o_cols.append(c)
            o_cov.append(uniq)
            o_split.append(False)
            continue
        word_initial = S.pieces[c].startswith("▁")
        runs = []
        for j, k in zip(idx, ks):
            if runs and runs[-1][0] == k:
                runs[-1][1].append(j)
            else:
                runs.append([k, [j]])
        for n, (k, js) in enumerate(runs):
            sub = "".join(flat[j] for j in js)
            for p in S.sp.encode(sub, out_type=str):
                body = p.replace("▁", "")
                if not body:
                    continue
                q = p if (n == 0 and word_initial) or not p.startswith("▁") else (body if body in S.col else p)
                o_cols.append(S.col.get(q, S.col.get(body, 1)))
                o_cov.append([k])
                o_split.append(True)
    return o_cols, o_cov, o_split


def ctc_align(S: Susrota, aks: list[dict], t0: float, t1: float, split: bool = False) -> dict | None:
    """Forced alignment of the aksharas to the Su-srota emissions in [t0, t1], best OM spelling.
    The run is tokenised in stretches between OM signs; each OM contributes the explicit pieces of the
    spelling being tried. Returns {score, om, cols, pieces, spans [(startFrameAbs, endFrameAbs,
    posterior)], cover [akshara indices per target], split [bool per target], top [bool per target: top
    non-blank on some frame of its span]} or None."""
    if not aks:
        return None
    om_pos = [k for k, a in enumerate(aks) if AC.OM in a["text"]]
    spellings = SU_OM if om_pos else [None]
    f0, f1 = S.frames(t0, t1)
    stretches, k0 = [], 0
    for k in om_pos + [len(aks)]:
        if k > k0:
            stretches.append((k0,) + _stretch_targets(S, aks[k0:k], k0, split))
        if k < len(aks):
            stretches.append((k, None, None, None))
        k0 = k + 1
    best = None
    for sp_ in spellings:
        cols, cov, spl = [], [], []
        for k, c, v, f in stretches:
            if c is None:
                cols += [S.col[p] for p in sp_]
                cov += [[k] for _p in sp_]
                spl += [False for _p in sp_]
            else:
                cols += c
                cov += v
                spl += f
        spans, score = AC.forced_align(S.lp[f0:f1], cols)
        if spans is None:
            continue
        if best is None or score > best["score"]:
            sp_abs = [(a + f0, b + f0, p) for a, b, p in spans]
            top = [bool((S.lp[a:b, c] >= S.nb_max[a:b] - 1e-6).any()) for c, (a, b, _p) in zip(cols, sp_abs)]
            best = {"score": score, "om": "".join(sp_) if sp_ else None, "cols": cols, "spans": sp_abs, "cover": cov, "split": spl,
                    "top": top, "pieces": [S.pieces[c] for c in cols]}
    return best


# ---------------------------------------------------------------------------------------------
# aligner B: MMS_FA
# ---------------------------------------------------------------------------------------------

def roman_chars(aks: list[dict], prof: dict, om: str = "om") -> list[tuple[str, int, str]]:
    """[(roman char, akshara index, role)] for a run of aksharas; lines are romanised one by one
    (the line-final visarga rule needs the line ends). OM is spelled `om`: first letter = vowel, rest = coda."""
    out = []
    k0, n = 0, len(aks)
    while k0 < n:
        k1 = k0 + 1
        while k1 < n and aks[k1].get("lineKey") == aks[k0].get("lineKey"):
            k1 += 1
        by_k: dict[int, list] = {}
        for ch, k, role in AR.romanise_line(aks[k0:k1], prof):
            by_k.setdefault(k, []).append((ch, k0 + k, role))
        for k in range(k1 - k0):
            a = aks[k0 + k]
            if AC.OM in a["text"]:
                out.append((om[0], k0 + k, "vowel"))
                out += [(c, k0 + k, "coda") for c in om[1:]]
            else:
                out += by_k.get(k, [])
        k0 = k1
    return out


def mms_align(M: Mms, aks: list[dict], t0: float, t1: float) -> dict | None:
    """Forced alignment of the romanised aksharas to the MMS emissions in [t0, t1], best OM spelling.
    Returns {score, om, chars [(char, akshara index, role)], cols, spans, top} or None."""
    if not aks:
        return None
    spellings = MMS_OM if any(AC.OM in a["text"] for a in aks) else ["om"]
    f0, f1 = M.frames(t0, t1)
    best = None
    for om in spellings:
        chars = roman_chars(aks, M.prof, om)
        cols = [M.col[c] for c, _k, _r in chars]
        spans, score = AC.forced_align(M.lp[f0:f1], cols)
        if spans is None:
            continue
        if best is None or score > best["score"]:
            sp_abs = [(a + f0, b + f0, p) for a, b, p in spans]
            top = [bool((M.lp[a:b, c] >= M.nb_max[a:b] - 1e-6).any()) for c, (a, b, _p) in zip(cols, sp_abs)]
            best = {"score": score, "om": om, "chars": chars, "cols": cols, "spans": sp_abs, "top": top}
    return best


def support(res_ctc: dict | None, res_mms: dict | None, subset: set | None = None) -> dict:
    """Share of aligned targets that are the top non-blank output on a frame of their span, optionally
    restricted to the targets of the aksharas in `subset` (a Su-srota piece counts if it covers any of them)."""
    out = {"susrota": None, "susrotaN": 0, "mms": None, "mmsN": 0}
    if res_ctc is not None:
        fl = [t for t, cov in zip(res_ctc["top"], res_ctc["cover"]) if subset is None or any(k in subset for k in cov)]
        if fl:
            out["susrota"], out["susrotaN"] = round(float(np.mean(fl)), 3), len(fl)
    if res_mms is not None:
        fl = [t for t, (_c, k, _r) in zip(res_mms["top"], res_mms["chars"]) if subset is None or k in subset]
        if fl:
            out["mms"], out["mmsN"] = round(float(np.mean(fl)), 3), len(fl)
    return out


def blank_score(E, t0: float, t1: float) -> float:
    """Log-likelihood of 'nothing is said' (all blank) in [t0, t1] for emission holder E."""
    f0, f1 = E.frames(t0, t1)
    return float(E.lp[f0:f1, 0].sum())


# ---------------------------------------------------------------------------------------------
# variant readings
# ---------------------------------------------------------------------------------------------

def line_aksharas(ref: dict, line: dict) -> list[dict]:
    return ref["aks"][line["a0"]: line["a1"]]


def apply_readings(ref: dict, line: dict, edits: list) -> list[dict]:
    """Base aksharas of `line` with the given edits (aksStart, aksEnd, replacement text) applied.
    The edited line is scanned again with text_scan (weights, vowel length and pada split follow the
    text). Returned aksharas carry: gi (the base akshara's gi when the akshara is unchanged or replaces a
    base akshara position-for-position, else None), readingChanged, baseText, basePos (position of the
    corresponding base akshara in the line; for inserted aksharas the position they were inserted at)."""
    base = line_aksharas(ref, line)
    if not edits:
        out = []
        for n, a in enumerate(base):
            b = dict(a)
            b.update(readingChanged=False, baseText=a["text"], basePos=n)
            out.append(b)
        return out
    pieces = []
    k = 0
    eds = sorted(edits)
    ei = 0
    while k <= len(base):
        if ei < len(eds) and eds[ei][0] == k:
            s, e, txt = eds[ei]
            if k > 0 and base[k - 1]["isWordFinal"] and pieces and pieces[-1] != " ":
                pieces.append(" ")
            pieces.append(txt)
            if e > s and base[e - 1]["isWordFinal"] and e < len(base):
                pieces.append(" ")
            ei += 1
            if e > s:
                k = e
                continue
        if k == len(base):
            break
        if k > 0 and base[k - 1]["isWordFinal"] and pieces and pieces[-1] != " ":
            pieces.append(" ")
        pieces.append(base[k]["text"])
        k += 1
    new_text = " ".join("".join(pieces).split())
    scan = TS.scan_verse([new_text], prose=(line["kind"] != "verse"))
    new = []
    for pi, p in enumerate(scan["lines"][0]["padas"]):
        for qi, a in enumerate(p["aksharas"]):
            b = dict(a)
            b.update(padaIndex=pi, posInPada=qi, padaForm=p.get("form"))
            new.append(b)
    sm = difflib.SequenceMatcher(a=[a["text"] for a in base], b=[a["text"] for a in new], autojunk=False)
    gi_of = [None] * len(new)
    changed = [True] * len(new)
    base_text = [None] * len(new)
    base_pos = [0] * len(new)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        for j in range(j1, j2):
            base_pos[j] = min(i1, len(base) - 1)
        if tag == "equal":
            for d in range(i2 - i1):
                gi_of[j1 + d] = base[i1 + d]["gi"]
                changed[j1 + d] = False
                base_text[j1 + d] = base[i1 + d]["text"]
                base_pos[j1 + d] = i1 + d
        elif tag == "replace" and (i2 - i1) == (j2 - j1):
            for d in range(i2 - i1):
                gi_of[j1 + d] = base[i1 + d]["gi"]
                base_text[j1 + d] = base[i1 + d]["text"]
                base_pos[j1 + d] = i1 + d
    out = []
    for n, a in enumerate(new):
        b = dict(a)
        b.update(gi=gi_of[n], readingChanged=changed[n], baseText=base_text[n], basePos=base_pos[n], lineIdx=line["idx"], posInLine=n)
        out.append(b)
    for b, key in zip(out, AC.canonical_keys(out)):
        b["key"] = key
    return out
