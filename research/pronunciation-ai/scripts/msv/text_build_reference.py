"""
text_build_reference.py -- build the machine-readable Devanagari reference of the Vishnu
Sahasranama stotra (traditional superset) from the fetched witnesses, with every
disagreement between witnesses recorded as a variant.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).

Usage (after `source ~/SlokaSteps/ml/env.sh`, and after text_fetch.py):
  python -I text_build_reference.py [--root /Users/bodas/SlokaSteps/ml/msv/text]

Outputs (all in the private folder <root>, never the repo):
  reference.json        sections -> verses -> lines -> padas -> aksharas, variants per line
  reference.txt         human-readable: ids + original line strings
  reference_lines.tsv   one line per reference line: lineId, kind, metre, norm, normOm
  variants.json         flat list of all variants + witness-only passages + summary counts
  build_report.json     every number printed by this script

Method
  Base text = witness A (sa.wikisource stotra page, CC BY-SA 4.0). Its wording is never
  changed. Witnesses B, C, D are aligned to A at akshara level (difflib.SequenceMatcher,
  autojunk off) on a canonical form; each difference is classified:
    orthographic  same sounds, different spelling convention (anusvara vs class nasal,
                  OM sign vs letters, doubled consonant after r, tt-v vs t-v, spacing)
    sandhi        visarga + sibilant written as doubled sibilant (or the reverse)
    reading       anything else (a different akshara, an omission or an addition)
  Passages that only a comparison witness has are listed under "witnessOnly" and are also
  inserted into the reference as extra verses flagged inBase=false.
"""
from __future__ import annotations

import argparse
import collections
import difflib
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True  # run with `python -I`: keep bytecode caches out of the repo
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (HERE, SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)
import common_text as ct  # noqa: E402
import text_scan as ts  # noqa: E402
import text_sources as src  # noqa: E402

DEFAULT_ROOT = "/Users/bodas/SlokaSteps/ml/msv/text"

DANDA, DDANDA = ts.DANDA, ts.DDANDA
VIRAMA, ANUSVARA, OM = ts.VIRAMA, ts.ANUSVARA, ts.OM

# Page headings of witness A -> part of the recitation. (Matching keys only; the strings
# are copied from the fetched page, not composed.)
HEADING_PART = {
    "मूलपाठः": "invocation",
    "पूर्वन्यासः": "nyasa",
    "अथ न्यासः": "nyasa",
    "अथ करन्यासः": "nyasa",
    "अथ षडङ्गन्यासः": "nyasa",
    "अथ ध्यानम्": "dhyana",
    "स्तोत्रम्": "nama",
    "उत्तरन्यासः": "uttara-pithika",
    "उपसंहारश्लोकाः": "closing",
    "पर्यायोपसंहारश्लोकाः": "closing-alternate",
}
PART_ABBR = {
    "invocation": "inv", "purva-pithika": "purva", "nyasa": "nyasa", "dhyana": "dhyana", "nama": "nama",
    "uttara-pithika": "uttara", "closing": "close", "closing-alternate": "closealt",
}
PART_NAME = {
    "invocation": "Invocation verses",
    "purva-pithika": "Purva-pithika (Vaishampayana / Yudhishthira / Bhishma dialogue)",
    "nyasa": "Nyasa prose",
    "dhyana": "Dhyana verses",
    "nama": "The thousand names",
    "uttara-pithika": "Uttara-pithika / phalashruti",
    "closing": "Closing verses",
    "closing-alternate": "Alternate closing verses",
}
WITNESS_KEYS = {"A": "A_wikisource", "B": "B_stotranidhi", "C": "C_wikisource_mbh", "D": "D_swamikrishnananda"}

_DIGITS = "०१२३४५६७८९"
_SPEAKER = re.compile(r"वाच\s*[—–\-।]*\s*$")
_VERSE_END = re.compile(r"॥\s*([०-९0-9]*)\s*॥?\s*$")


def dev_to_int(s: str) -> int | None:
    if not s:
        return None
    return int("".join(str(_DIGITS.index(c)) if c in _DIGITS else c for c in s))


# ----------------------------------------------------------------------------- base parse


def parse_base(lines: list[str]) -> list[dict]:
    units: list[dict] = []
    part = None
    pending: list[str] = []

    def flush_pending() -> None:
        nonlocal pending
        if pending:
            units.append({"part": part, "kind": "prose", "printed": pending})
            pending = []

    first_content = True
    for ln in lines:
        if ln.startswith("## "):
            flush_pending()
            head = ln[3:].strip()
            if head not in HEADING_PART:
                raise SystemExit(f"unknown heading in base: {head!r}")
            part = HEADING_PART[head]
            units.append({"part": part, "kind": "label", "labelType": "heading", "printed": [head]})
            continue
        bare = ts.clean_line(ln)
        n_aks = len(ts.syllabify(ln)[2])
        if _SPEAKER.search(ln) and n_aks <= 12:
            flush_pending()
            if part == "invocation":
                part = "purva-pithika"
            units.append({"part": part, "kind": "label", "labelType": "speaker", "printed": [ln]})
        elif part == "nyasa":
            units.append({"part": part, "kind": "prose", "printed": [ln]})
        elif ln.startswith("॥") and ln.rstrip().endswith("॥") and n_aks <= 6:
            flush_pending()
            units.append({"part": part, "kind": "label", "labelType": "formula", "printed": [ln]})
        elif "नम इति" in bare:
            flush_pending()
            units.append({"part": part, "kind": "prose", "proseType": "refrain", "printed": [ln]})
        elif bare.startswith("इति ") and not pending:
            units.append({"part": part, "kind": "label", "labelType": "colophon", "printed": [ln]})
        elif first_content and part == "invocation" and not re.search(r"[०-९]", ln) and ln.rstrip().endswith("॥"):
            units.append({"part": part, "kind": "label", "labelType": "title", "printed": [ln]})
        else:
            pending.append(ln)
            m = _VERSE_END.search(ln)
            if m:
                units.append({"part": part, "kind": "verse", "printed": pending,
                              "sourceNumber": dev_to_int(m.group(1))})
                pending = []
        first_content = False
    flush_pending()
    return units


