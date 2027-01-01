"""hr_segment.py -- cut freely licensed HUMAN recordings into the app's `full` and per-line clips.

Inputs are long source tracks, kept outside the repo in ~/SlokaSteps/ml/licensed-audio/downloads. Only
commercially usable licences are used: Public Domain Mark, CC0 or a public-domain dedication. NC and ND
files are never cut.

How a source region becomes clips:
  1. The local Su-srota ASR gives greedy CTC tokens, each with its spike time. Several tracks have
     background music, so pause detection alone cannot find the phrases. The ASR is evaluation only:
     its text is never shipped, and it only says where each line is.
  2. Every occurrence of every app line is found by semi-global edit distance over the character
     stream (normalised distance <= MAX_DIST).
  3. `full` is the best in-order chain of directly adjacent line occurrences, which is one fluent
     take. When such a chain exists, the line clips come from that same take. Otherwise each line uses
     its best occurrence, with ties going to the later take, and `full` is the lines joined by a gap.
  4. Cut points are the lowest-energy moment between a line's last token and the next token.

The clips are original human audio, only trimmed, faded and level-matched. Each region writes
plan.json under OUT/<sloka>/<reciter>/ with every phrase transcript and distance, so that a person can
audit the choice by ear.

  VG_SHARED=1 sh vg_env.sh python hr_segment.py [--only sloka ...]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np
import soundfile as sf

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import vg_measure as VM  # noqa: E402  (ASR loader + scansion text)

LA = os.path.expanduser("~/SlokaSteps/ml/licensed-audio")
DL = os.path.join(LA, "downloads")
OUT = os.path.join(LA, "segmented")
KOTA = os.path.join(DL, "09-slokas-std-9")
ATMA = os.path.join(DL, "commons-guru-stotram-atmananda", "Sanskrit_Chanting_Guru_Stotram.ogg")
DHARMA = os.path.join(DL, "shloka_vakra_tuNDa_mahaakaaya", "vakratuNDa.mp3")

RECITERS = {
    "kota-mahesh": {
        "name": "Acharya Kota Mahesh (Vedavaani Satsang)",
        "license": "Public Domain Mark 1.0",
        "sourceUrl": "https://archive.org/details/09-slokas-std-9",
    },
    "swami-atmananda": {
        "name": "Swami Atmananda",
        "license": "CC0 1.0 (as tagged on Wikimedia Commons)",
        "sourceUrl": "https://commons.wikimedia.org/wiki/File:Sanskrit_Chanting_Guru_Stotram.ogg",
    },
    "dharmaclass": {
        "name": "dharmaclass.blogspot.com",
        "license": "Public domain (Creative Commons public-domain dedication)",
        "sourceUrl": "https://archive.org/details/shloka_vakra_tuNDa_mahaakaaya",
    },
}

# sloka, reciter, file, region start/end (s), lines to cut (1-based; None = all app lines)
REGIONS = [
    ("saraswati-namastubhyam", "kota-mahesh", f"{KOTA}/01-SLOKAS-Std-1.mp3", 350, 432, None),
    ("guru-brahma", "kota-mahesh", f"{KOTA}/01-SLOKAS-Std-1.mp3", 52, 126, None),
    ("guru-brahma", "swami-atmananda", ATMA, 28, 66, None),
    ("shuklambaradharam", "kota-mahesh", f"{KOTA}/03-SLOKAS-Std-3.mp3", 412, 478, None),
    ("lokah-samastah-sukhino-bhavantu", "kota-mahesh", f"{KOTA}/03-SLOKAS-Std-3.mp3", 100, 215, None),
    ("asato-ma", "kota-mahesh", f"{KOTA}/03-SLOKAS-Std-3.mp3", 268, 334, None),
    ("sarve-bhavantu", "kota-mahesh", f"{KOTA}/03-SLOKAS-Std-3.mp3", 205, 282, None),
    # Kota's second line is "karamule sthita gauri"; the app's text is "karamule tu govindah".
    ("karagre-vasate", "kota-mahesh", f"{KOTA}/03-SLOKAS-Std-3.mp3", 315, 372, [1]),
    ("shubham-karoti", "kota-mahesh", f"{KOTA}/04-SLOKAS-Std-4.mp3", 84, 122, None),
    ("tvameva-mata", "swami-atmananda", ATMA, 248, 296, None),
    ("vakratunda-mahakaya", "dharmaclass", DHARMA, 0, 104, None),
]

MAX_DIST = 0.30
CHAIN_MAX = 0.25   # mean distance of a single-take chain (holes count 0.3)
HOLE_MAX = 0.55    # relaxed distance for a line searched only between its neighbours
# (sloka, line) -> (sloka, line) of the same reciter with the identical text, used when a teaching
# track skips a closing line. Sarve Bhavantu's OM shanti is the one Kota Mahesh sings after Asato Ma.
BORROW = {("sarve-bhavantu", 5): ("asato-ma", 4)}
TARGET_RMS_DBFS = -20.0
OM = "ॐ"


def norm(s: str) -> str:
    s = s.replace(OM, "")
    return "".join(ch for ch in s if ch.isalpha() or ("\u0900" <= ch <= "\u097f" and ch not in "।॥"))


def lev(a: str, b: str) -> int:
    if not a:
        return len(b)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def dist(ref: str, hyp: str) -> float:
    r, h = norm(ref), norm(hyp)
    return lev(r, h) / max(1, len(r))


def read_audio(path: str) -> tuple[np.ndarray, int]:
    if path.lower().endswith((".ogg", ".oga", ".wav", ".flac")):
        x, sr = sf.read(path, dtype="float32")
    else:
        with tempfile.TemporaryDirectory() as td:
            w = os.path.join(td, "a.wav")
            subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@44100", path, w], check=True)
            x, sr = sf.read(w, dtype="float32")
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x.astype(np.float32), sr


def timed_tokens(asr, x16: np.ndarray, win_s: float = 8.0, hop_s: float = 4.0) -> list[tuple[float, str]]:
    """Greedy CTC tokens with the time of their spike frame. Overlapping windows; each window
    keeps only the tokens of its central part, so the stream is continuous and has no duplicates."""
    G, model, info = asr.G, asr.model, asr.info
    tk = model.tokenizer.tokenizers_dict[G.LANG] if info["tokenizer_kind"] == "aggregate" else model.tokenizer.tokenizer
    cols = G.sa_columns(info)
    dur = len(x16) / 16000
    out: list[tuple[float, str]] = []
    t0 = 0.0
    while t0 < dur:
        seg = x16[int(t0 * 16000):int((t0 + win_s) * 16000)]
        if len(seg) < 3200:
            break
        lp = asr.lp(model, seg)[:, cols]
        ids = lp.argmax(axis=1)
        fdur = (len(seg) / 16000) / len(ids)
        keep_lo = t0 + (0 if t0 == 0 else (win_s - hop_s) / 2)
        keep_hi = t0 + win_s - ((win_s - hop_s) / 2 if t0 + win_s < dur else -1)
        prev = -1
        for f, raw in enumerate(ids):
            i = int(raw)
            if i != prev and i != 0:
                t = t0 + f * fdur
                if keep_lo <= t < keep_hi:
                    out.append((t, tk.ids_to_tokens([i - 1])[0]))
            prev = i
        t0 += hop_s
    return out


def char_stream(tokens: list[tuple[float, str]]) -> tuple[str, list[float]]:
    chars, times = [], []
    for t, tok in tokens:
        for ch in norm(tok.replace("▁", "")):
            chars.append(ch); times.append(t)
    return "".join(chars), times


def occurrences(p: str, t: str, thr: float) -> list[tuple[int, int, float]]:
    """All semi-global matches of p in t with normalised edit distance <= thr: (start, end_excl, d)."""
    m, n = len(p), len(t)
    D = np.zeros((m + 1, n + 1)); S = np.tile(np.arange(n + 1), (m + 1, 1))
    D[:, 0] = np.arange(m + 1); S[:, 0] = 0
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            sub = D[i - 1, j - 1] + (p[i - 1] != t[j - 1])
            dele = D[i - 1, j] + 1
            ins = D[i, j - 1] + 1
            best = min(sub, dele, ins)
            D[i, j] = best
            S[i, j] = S[i - 1, j - 1] if best == sub else (S[i - 1, j] if best == dele else S[i, j - 1])
    row = D[m] / max(1, m)
    res = []
    w = max(3, m // 2)
    for j in range(1, n + 1):
        if row[j] <= thr and row[j] == row[max(1, j - w):min(n + 1, j + w + 1)].min():
            if res and j - res[-1][1] < w:
                continue
            res.append((int(S[m, j]), j, round(float(row[j]), 3)))
    return res


def low_energy_point(x: np.ndarray, sr: int, a: float, b: float) -> float:
    a, b = max(0.0, a), min(len(x) / sr, b)
    if b - a < 0.06:
        return (a + b) / 2
    seg = x[int(a * sr):int(b * sr)]
    hop = int(0.01 * sr)
    e = np.array([np.mean(seg[i:i + 3 * hop] ** 2) for i in range(0, max(1, len(seg) - 3 * hop), hop)])
    if len(e) == 0:
        return (a + b) / 2
    k = np.convolve(e, np.ones(5) / 5, mode="same")
    return a + (int(np.argmin(k)) + 1.5) * 0.01


def level(seg: np.ndarray) -> np.ndarray:
    rms = float(np.sqrt(np.mean(seg ** 2)) + 1e-9)
    g = 10 ** (TARGET_RMS_DBFS / 20) / rms
    peak = float(np.max(np.abs(seg)) * g)
    if peak > 0.95:
        g *= 0.95 / peak
    return seg * g


def clip(x: np.ndarray, sr: int, s: float, e: float) -> np.ndarray:
    seg = x[int(s * sr):int(e * sr)].copy()
    fi, fo = int(0.02 * sr), int(0.12 * sr)
    seg[:fi] *= np.linspace(0, 1, fi); seg[-fo:] *= np.linspace(1, 0, fo)
    return level(seg)


def run_region(asr, sloka: dict, reciter: str, path: str, r0: float, r1: float, only: list[int] | None) -> dict:
    from scipy.signal import resample_poly
    x, sr = read_audio(path)
    region = x[int(r0 * sr):int(r1 * sr)]
    g = int(np.gcd(sr, 16000))
    x16 = resample_poly(region, 16000 // g, sr // g).astype(np.float32)
    toks = timed_tokens(asr, x16)
    stream, times = char_stream(toks)
    dur = len(region) / sr
    lines = sloka["lines"]
    want = only or list(range(1, len(lines) + 1))
    occ: dict[int, list[dict]] = {}
    for li in want:
        occ[li] = [{"s": a, "e": b, "dist": d, "t0": times[a], "t1": times[b - 1]}
                   for a, b, d in occurrences(norm(lines[li - 1]), stream, MAX_DIST)]

    def bounds(o: dict) -> tuple[float, float]:
        prev_t = times[o["s"] - 1] if o["s"] > 0 else 0.0
        next_t = times[o["e"]] if o["e"] < len(times) else dur
        s = low_energy_point(region, sr, max(prev_t + 0.15, o["t0"] - 0.6), o["t0"] - 0.03)
        if o.get("inferred"):
            # the ASR missed part of this line, so its last spike says little: cut just before the next one
            e = low_energy_point(region, sr, max(o["t1"] + 0.25, next_t - 1.2), next_t - 0.12)
        else:
            # chanted lines hold their last syllable; a CTC spike marks only its onset
            e = low_energy_point(region, sr, o["t1"] + 0.35, min(next_t - 0.12, o["t1"] + 2.6))
        return s, e

    chosen = {li: min(os_, key=lambda o: (o["dist"], -o["s"])) for li, os_ in occ.items() if os_}
    n = len(want)
    best_chain = None
    if n > 1 and only is None:
        L = {li: len(norm(lines[li - 1])) for li in want}

        def extend(chain, holes):
            k = len(chain)
            if k == n:
                yield chain, holes; return
            found = [i for i, c in enumerate(chain) if c is not None]
            if found:
                last_i = found[-1]; last = chain[last_i]
                skipped = range(last_i + 1, k)
                maxc = 6 + sum(1.6 * L[want[g]] for g in skipped)
                maxt = 4.0 + 8.0 * len(skipped)
                for o in occ[want[k]]:
                    # the next line follows directly (a char or two of overlap allowed)
                    if -4 <= o["s"] - last["e"] <= maxc and o["t0"] - last["t1"] < maxt:
                        yield from extend(chain + [o], holes)
            if holes < 2:
                yield from extend(chain + [None], holes + 1)

        for start in range(min(2, n)):
            for o1 in occ[want[start]]:
                for ch, holes in extend([None] * start + [o1], start):
                    if sum(c is not None for c in ch) * 2 < n:
                        continue
                    sc = (sum(c["dist"] for c in ch if c) + 0.3 * holes) / n
                    first = next(c for c in ch if c)
                    if best_chain is None or sc < best_chain[0] - 1e-9 or (abs(sc - best_chain[0]) < 1e-9 and first["s"] > next(c for c in best_chain[1] if c)["s"]):
                        best_chain = (sc, ch)
    use_chain = best_chain is not None and best_chain[0] <= CHAIN_MAX
    if use_chain:
        ch = list(best_chain[1])
        # fill holes: the line must lie between its found neighbours; search there with a relaxed
        # threshold (the ASR drops some syllables, and it never writes OM), else infer the span
        for k, c in enumerate(ch):
            if c is not None:
                continue
            li = want[k]
            prev = next((ch[j] for j in range(k - 1, -1, -1) if ch[j]), None)
            nxt = next((ch[j] for j in range(k + 1, n) if ch[j]), None)
            lo = prev["e"] if prev else max(0, nxt["s"] - int(2.5 * L[li]) - 6)
            hi = nxt["s"] if nxt else min(len(stream), prev["e"] + int(2.5 * L[li]) + 6)
            if not prev:  # never reach back into an earlier repetition of a later line
                earlier = [o["e"] for lj in want for o in occ[lj] if o["e"] <= nxt["s"] and o is not nxt]
                lo = max([lo] + earlier)
            rel = occurrences(norm(lines[li - 1]), stream[lo:hi], HOLE_MAX) if hi > lo else []
            if rel:
                a, b, d = min(rel, key=lambda r: r[2])
                a, b = a + lo, b + lo
            elif hi > lo and (prev and nxt or (nxt and hi - lo <= 2.5 * L[li] + 6)):
                a, b, d = lo, hi, None  # what the ASR heard between the neighbours is this line
            else:
                continue
            if prev and nxt:  # a middle line spans everything between its neighbours
                a, b = prev["e"], nxt["s"]
            if b <= a:
                continue
            ch[k] = {"s": a, "e": b, "dist": d, "t0": times[a], "t1": times[b - 1], "inferred": True}
        borrowed = [want[k] for k, c in enumerate(ch) if c is None and k == n - 1 and (sloka["id"], want[k]) in BORROW]
        if all(c is not None or want[k] in borrowed for k, c in enumerate(ch)):
            ch = [c for c in ch if c is not None]
            best_chain = (best_chain[0], ch)
            for li, c in zip(want, ch):
                chosen[li] = c
        else:
            use_chain = False
    else:
        borrowed = []

    od = os.path.join(OUT, sloka["id"], reciter)
    os.makedirs(od, exist_ok=True)
    for f in os.listdir(od):
        os.remove(os.path.join(od, f))
    seg_ids = {li: ("verse-%d" % li if sloka["id"] == "shivashtakam" else "line-%d" % li) for li in want}
    files, cuts = {}, {}
    for li in want:
        c = chosen.get(li)
        if not c:
            continue
        s, e = bounds(c)
        cuts[seg_ids[li]] = [round(s + r0, 2), round(e + r0, 2)]
        f = os.path.join(od, f"{seg_ids[li]}.wav"); sf.write(f, clip(region, sr, s, e), sr); files[seg_ids[li]] = f
    full_from = None
    if only is None:
        if len(want) == 1 and seg_ids[1] in files:
            full_from = "single-line"
        elif use_chain:
            s, _ = bounds(best_chain[1][0]); _, e = bounds(best_chain[1][-1])
            cuts["full"] = [round(s + r0, 2), round(e + r0, 2)]
            full = clip(region, sr, s, e); full_from = "single-take"
            for li in borrowed:
                src_sloka, src_line = BORROW[(sloka["id"], li)]
                bf = os.path.join(OUT, src_sloka, reciter, f"line-{src_line}.wav")
                b, bsr = sf.read(bf, dtype="float32")
                assert bsr == sr
                sf.write(os.path.join(od, f"{seg_ids[li]}.wav"), b, sr); files[seg_ids[li]] = os.path.join(od, f"{seg_ids[li]}.wav")
                cuts[seg_ids[li]] = f"borrowed from {src_sloka} line-{src_line}"
                full = np.concatenate([full, np.zeros(int(0.6 * sr), dtype=np.float32), b])
                full_from = "single-take + borrowed " + seg_ids[li]
            sf.write(os.path.join(od, "full.wav"), full, sr)
        elif all(seg_ids[li] in files for li in want):
            gap = np.zeros(int(0.55 * sr), dtype=np.float32)
            parts = []
            for li in want:
                parts += [sf.read(files[seg_ids[li]], dtype="float32")[0], gap]
            sf.write(os.path.join(od, "full.wav"), np.concatenate(parts[:-1]), sr); full_from = "joined-lines"
        if full_from == "single-line":
            sf.write(os.path.join(od, "full.wav"), sf.read(files[seg_ids[1]], dtype="float32")[0], sr)
        if full_from:
            files["full"] = os.path.join(od, "full.wav")
    plan = {"sloka": sloka["id"], "reciter": reciter, "source": path, "region": [r0, r1],
            "asr_stream": "".join(tok for _, tok in toks).replace("▁", " "),
            "occurrences": {str(li): [{**o, "t0": round(o["t0"] + r0, 2), "t1": round(o["t1"] + r0, 2)} for o in v] for li, v in occ.items()},
            "chosen": {str(li): ({"dist": c["dist"], "t0": round(c["t0"] + r0, 2), "t1": round(c["t1"] + r0, 2), "inferred": c.get("inferred", False)} if (c := chosen.get(li)) else None) for li in want},
            "cuts": cuts, "full_from": full_from,
            "full_chain_dist": round(best_chain[0], 3) if best_chain else None,
            "files": {k: os.path.relpath(v, OUT) for k, v in files.items()}}
    json.dump(plan, open(os.path.join(od, "plan.json"), "w"), ensure_ascii=False, indent=1)
    return plan


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    asr = VM.Asr()
    for sid, rec, path, r0, r1, only in REGIONS:
        if a.only and sid not in a.only:
            continue
        plan = run_region(asr, VM.load_sloka(sid), rec, path, r0, r1, only)
        ch = {k: (v["dist"] if v else None) for k, v in plan["chosen"].items()}
        print(f"{sid:34s} {rec:16s} lines={ch} full={plan['full_from']} chain={plan['full_chain_dist']}", flush=True)


if __name__ == "__main__":
    main()