_PAREN = re.compile(r"\(\s*(?:or\s+)?([^)]*)\)")


def danda_lines(printed: list[str]) -> list[dict]:
    """Join printed sub-lines into danda-delimited lines; keep the sub-lines. A bracketed
    editorial alternate inside a line ("word (or other-word)") is taken out of the text and
    returned under "inline" as (index of the word it follows, alternate)."""
    out, cur, inline = [], [], []

    def close() -> None:
        nonlocal cur, inline
        out.append({"text": " ".join(cur), "printed": cur, "inline": inline})
        cur, inline = [], []

    for p in printed:
        p2 = _VERSE_END.sub("॥", p).strip()
        p2 = re.sub("^[" + DANDA + DDANDA + r"\s]+", "", p2)
        # a danda in the middle of a printed line also ends a line
        pieces = [x for x in re.split("(?<=[" + DANDA + DDANDA + "])", p2) if x.strip()]
        for piece in pieces:
            words_before = len(ts.clean_line(" ".join(cur)).split())
            while True:
                m = _PAREN.search(piece)
                if not m:
                    break
                wi = words_before + len(ts.clean_line(piece[:m.start()]).split()) - 1
                if ts.clean_line(m.group(1)):
                    inline.append((wi, m.group(1).strip()))
                piece = (piece[:m.start()].rstrip() + " " + piece[m.end():].lstrip()).strip()
            cur.append(re.sub(r"\s+", " ", piece.strip()))
            if piece.rstrip().endswith((DANDA, DDANDA)):
                close()
    if cur:
        close()
    return out


# ----------------------------------------------------------------------------- canonical forms

_CONS = "क-ह"
_INDEP_TO_MATRA = {v: k for k, v in ts.MATRA_TO_VOWEL.items()}
_INDEP_TO_MATRA["अ"] = ""
_INDEP = "".join(k for k in ts.INDEP_VOWELS)
_CLASS = {"ङ": "कखगघ", "ञ": "चछजझ", "ण": "टठडढ", "न": "तथदध", "म": "पफबभ"}
# halanta consonant + space + vowel-initial word; OM written in letters is never joined
_JOIN = re.compile(f"([{_CONS}]़?){VIRAMA} +(?!ओं(?: |$)|ओम्(?: |$))([{_INDEP}])")


def spacing_neutral(clean: str) -> str:
    """halanta consonant + space + vowel-initial word -> written joined; all spaces removed."""
    s = _JOIN.sub(lambda m: m.group(1) + _INDEP_TO_MATRA[m.group(2)], clean)
    return s.replace(" ", "")


_SIB = "शषस"


def canon1(clean: str) -> str:
    """Spelling-convention-free form (see module docstring: 'orthographic')."""
    s = _JOIN.sub(lambda m: m.group(1) + _INDEP_TO_MATRA[m.group(2)], clean)
    s = s.replace(OM, "ओं")
    s = re.sub("ओम्(?= |$)", "ओं", s)
    s = re.sub("म्(?= |$)", ANUSVARA, s)
    s = s.replace(" ", "")
    for nas, stops in _CLASS.items():
        s = re.sub(f"{nas}{VIRAMA}(?=[{stops}])", ANUSVARA, s)
    s = re.sub(f"म{VIRAMA}(?=[शषसहमव])", ANUSVARA, s)      # m before sibilant / h / m / v
    s = re.sub(f"न{VIRAMA}(?=न)", ANUSVARA, s)             # n-n written anusvara-n
    s = re.sub(f"र्([{_CONS}]){VIRAMA}\\1", "र्\\1", s)      # doubled consonant after r
    s = s.replace("र्द्ध", "र्ध")
    # doubled non-sibilant consonant before another consonant (t-t-v -> t-v)
    s = re.sub(f"([क-रल-वह]){VIRAMA}\\1{VIRAMA}(?=[{_CONS}])", "\\1" + VIRAMA, s)
    return s


def canon2(c1: str) -> str:
    """canon1 + visarga-sibilant assimilation undone ('sandhi')."""
    for sib in _SIB:
        c1 = c1.replace(sib + VIRAMA + sib, "ः" + sib)
    return c1


def three_forms(line_text: str) -> tuple[list[str], list[str], list[str]]:
    """(spacing-neutral raw, canon1, canon2) akshara texts of one danda-free line; the three
    lists always have the same length (canonicalisation never adds or removes a vowel)."""
    clean = ts.clean_line(line_text)
    r0 = [s["text"] for s in ts.syllabify(spacing_neutral(clean))[2]]
    c1s = canon1(clean)
    c1 = [s["text"] for s in ts.syllabify(c1s)[2]]
    c2 = [s["text"] for s in ts.syllabify(canon2(c1s))[2]]
    if not (len(r0) == len(c1) == len(c2)):
        c1 = list(r0)
        c2 = list(r0)
    return r0, c1, c2


_SEG_SPLIT = re.compile("[" + DANDA + DDANDA + ",]+")


def witness_tokens(lines: list[str]) -> dict:
    """Akshara tokens of a witness. Printed lines are joined up to the next danda (as for
    the base) so that sandhi context is the same; commas also end a segment."""
    r0, c1, c2, where = [], [], [], []
    buf: list[tuple[int, str]] = []

    def flush() -> None:
        nonlocal buf
        if not buf:
            return
        text = " ".join(t for _, t in buf)
        a, b, c = three_forms(text)
        counts = [len(ts.syllabify(t)[2]) for _, t in buf]
        if sum(counts) != len(a):  # should not happen; keep the mapping usable anyway
            counts = [len(a)] + [0] * (len(buf) - 1)
        r0.extend(a)
        c1.extend(b)
        c2.extend(c)
        for (li, _), n in zip(buf, counts):
            where.extend([li] * n)
        buf = []

    for li, ln in enumerate(lines):
        if ln.startswith("## "):
            flush()
            continue
        if _SPEAKER.search(ln):
            flush()
            buf.append((li, ln))
            flush()
            continue
        pieces = _SEG_SPLIT.split(ln)
        ends_open = not re.search("[" + DANDA + DDANDA + r",]\s*[०-९0-9 ॥।)\]*]*$", ln)
        for k, seg in enumerate(pieces):
            if ts.clean_line(seg):
                buf.append((li, seg))
            if k < len(pieces) - 1 or not ends_open:
                flush()
    flush()
    return {"r0": r0, "c1": c1, "c2": c2, "line": where}


def clean_opcodes(ops: list[tuple]) -> list[tuple]:
    """Merge a short 'equal' run (1-5 aksharas) that sits between two non-equal runs, each
    longer than twice its length + 2, into one 'replace' run (difflib anchors on
    coincidental short matches inside passages that one side simply lacks)."""
    ops = [list(o) for o in ops]
    changed = True
    while changed:
        changed = False
        for k in range(1, len(ops) - 1):
            tag, i1, i2, j1, j2 = ops[k]
            if tag != "equal":
                continue
            e = i2 - i1
            pl = ops[k - 1]
            nx = ops[k + 1]
            if pl[0] == "equal" or nx[0] == "equal":
                continue
            left = max(pl[2] - pl[1], pl[4] - pl[3])
            right = max(nx[2] - nx[1], nx[4] - nx[3])
            if e <= 5 and min(left, right) >= 2 * e + 2:
                ops[k - 1:k + 2] = [["replace", pl[1], nx[2], pl[3], nx[4]]]
                changed = True
                break
    out = []
    for tag, i1, i2, j1, j2 in ops:
        if tag != "equal":
            tag = "delete" if j1 == j2 else ("insert" if i1 == i2 else "replace")
        out.append((tag, i1, i2, j1, j2))
    return out


def slide_deletes(ops: list[tuple], c2: list[str], r0: list[str], line_start: set, max_shift: int = 40) -> list[tuple]:
    """A deleted run in a-b-a can equally be read as "a-b" deleted or "b-a" deleted. Prefer
    the reading in which the deleted run starts at the start of a base line (so that a
    whole missing line is reported as missing, not as two half lines)."""
    ops = [list(o) for o in ops]
    k = 0
    while k < len(ops):
        tag, i1, i2, j1, _j2 = ops[k]
        if tag != "delete" or i1 in line_start:
            k += 1
            continue
        prv = ops[k - 1] if k > 0 and ops[k - 1][0] == "equal" else None
        nxt = ops[k + 1] if k + 1 < len(ops) and ops[k + 1][0] == "equal" else None
        moved = False
        if nxt is not None:  # try sliding right
            room = min(max_shift, nxt[2] - nxt[1])
            for sft in range(1, room + 1):
                t = sft - 1
                if c2[i1 + t] != c2[i2 + t] or r0[i1 + t] != r0[i2 + t]:
                    break
                if (i1 + sft) in line_start:
                    ops[k] = ["delete", i1 + sft, i2 + sft, j1 + sft, j1 + sft]
                    nxt[1] += sft
                    nxt[3] += sft
                    if prv is not None:
                        prv[2] += sft
                        prv[4] += sft
                    else:
                        ops.insert(k, ["equal", i1, i1 + sft, j1, j1 + sft])
                        k += 1
                    moved = True
                    break
        if not moved and prv is not None:  # try sliding left
            room = min(max_shift, prv[2] - prv[1])
            for sft in range(1, room + 1):
                if c2[i1 - sft] != c2[i2 - sft] or r0[i1 - sft] != r0[i2 - sft]:
                    break
                if (i1 - sft) in line_start:
                    ops[k] = ["delete", i1 - sft, i2 - sft, j1 - sft, j1 - sft]
                    prv[2] -= sft
                    prv[4] -= sft
                    if nxt is not None:
                        nxt[1] -= sft
                        nxt[3] -= sft
                    else:
                        ops.insert(k + 1, ["equal", i2 - sft, i2, j1 - sft, j1])
                    break
        k += 1
    return [tuple(o) for o in ops if o[0] != "equal" or o[2] > o[1]]


# ----------------------------------------------------------------------------- alignment

_SEVERITY = {"reading": 0, "sandhi": 1, "orthographic": 2}
SMALL = 8  # a difference of at most this many aksharas on both sides is a variant "site"


class Aligner:
    """Akshara-level comparison of one witness against the base."""

    def __init__(self, base: dict, wt: dict, wlines: list[str], w: str):
        self.base, self.wt, self.wlines, self.w = base, wt, wlines, w
        self.n = len(base["c2"])
        self.status = ["absent"] * self.n
        self.atoms: list[dict] = []
        self.wonly: list[dict] = []
        self.cnt = collections.Counter()
        self.line_bounds: dict = {}
        for i, (ui, li, k) in enumerate(base["pos"]):
            lo, hi = self.line_bounds.get((ui, li), (i, i))
            self.line_bounds[(ui, li)] = (min(lo, i), i + 1)
        self.line_start = {lo for lo, _hi in self.line_bounds.values()}

    # -- pieces of a non-equal run
    def _base_gone(self, i1: int, i2: int, j: int) -> None:
        """Base aksharas i1..i2 have no counterpart: whole lines stay 'absent'; a partial line
        is an omission (reading)."""
        i = i1
        while i < i2:
            ui, li, _k = self.base["pos"][i]
            lo, hi = self.line_bounds[(ui, li)]
            e = min(i2, hi)
            if i == lo and e == hi:
                self.cnt["baseAksharasInLinesAbsentFromWitness"] += e - i
            else:
                for x in range(i, e):
                    self.status[x] = "reading"
                self.atoms.append({"i1": i, "i2": e, "j1": j, "j2": j, "kind": "reading"})
            i = e

    def _reading(self, i1: int, i2: int, j1: int, j2: int) -> None:
        for x in range(i1, i2):
            self.status[x] = "reading"
        self.atoms.append({"i1": i1, "i2": i2, "j1": j1, "j2": j2, "kind": "reading"})

    def _sim(self, i1: int, i2: int, j1: int, j2: int) -> float:
        a = "".join(self.base["c2"][i1:i2])
        b = "".join(self.wt["c2"][j1:j2])
        return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()

    def feed(self, ops: list[tuple], allow_wonly: bool = True) -> None:
        b, wt = self.base, self.wt
        for tag, i1, i2, j1, j2 in ops:
            nb, nw = i2 - i1, j2 - j1
            if tag == "equal":
                for k in range(nb):
                    i, j = i1 + k, j1 + k
                    if b["r0"][i] == wt["r0"][j]:
                        self.status[i] = "equal"
                        continue
                    kind = "orthographic" if b["c1"][i] == wt["c1"][j] else "sandhi"
                    self.status[i] = kind
                    self.atoms.append({"i1": i, "i2": i + 1, "j1": j, "j2": j + 1, "kind": kind})
                self.cnt["equalAksharas"] += nb
            elif nw == 0:
                self._base_gone(i1, i2, j1)
            elif nb == 0:
                if nw <= SMALL or not allow_wonly:
                    self._reading(i1, i2, j1, j2)
                else:
                    self.wonly.append({"after": i1 - 1, "j1": j1, "j2": j2})
            elif max(nb, nw) <= SMALL or (max(nb, nw) <= 24 and max(nb, nw) <= 3 * min(nb, nw)):
                whole = i1 in self.line_start and (i2 == self.n or i2 in self.line_start)
                if whole and self._sim(i1, i2, j1, j2) < 0.3:
                    # whole base line(s) with nothing in common with the witness text here:
                    # the line is missing and the witness words are an addition to what follows
                    self._base_gone(i1, i2, j1)
                    self.atoms.append({"i1": i2, "i2": i2, "j1": j1, "j2": j2, "kind": "reading"})
                else:
                    self._reading(i1, i2, j1, j2)
            elif nw > nb:  # a few base aksharas against a long witness passage
                head, tail = self._sim(i1, i2, j1, j1 + nb), self._sim(i1, i2, j2 - nb, j2)
                if nb <= SMALL and max(head, tail) >= 0.5 and allow_wonly:
                    if head >= tail:
                        self._reading(i1, i2, j1, j1 + nb)
                        self.wonly.append({"after": i2 - 1, "j1": j1 + nb, "j2": j2})
                    else:
                        self.wonly.append({"after": i1 - 1, "j1": j1, "j2": j2 - nb})
                        self._reading(i1, i2, j2 - nb, j2)
                elif allow_wonly:
                    self._base_gone(i1, i2, j1)
                    self.wonly.append({"after": i2 - 1, "j1": j1, "j2": j2})
                else:
                    self._reading(i1, i2, j1, j2)
            else:  # a long base passage against a few witness aksharas
                head, tail = self._sim(i1, i1 + nw, j1, j2), self._sim(i2 - nw, i2, j1, j2)
                if nw <= SMALL and max(head, tail) >= 0.5:
                    if head >= tail:
                        self._reading(i1, i1 + nw, j1, j2)
                        self._base_gone(i1 + nw, i2, j2)
                    else:
                        self._base_gone(i1, i2 - nw, j1)
                        self._reading(i2 - nw, i2, j1, j2)
                else:
                    self._base_gone(i1, i2, j1)
                    if nw <= SMALL or not allow_wonly:
                        self.atoms.append({"i1": i2, "i2": i2, "j1": j1, "j2": j2, "kind": "reading"})
                    else:
                        self.wonly.append({"after": i2 - 1, "j1": j1, "j2": j2})

    def run(self) -> None:
        b, wt = self.base, self.wt
        sm = difflib.SequenceMatcher(None, b["c2"], wt["c2"], autojunk=False)
        ops = clean_opcodes(sm.get_opcodes())
        ops = slide_deletes(ops, b["c2"], b["r0"], self.line_start)
        self.feed(ops)
        # a witness-only passage may be base text standing at a different place
        self.transposed: list[dict] = []
        keep = []
        for x in self.wonly:
            j1, j2 = x["j1"], x["j2"]
            P = wt["c2"][j1:j2]
            sm2 = difflib.SequenceMatcher(None, b["c2"], P, autojunk=False)
            m = sm2.find_longest_match(0, self.n, 0, len(P))
            x["sameTextAs"] = None
            if len(P) >= SMALL and m.size >= max(6, 0.35 * len(P)):
                start = max(0, m.a - m.b)
                end = min(self.n, start + len(P))
                ui0, li0, _ = b["pos"][min(start + 2, self.n - 1)]
                ui1, li1, _ = b["pos"][max(end - 3, 0)]
                lo = self.line_bounds[(ui0, li0)][0]
                hi = self.line_bounds[(ui1, li1)][1]
                loc = difflib.SequenceMatcher(None, b["c2"][lo:hi], P, autojunk=False)
                matched = sum(t[2] for t in loc.get_matching_blocks())
                if matched >= 0.6 * len(P) and matched >= 0.6 * (hi - lo):
                    x["sameTextAs"] = (lo, hi)
                    if all(st == "absent" for st in self.status[lo:hi]):
                        lops = [(t, a1 + lo, a2 + lo, c1 + j1, c2 + j1) for t, a1, a2, c1, c2 in
                                clean_opcodes(loc.get_opcodes())]
                        self.feed(lops, allow_wonly=False)
                        self.transposed.append({"baseSpan": (lo, hi), "after": x["after"], "j1": j1, "j2": j2})
                        self.cnt["aksharasInTransposedPassages"] += hi - lo
                        continue
            keep.append(x)
            self.cnt["witnessOnlyAksharas"] += j2 - j1
        # two witness-only runs that share a printed witness line are one passage
        merged: list[dict] = []
        for x in keep:
            lines_x = set(wt["line"][x["j1"]:x["j2"]])
            if merged and merged[-1]["lineset"] & lines_x:
                merged[-1]["j2"] = x["j2"]
                merged[-1]["lineset"] |= lines_x
                merged[-1]["pieces"] += 1
            else:
                merged.append({**x, "lineset": lines_x, "pieces": 1})
        self.wonly = merged
        self.cnt["witnessAksharas"] = len(wt["c2"])
        self.cnt["baseAksharasCovered"] = sum(1 for st in self.status if st != "absent")

    def sites(self) -> list[dict]:
        """Merge touching atoms on the same base line into one variant site."""
        b, wt = self.base, self.wt
        atoms = sorted(self.atoms, key=lambda a: (a["i1"], a["j1"], a["i2"]))
        merged: list[dict] = []
        for a in atoms:
            if merged:
                p = merged[-1]
                same_line = True
                if p["i2"] > p["i1"] and a["i2"] > a["i1"]:
                    same_line = b["pos"][p["i2"] - 1][:2] == b["pos"][a["i1"]][:2]
                if a["i1"] == p["i2"] and a["j1"] == p["j2"] and same_line:
                    p["i2"], p["j2"] = a["i2"], a["j2"]
                    if _SEVERITY[a["kind"]] < _SEVERITY[p["kind"]]:
                        p["kind"] = a["kind"]
                    continue
            merged.append(dict(a))
        out = []
        for v in merged:
            base_txt = "".join(b["r0"][v["i1"]:v["i2"]])
            read_txt = "".join(wt["r0"][v["j1"]:v["j2"]])
            if v["i1"] == v["i2"]:  # insertion
                j2 = v["j2"]
                follows = (j2 < len(wt["line"]) and wt["line"][j2 - 1] == wt["line"][j2] and v["i1"] < self.n)
                if follows or v["i1"] == 0:
                    ui, li, k = b["pos"][v["i1"]]
                else:
                    ui, li, k = b["pos"][v["i1"] - 1]
                    k += 1
                out.append({"ui": ui, "li": li, "aksStart": k, "aksEnd": k, "base": "", "reading": read_txt,
                            "kind": v["kind"], "multiLine": False})
                continue
            groups = collections.OrderedDict()
            for i in range(v["i1"], v["i2"]):
                ui, li, k = b["pos"][i]
                groups.setdefault((ui, li), []).append((i, k))
            for gi, ((ui, li), items) in enumerate(groups.items()):
                out.append({"ui": ui, "li": li, "aksStart": items[0][1], "aksEnd": items[-1][1] + 1,
                            "base": "".join(b["r0"][i] for i, _ in items),
                            # a site spanning several lines keeps the whole witness reading on its first line
                            "reading": read_txt if gi == 0 else "", "kind": v["kind"],
                            "multiLine": len(groups) > 1})
        return out


# ----------------------------------------------------------------------------- build


def build(root: str) -> dict:
    report: dict = {"generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    sources = src.load_all(root)
    manifest = json.load(open(os.path.join(root, "sources.json"), encoding="utf-8"))
    man_by_id = {s["id"]: s for s in manifest["sources"]}

    units = parse_base(sources[WITNESS_KEYS["A"]])
    for u in units:
        u["dlines"] = danda_lines(u["printed"])
        u["scan"] = ts.scan_verse([d["text"] for d in u["dlines"]], prose=(u["kind"] != "verse"))
        u["inBase"] = True

    # ---- flat base akshara list in the three comparison forms
    base = {"r0": [], "c1": [], "c2": [], "pos": []}  # pos = (unit index, line index, akshara index in line)
    for ui, u in enumerate(units):
        for li, d in enumerate(u["dlines"]):
            a, b, c = three_forms(d["text"])
            n_scan = sum(len(p["aksharas"]) for p in u["scan"]["lines"][li]["padas"])
            if n_scan != len(a):
                raise SystemExit(f"akshara count mismatch in unit {ui} line {li}: {n_scan} vs {len(a)}")
            base["r0"] += a
            base["c1"] += b
            base["c2"] += c
            base["pos"] += [(ui, li, k) for k in range(len(a))]
    n_base = len(base["r0"])
    report["baseAksharas"] = n_base
    offsets, off = {}, 0
    for ui, u in enumerate(units):
        n = sum(len(p["aksharas"]) for ln in u["scan"]["lines"] for p in ln["padas"])
        offsets[ui] = (off, off + n)
        off += n

    # ---- ids for base units
    counters = collections.Counter()
    for u in units:
        abbr = PART_ABBR[u["part"]]
        letter = {"verse": "v", "prose": "p", "label": "l"}[u["kind"]]
        counters[(abbr, letter)] += 1
        n_id = counters[(abbr, letter)]
        u["id"] = f"{abbr}-{letter}{n_id:03d}" if letter == "v" else f"{abbr}-{letter}{n_id:02d}"

    # ---- align each comparison witness
    status, per_line, flat_variants, align_stats = {}, collections.defaultdict(list), [], {}
    extras_by_unit = collections.defaultdict(list)
    wo_out, transposed_out = [], []
    for w in ("B", "C", "D"):
        wl = sources[WITNESS_KEYS[w]]
        wt = witness_tokens(wl)
        al = Aligner(base, wt, wl, w)
        al.run()
        status[w] = al.status
        align_stats[w] = dict(al.cnt)
        for sv in al.sites():
            rec = {"witness": w, "kind": sv["kind"], "aksStart": sv["aksStart"], "aksEnd": sv["aksEnd"],
                   "base": sv["base"], "reading": sv["reading"], "multiLine": sv["multiLine"]}
            per_line[(sv["ui"], sv["li"])].append(rec)
            flat_variants.append({"unitId": units[sv["ui"]]["id"], "lineId": f"{units[sv['ui']]['id']}.{sv['li'] + 1}",
                                  **rec})
        for t in al.transposed:
            lo, hi = t["baseSpan"]
            uis = sorted({base["pos"][i][0] for i in range(lo, hi)})
            anchor = units[base["pos"][min(max(t["after"], 0), n_base - 1)][0]]["id"]
            lns = sorted(set(wt["line"][t["j1"]:t["j2"]]))
            for ui in uis:
                units[ui].setdefault("otherPositions", []).append({"witness": w, "afterUnit": anchor})
            transposed_out.append({"witness": w, "units": [units[ui]["id"] for ui in uis], "standsAfterUnit": anchor,
                                   "witnessLines": [wl[i] for i in lns]})
        for xi, x in enumerate(al.wonly):
            anchor_i = min(max(x["after"], 0), n_base - 1)
            ui = base["pos"][anchor_i][0]
            lns = sorted(set(wt["line"][x["j1"]:x["j2"]]))
            printed = [re.sub(r"^[\[(*\s]+|[\])*\s]+$", "", wl[i]) for i in lns]
            dl = danda_lines(printed)
            trial = ts.scan_verse([d["text"] for d in dl])
            is_verse = (trial["metre"] != "unknown" and not trial["metre"].endswith(("unidentified", "mixed"))
                        and not [n_ for n_ in trial["metreNotes"] if "OM" not in n_])
            scan = trial if is_verse else ts.scan_verse([d["text"] for d in dl], prose=True)
            same = None
            if x.get("sameTextAs"):
                lo, hi = x["sameTextAs"]
                same = sorted({units[base["pos"][i][0]]["id"] for i in range(lo, hi)})
            xu = {
                "id": f"x{w}-{xi + 1:02d}", "part": units[ui]["part"], "kind": "verse" if is_verse else "prose",
                "printed": printed, "dlines": dl, "scan": scan, "inBase": False, "attestedIn": [w],
                "afterUnit": units[ui]["id"], "alignedAksharas": x["j2"] - x["j1"],
                "note": "passage found only in witness " + w + " at this position; the whole printed line(s) of "
                        "that witness are given, so a few aksharas shared with the neighbouring base text may be "
                        "repeated here" + ("; the same wording also stands in the base as " + ",".join(same)
                                           if same else ""),
            }
            extras_by_unit[ui].append(xu)
            wo_out.append({"id": xu["id"], "witness": w, "afterUnit": xu["afterUnit"],
                           "aksharas": sum(len(p_["aksharas"]) for l_ in scan["lines"] for p_ in l_["padas"]),
                           "lines": printed, "sameTextAsBaseUnits": same, "alignedPieces": x.get("pieces", 1)})
    report["alignment"] = align_stats

    # ---- unit attestation
    for ui, u in enumerate(units):
        att = ["A"]
        for w in ("B", "C", "D"):
            seg = status[w][offsets[ui][0]:offsets[ui][1]]
            if seg and sum(1 for st in seg if st != "absent") >= 0.5 * len(seg):
                att.append(w)
        u["attestedIn"] = att

    # ---- stotranidhi's own bracketed alternates -> variant on the matching base line
    b_inline_unplaced = []
    for alt in src.B_NOTES["inlineAlternates"]:
        _r, _c1, lc2 = three_forms(alt["line"])
        _r2, _c12, ac2 = three_forms(alt["alternate"])
        hit = None
        for i in range(0, n_base - len(lc2) + 1):
            if base["c2"][i:i + len(lc2)] == lc2:
                hit = i
                break
        if hit is None or len(ac2) > len(lc2):
            b_inline_unplaced.append(alt)
            continue
        i1, i2 = hit + len(lc2) - len(ac2), hit + len(lc2)
        ui, li, k1 = base["pos"][i1]
        rec = {"witness": "B-inline", "kind": "reading", "aksStart": k1, "aksEnd": k1 + len(ac2),
               "base": "".join(base["r0"][i1:i2]), "reading": "".join(_r2), "multiLine": False}
        per_line[(ui, li)].append(rec)
        flat_variants.append({"unitId": units[ui]["id"], "lineId": f"{units[ui]['id']}.{li + 1}", **rec})

    ordered = []
    for ui, u in enumerate(units):
        u["_ui"] = ui
        ordered.append(u)
        ordered.extend(extras_by_unit.get(ui, []))

    # ---- sections: consecutive units of the same part + kind
    sections = []
    gi = 0
    for u in ordered:
        key = (u["part"], u["kind"])
        if not sections or sections[-1]["_key"] != key:
            sections.append({"_key": key, "part": u["part"], "kind": u["kind"], "verses": []})
        lines_out = []
        for li, (d, sl) in enumerate(zip(u["dlines"], u["scan"]["lines"])):
            padas = []
            flat = []
            for p in sl["padas"]:
                aks = []
                for a in p["aksharas"]:
                    rec = {"gi": gi, "text": a["text"], "onset": a["onset"], "vowel": a["vowel"],
                           "vowelLength": a["vowelLength"], "mark": a["mark"], "coda": a["coda"],
                           "followCons": a["followCons"], "weight": a["weight"], "weightReason": a["weightReason"],
                           "isPadaFinal": a["isPadaFinal"], "isLineFinal": a["isLineFinal"],
                           "wordIndex": a["wordIndex"], "isWordFinal": a["isWordFinal"]}
                    if a.get("extraMetrical"):
                        rec["extraMetrical"] = True
                    aks.append(rec)
                    flat.append(rec)
                    gi += 1
                padas.append({"pattern": p["pattern"], "form": p.get("form"), "aksharas": aks})
            vs = []
            if u["inBase"]:
                recs_all = list(per_line.get((u["_ui"], li), []))
                for wi, alt in d.get("inline", []):
                    idx = [k for k, a in enumerate(flat) if a["wordIndex"] == wi]
                    if idx:
                        rec = {"witness": "A-inline", "kind": "reading", "aksStart": idx[0], "aksEnd": idx[-1] + 1,
                               "base": "".join(flat[k]["text"] for k in idx),
                               "reading": ts.clean_line(alt).replace(" ", ""), "multiLine": False}
                        recs_all.append(rec)
                        flat_variants.append({"unitId": u["id"], "lineId": f"{u['id']}.{li + 1}", **rec})
                grouped = collections.OrderedDict()
                for rec in sorted(recs_all, key=lambda r: (r["aksStart"], r["aksEnd"])):
                    grouped.setdefault((rec["aksStart"], rec["aksEnd"]), []).append(rec)
                o0 = offsets[u["_ui"]][0] + sum(
                    sum(len(p["aksharas"]) for p in x["padas"]) for x in u["scan"]["lines"][:li])
                for (k1, k2), recs in grouped.items():
                    agree, absent = [], []
                    span = list(range(o0 + k1, o0 + k2)) if k2 > k1 else [min(o0 + k1, n_base - 1)]
                    for w in ("B", "C", "D"):
                        if any(r["witness"] == w for r in recs):
                            continue
                        seg = [status[w][i] for i in span]
                        if all(st == "equal" for st in seg):
                            agree.append(w)
                        elif all(st == "absent" for st in seg):
                            absent.append(w)
                    kind = min((r["kind"] for r in recs), key=lambda kk: _SEVERITY[kk])
                    vs.append({"aksStart": k1, "aksEnd": k2, "base": recs[0]["base"], "kind": kind,
                               "readings": [{"witness": r["witness"], "text": r["reading"], "kind": r["kind"]}
                                            for r in recs],
                               "agreeWithBase": agree, "passageAbsentIn": absent})
            lines_out.append({
                "id": f"{u['id']}.{li + 1}", "text": d["text"], "printed": d["printed"],
                "norm": ct.normalise_devanagari(d["text"]),
                "normOm": ct.normalise_devanagari(d["text"].replace(OM, "ओम्")),
                "words": sl["words"], "pattern": sl["pattern"],
                "aksharaCount": len(flat), "padas": padas, "variants": vs,
            })
        v = {"id": u["id"], "kind": u["kind"], "metre": u["scan"]["metre"], "metreClass": u["scan"]["metreClass"],
             "metreNotes": u["scan"]["metreNotes"], "syllableCount": u["scan"]["syllableCount"],
             "inBase": u["inBase"], "attestedIn": u["attestedIn"], "lines": lines_out}
        for k in ("labelType", "proseType", "sourceNumber", "afterUnit", "note", "otherPositions"):
            if u.get(k) is not None:
                v[k] = u[k]
        sections[-1]["verses"].append(v)
    for si, s in enumerate(sections):
        s["id"] = f"s{si + 1:02d}-{PART_ABBR[s['part']]}-{s['kind']}"
        ids = [v["id"] for v in s["verses"]]
        if s["kind"] == "label":
            s["name"] = PART_NAME[s["part"]] + ": label (" + ", ".join(
                sorted({v.get("labelType", "label") for v in s["verses"]})) + ")"
        elif s["kind"] == "prose":
            s["name"] = PART_NAME[s["part"]] + ": prose " + (ids[0] if len(ids) == 1 else f"{ids[0]}..{ids[-1]}")
        else:
            s["name"] = PART_NAME[s["part"]] + ": verses " + (ids[0] if len(ids) == 1 else f"{ids[0]}..{ids[-1]}")
    sections = [{"id": s["id"], "name": s["name"], "part": s["part"], "kind": s["kind"], "verses": s["verses"]}
                for s in sections]

    # ---- counts
    all_units = [v for s in sections for v in s["verses"]]
    base_units = [v for v in all_units if v["inBase"]]
    kinds = collections.Counter(v["kind"] for v in base_units)
    metres = collections.Counter(v["metre"] for v in base_units if v["kind"] == "verse")
    aks_by_kind = collections.Counter()
    for v in all_units:
        aks_by_kind[("base-" if v["inBase"] else "witnessOnly-") + v["kind"]] += sum(l["aksharaCount"] for l in v["lines"])
    weights, reasons, forms = collections.Counter(), collections.Counter(), collections.Counter()
    for v in base_units:
        for l in v["lines"]:
            for p in l["padas"]:
                if v["metre"] == "anushtubh":
                    forms[p["form"]] += 1
                for a in p["aksharas"]:
                    weights[a["weight"]] += 1
                    reasons[a["weightReason"]] += 1
    vkind = collections.Counter((fv["witness"], fv["kind"]) for fv in flat_variants)
    sites = collections.Counter()
    for v in base_units:
        for l in v["lines"]:
            for x in l["variants"]:
                sites[x["kind"]] += 1
    irregular = [{"id": v["id"], "metre": v["metre"], "notes": v["metreNotes"]}
                 for v in base_units if v["kind"] == "verse" and v["metreNotes"]]
    nama = [v for v in base_units if v["id"].startswith("nama-v")]
    parts = collections.OrderedDict()
    for v in base_units:
        pr = v["id"].split("-")[0]
        parts.setdefault(pr, collections.Counter())[v["kind"]] += 1
        parts[pr]["aksharas"] += sum(l["aksharaCount"] for l in v["lines"])
    report.update({
        "sections": len(sections),
        "unitsInBase": dict(kinds),
        "unitsWitnessOnly": len(all_units) - len(base_units),
        "verseCountBase": kinds["verse"],
        "linesInBase": sum(len(v["lines"]) for v in base_units),
        "aksharasTotalInFile": gi,
        "aksharasByKind": dict(aks_by_kind),
        "perPart": {k: dict(c) for k, c in parts.items()},
        "metresBaseVerses": dict(metres.most_common()),
        "anushtubhPadaForms": dict(forms.most_common()),
        "weightsBase": dict(weights),
        "weightReasonsBase": dict(reasons.most_common()),
        "namaVerses": len(nama),
        "namaVersesWith32Syllables": sum(1 for v in nama if v["syllableCount"] == 32),
        "namaVersesNot32": [{"id": v["id"], "syllables": v["syllableCount"]} for v in nama if v["syllableCount"] != 32],
        "variantRecordsByWitnessAndKind": {f"{w}:{k}": n for (w, k), n in sorted(vkind.items())},
        "variantSitesByKind": dict(sites),
        "witnessOnlyPassages": len(wo_out),
        "transposedPassages": len(transposed_out),
        "versesWithMetreNotes": len(irregular),
        "baseUnitsAttestedIn": {w: sum(1 for v in base_units if w in v["attestedIn"]) for w in "ABCD"},
        "baseVersesAttestedIn": {w: sum(1 for v in base_units if v["kind"] == "verse" and w in v["attestedIn"])
                                 for w in "ABCD"},
        "stotranidhiInlineAlternates": src.B_NOTES["inlineAlternates"],
        "stotranidhiInlineAlternatesUnplaced": b_inline_unplaced,
        "stotranidhiSelfFlaggedAdditionalLines": src.B_NOTES["adhikaLines"],
    })

    ref = {
        "meta": {
            "title": "Vishnu Sahasranama stotra -- traditional recitation superset (reference for alignment)",
            "status": "PROTOTYPE research reference. Not an official or definitive text. Base wording = witness A "
                      "unchanged; disagreements of the other witnesses are listed per line under variants.",
            "generatedBy": "research/pronunciation-ai/scripts/msv/text_build_reference.py",
            "generatedAt": report["generatedAt"],
            "baseWitness": "A",
            "counts": {"sections": len(sections), "units": len(all_units), "unitsInBase": len(base_units),
                       "verses": kinds["verse"], "aksharas": gi, "aksharasInBase": n_base},
        },
        "witnesses": [
            {"key": k, "id": wid, "role": man_by_id[wid]["role"], "url": man_by_id[wid]["page"],
             "statedTerms": man_by_id[wid]["statedTerms"]}
            for k, wid in WITNESS_KEYS.items()
        ],
        "sections": sections,
    }
    return {"ref": ref, "report": report, "flat_variants": flat_variants, "witness_only": wo_out,
            "transposed": transposed_out, "irregular": irregular}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    res = build(a.root)
    ref, report = res["ref"], res["report"]

    with open(os.path.join(a.root, "reference.json"), "w", encoding="utf-8") as fh:
        json.dump(ref, fh, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(a.root, "reference.txt"), "w", encoding="utf-8") as fh, \
            open(os.path.join(a.root, "reference_lines.tsv"), "w", encoding="utf-8") as tsv:
        fh.write("# " + ref["meta"]["title"] + "\n# " + ref["meta"]["status"] + "\n")
        tsv.write("lineId\tkind\tmetre\tinBase\taksharas\tnorm\tnormOm\n")
        for s in ref["sections"]:
            fh.write(f"\n## {s['id']}  [{s['kind']}]  {s['name']}\n")
            for v in s["verses"]:
                tag = "" if v["inBase"] else "  (witness-only: " + ",".join(v["attestedIn"]) + ")"
                fh.write(f"{v['id']}\t{v['metre']}{tag}\n")
                for l in v["lines"]:
                    fh.write(f"\t{l['text']}\n")
                    tsv.write(f"{l['id']}\t{v['kind']}\t{v['metre']}\t{int(v['inBase'])}\t{l['aksharaCount']}"
                              f"\t{l['norm']}\t{l['normOm']}\n")
    with open(os.path.join(a.root, "variants.json"), "w", encoding="utf-8") as fh:
        json.dump({"variants": res["flat_variants"], "witnessOnly": res["witness_only"],
                   "transposed": res["transposed"], "irregularVerses": res["irregular"], "summary": report},
                  fh, ensure_ascii=False, indent=1)
    with open(os.path.join(a.root, "build_report.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=1)
    print(json.dumps(report, ensure_ascii=False, indent=1))
    print("wrote reference.json, reference.txt, reference_lines.tsv, variants.json, build_report.json in", a.root)


if __name__ == "__main__":
    main()
