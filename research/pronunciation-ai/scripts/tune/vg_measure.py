"""vg_measure.py -- script measurements of rendered sloka clips (no listening involved).
Study: research/pronunciation-ai/24-vagdhenu-on-mac-feasibility.md

    VG_SHARED=1 sh vg_env.sh python vg_measure.py --render-log <.../render_log.json> [...] \
        --extra <wav>:<sloka-id>:<label> --out <measure.json>
    VG_SHARED=1 sh vg_env.sh python vg_measure.py --selftest       # checks the pitch-level metric on synthetic tones

Runs in the shared ml/.venv (read-only use: parselmouth, torchaudio MMS_FA, NeMo). Writes one JSON.

What is measured per clip (every number in the report comes from this file's output):
  basic      duration, peak, RMS
  pauses     silent runs (frame RMS more than 35 dB under the clip's 95th-percentile level) >= 0.25 s,
             and whether each expected boundary (pada end / half-verse end / danda) has one
  rate       aksharas per second, with and without pauses
  f0         Praat autocorrelation pitch (parselmouth), 10 ms step, 60-450 Hz: median, 5th-95th
             percentile range in semitones, voiced share
  levels     "is there a measurable tune": pitch levels = peaks of the clip's F0 histogram that are
             >= 1.5x as dense as an even spread over the clip's own range, >= 0.8 semitone apart and
             hold >= 5 % of voiced frames; share of voiced frames within 50 cents of a level (next to
             what an even spread would give); share of voiced frames that are held (0.5-semitone band
             for >= 150 ms) AND within 50 cents of a level. --selftest shows what known signals score.
  contour    correlation of the time-normalised F0 contour between the pieces of the clip
  alignment  torchaudio MMS_FA forced alignment of the known text -> per-akshara onset, inter-onset
             duration, median F0; guru/laghu duration ratio; alignment score of every inherent-a vowel;
             where each pause falls (pada end / inside a pada); correlation of the per-akshara F0
             sequences between padas (is the same pitch pattern repeated at the same metrical positions)
             (MMS_FA weights are CC-BY-NC 4.0: local measurement only; never downloaded here)
  asr        Su-srota Sanskrit ASR greedy transcript -> character and akshara error against the app
             text (asr-only evidence; the ASR and the Vagdhenu voice share an author and related data,
             which may flatter Vagdhenu clips; weights carry no licence: local measurement only)

None of these numbers is a pronunciation score or a statement about correct chanting.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys

import numpy as np
import soundfile as sf

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for _p in (SCRIPTS, os.path.join(SCRIPTS, "mac")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

SS_ML = os.environ.get("SS_ML", os.path.expanduser("~/SlokaSteps/ml"))
SCANSION = os.path.join(SS_ML, "msv", "text", "app_slokas_scansion.json")  # read-only input
NEMO = os.path.join(SS_ML, "models", "susrota", "sushrota_sanskrit_asr_v13b.nemo")
MMS_CKPT = os.path.join(os.environ.get("TORCH_HOME", os.path.join(SS_ML, "torch-cache")), "hub", "checkpoints", "model.pt")

HOP_S = 0.01
PAUSE_MIN_S = 0.25
SILENCE_DB_BELOW_P95 = 35.0
F0_FLOOR, F0_CEIL = 60.0, 450.0
HELD_BAND_ST = 1.0       # a held stretch stays inside a band this wide (i.e. +-50 cents)
HELD_MIN_S = 0.12
LEVEL_MIN_SEP_ST = 0.8
LEVEL_MIN_SHARE = 0.05
LEVEL_PEAK_OVER_UNIFORM = 1.5

CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "c", "छ": "ch", "ज": "j", "झ": "jh", "ञ": "n",
        "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
        "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v",
        "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ळ": "l"}
VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ri", "ॠ": "rii", "ऌ": "li",
       "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au"}


# ------------------------------------------------------------------------------------ text
def load_sloka(sloka_id: str) -> dict:
    """sloka_id may carry "@N" to keep only the first N app lines (quick partial renders)."""
    max_lines = None
    only_line = None
    if "#" in sloka_id:
        sloka_id, n = sloka_id.split("#", 1)
        only_line = int(n) - 1
    if "@" in sloka_id:
        sloka_id, n = sloka_id.split("@", 1)
        max_lines = int(n)
    data = json.load(open(SCANSION, encoding="utf-8"))
    s = next(x for x in data["slokas"] if x["id"] == sloka_id)
    aks, lines = [], []
    for li, ln in enumerate(s["lines"][:max_lines]):
        if only_line is not None and li != only_line:
            continue
        lines.append(ln["devanagari"])
        for di, dl in enumerate(ln["dandaLines"]):
            for pi, p in enumerate(dl["padas"]):
                for a in p["aksharas"]:
                    aks.append({"text": a["text"], "onset": a["onset"], "vowel": a["vowel"], "mark": a["mark"],
                                "coda": a["coda"], "weight": a["weight"], "pada_final": a["isPadaFinal"],
                                "line_final": a["isLineFinal"], "word_final": a["isWordFinal"],
                                "line": li, "pada_in_line": pi})
    k = -1
    for i, a in enumerate(aks):  # running pada index
        if i == 0 or aks[i - 1]["pada_final"]:
            k += 1
        a["pada"] = k
    return {"id": sloka_id, "lines": lines, "aksharas": aks, "text": " ".join(lines),
            "metre": s["verseGroups"][0]["metre"]}


def romanise(ak: dict) -> list[tuple[str, str]]:
    """One akshara -> [(role, latin char)] for the MMS_FA dictionary (a-z). Roles: onset/vowel/mark/coda."""
    out = [("onset", ch) for c in ak["onset"] if c in CONS for ch in CONS[c]]
    out += [("vowel", ch) for ch in VOW.get(ak["vowel"], "a")]
    if ak["mark"] == "anusvara":
        out.append(("mark", "m"))
    elif ak["mark"] == "visarga":
        out.append(("mark", "h"))
    out += [("coda", ch) for c in ak["coda"] if c in CONS for ch in CONS[c]]
    return out


# ------------------------------------------------------------------------------------ audio basics
def read_mono(path: str):
    x, sr = sf.read(path, dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x, sr


def frame_db(x: np.ndarray, sr: int, win_s=0.02, hop_s=HOP_S) -> np.ndarray:
    win, hop = int(win_s * sr), int(hop_s * sr)
    n = max(1, 1 + (len(x) - win) // hop)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    idx = np.clip(idx, 0, len(x) - 1)
    rms = np.sqrt((x[idx].astype(np.float64) ** 2).mean(axis=1))
    return 20 * np.log10(np.maximum(rms, 1e-7))


def find_pauses(x: np.ndarray, sr: int) -> dict:
    db = frame_db(x, sr)
    thr = float(np.percentile(db, 95)) - SILENCE_DB_BELOW_P95
    sil = db < thr
    runs, i, n = [], 0, len(sil)
    while i < n:
        if sil[i]:
            j = i
            while j < n and sil[j]:
                j += 1
            runs.append((i * HOP_S, j * HOP_S))
            i = j
        else:
            i += 1
    dur = len(x) / sr
    lead = runs[0][1] if runs and runs[0][0] == 0 else 0.0
    trail = dur - runs[-1][0] if runs and runs[-1][1] >= (n - 1) * HOP_S else 0.0
    inner = [(a, b) for a, b in runs if a > 0 and b < (n - 1) * HOP_S]
    pauses = [{"start_s": round(a, 3), "dur_s": round(b - a, 3)} for a, b in inner if b - a >= PAUSE_MIN_S]
    short = [{"start_s": round(a, 3), "dur_s": round(b - a, 3)} for a, b in inner if 0.12 <= b - a < PAUSE_MIN_S]
    return {"threshold_db": round(thr, 1), "lead_silence_s": round(lead, 3), "trail_silence_s": round(trail, 3),
            "pauses": pauses, "short_silences_120_250ms": short,
            "pause_total_s": round(sum(p["dur_s"] for p in pauses), 3)}


# ------------------------------------------------------------------------------------ pitch
def f0_track(x: np.ndarray, sr: int):
    import parselmouth
    snd = parselmouth.Sound(x.astype(np.float64), sampling_frequency=sr)
    pitch = snd.to_pitch_ac(time_step=HOP_S, pitch_floor=F0_FLOOR, pitch_ceiling=F0_CEIL)
    return np.asarray(pitch.xs()), np.asarray(pitch.selected_array["frequency"], dtype=np.float64)


def held_mask(st: np.ndarray, voiced: np.ndarray, band_st: float, min_s: float) -> np.ndarray:
    """Frames belonging to any window of >= min_s of consecutive voiced frames whose F0 stays
    inside a band band_st wide. (A glide slower than band_st/min_s also passes: this alone does
    not prove levels; the histogram test in pitch_levels does.)"""
    n = len(st)
    out = np.zeros(n, dtype=bool)
    need = int(round(min_s / HOP_S))
    i = 0
    while i < n:
        if not voiced[i]:
            i += 1
            continue
        j = i
        while j < n and voiced[j]:
            j += 1
        seg = st[i:j]
        for a in range(len(seg)):
            lo = hi = seg[a]
            b = a
            while b + 1 < len(seg):
                v = seg[b + 1]
                nlo, nhi = min(lo, v), max(hi, v)
                if nhi - nlo > band_st:
                    break
                lo, hi, b = nlo, nhi, b + 1
            if b - a + 1 >= need:
                out[i + a: i + b + 1] = True
        i = j
    return out


def pitch_levels(f0: np.ndarray) -> dict:
    """Pitch-level statistics of one clip. A "level" is a peak of the smoothed F0 histogram (all voiced
    frames, 0.1-semitone bins, Gaussian sigma 0.2 st) that is at least LEVEL_PEAK_OVER_UNIFORM times
    as dense as an even spread over the clip's own 2nd-98th percentile range, at least
    LEVEL_MIN_SEP_ST from a stronger level, and holds >= LEVEL_MIN_SHARE of the voiced frames within
    +-50 cents. "uniform" columns say what an even spread over the same range would score, so a
    ratio near 1 means no levels and a ratio well above 1 means the pitch sits on levels."""
    voiced = f0 > 0
    nv = int(voiced.sum())
    if nv < 20:
        return {"voiced_frames": nv}
    med = float(np.median(f0[voiced]))
    st = np.zeros_like(f0)
    st[voiced] = 12 * np.log2(f0[voiced] / med)
    sv = st[voiced]
    held = held_mask(st, voiced, HELD_BAND_ST, HELD_MIN_S)
    held_strict = held_mask(st, voiced, 0.5, 0.15)
    p2, p5, p95, p98 = np.percentile(sv, [2, 5, 95, 98])
    width = max(float(p98 - p2), 0.2)
    uniform_density = 0.96 / width                       # share of voiced frames per semitone
    edges = np.arange(-24.0, 24.0001, 0.1)
    h, _ = np.histogram(sv, bins=edges)
    k = np.exp(-0.5 * (np.arange(-10, 11) * 0.1 / 0.2) ** 2)
    dens = np.convolve(h / nv / 0.1, k / k.sum(), mode="same")   # share per semitone
    centres = (edges[:-1] + edges[1:]) / 2
    cand = [i for i in range(1, len(dens) - 1) if dens[i] > dens[i - 1] and dens[i] >= dens[i + 1]
            and dens[i] >= LEVEL_PEAK_OVER_UNIFORM * uniform_density]
    cand.sort(key=lambda i: -dens[i])
    picked = []
    for i in cand:
        if all(abs(centres[i] - centres[j]) >= LEVEL_MIN_SEP_ST for j in picked):
            picked.append(i)
    levels = []
    for i in picked:
        c = float(centres[i])
        share = float((np.abs(sv - c) <= 0.5).sum() / nv)
        if share >= LEVEL_MIN_SHARE:
            levels.append({"st_re_median": round(c, 2), "hz": round(med * 2 ** (c / 12), 1),
                           "share_voiced_within_50c": round(share, 3),
                           "share_voiced_held_within_50c": round(float(((np.abs(st - c) <= 0.5) & held).sum() / nv), 3),
                           "peak_density_over_uniform": round(float(dens[i] / uniform_density), 2)})
    levels.sort(key=lambda d: d["st_re_median"])

    def near_share(tol):
        if not levels:
            return 0.0, 0.0
        near = np.zeros(len(sv), dtype=bool)
        grid = np.arange(p2, p98, 0.01)
        cover = np.zeros(len(grid), dtype=bool)
        for lv in levels:
            near |= np.abs(sv - lv["st_re_median"]) <= tol
            cover |= np.abs(grid - lv["st_re_median"]) <= tol
        return float(near.sum() / nv), float(0.96 * cover.mean())

    s50, u50 = near_share(0.5)
    s25, u25 = near_share(0.25)
    hs = held_strict[voiced]
    near50 = np.zeros(len(sv), dtype=bool)
    for lv in levels:
        near50 |= np.abs(sv - lv["st_re_median"]) <= 0.5
    main = max(levels, key=lambda d: d["share_voiced_within_50c"]) if levels else None
    d1 = np.abs(np.diff(st)) / HOP_S
    both = voiced[1:] & voiced[:-1]
    return {"voiced_frames": nv, "f0_median_hz": round(med, 1),
            "f0_p5_hz": round(med * 2 ** (p5 / 12), 1), "f0_p95_hz": round(med * 2 ** (p95 / 12), 1),
            "f0_range_p5_p95_st": round(float(p95 - p5), 2), "f0_sd_st": round(float(sv.std()), 2),
            "held_share_of_voiced": round(float(held.sum() / nv), 3),
            "held_strict_share_of_voiced": round(float(held_strict.sum() / nv), 3),
            "n_levels": len(levels), "levels": levels,
            "levels_re_most_used_st": [round(lv["st_re_median"] - main["st_re_median"], 2) for lv in levels] if main else [],
            "share_voiced_within_50c_of_a_level": round(s50, 3), "uniform_spread_would_give_50c": round(u50, 3),
            "concentration_ratio_50c": round(s50 / u50, 2) if u50 > 0 else None,
            "share_voiced_within_25c_of_a_level": round(s25, 3), "uniform_spread_would_give_25c": round(u25, 3),
            "concentration_ratio_25c": round(s25 / u25, 2) if u25 > 0 else None,
            "share_voiced_held_strict_and_within_50c_of_a_level": round(float((hs & near50).sum() / nv), 3),
            "median_abs_slope_st_per_s": round(float(np.median(d1[both])), 2) if both.any() else None}


def contour_similarity(times: np.ndarray, f0: np.ndarray, pieces: list[tuple[float, float]]) -> dict:
    if len(pieces) < 2:
        return {"n_pieces": len(pieces)}
    voiced_all = f0 > 0
    med = np.median(f0[voiced_all])
    curves = []
    for a, b in pieces:
        m = (times >= a) & (times < b) & voiced_all
        if m.sum() < 10:
            curves.append(None)
            continue
        t = (times[m] - a) / (b - a)
        curves.append(np.interp(np.linspace(0, 1, 64), t, 12 * np.log2(f0[m] / med)))
    mat = [[None if (curves[i] is None or curves[j] is None) else round(float(np.corrcoef(curves[i], curves[j])[0, 1]), 3)
            for j in range(len(curves))] for i in range(len(curves))]
    off = [mat[i][j] for i in range(len(mat)) for j in range(i + 1, len(mat)) if mat[i][j] is not None]
    return {"n_pieces": len(pieces), "pairwise_r": mat,
            "mean_pairwise_r": round(float(np.mean(off)), 3) if off else None}


# ------------------------------------------------------------------------------------ forced alignment
class Aligner:
    def __init__(self):
        if not os.path.exists(MMS_CKPT):
            raise FileNotFoundError(f"MMS_FA weights not present at {MMS_CKPT}; not downloading them here")
        import torch
        import torchaudio
        self.torch, self.ta = torch, torchaudio
        bundle = torchaudio.pipelines.MMS_FA
        self.model = bundle.get_model(with_star=False).eval()
        self.dict = bundle.get_dict(star=None)
        self.sr = bundle.sample_rate

    def align(self, x: np.ndarray, sr: int, aks: list[dict]) -> list[dict]:
        torch, ta = self.torch, self.ta
        wav = torch.from_numpy(x).unsqueeze(0)
        if sr != self.sr:
            wav = ta.functional.resample(wav, sr, self.sr)
        with torch.inference_mode():
            emission, _ = self.model(wav)
        roles, toks, owner = [], [], []
        for i, ak in enumerate(aks):
            for role, ch in romanise(ak):
                roles.append(role); toks.append(self.dict[ch]); owner.append(i)
        aligned, scores = ta.functional.forced_align(emission, torch.tensor([toks], dtype=torch.int32), blank=0)
        spans = ta.functional.merge_tokens(aligned[0], scores[0].exp())
        assert len(spans) == len(toks), (len(spans), len(toks))
        stride = wav.shape[1] / emission.shape[1] / self.sr
        out = []
        for i, ak in enumerate(aks):
            mine = [k for k, o in enumerate(owner) if o == i]
            vs = [k for k in mine if roles[k] == "vowel"]
            out.append({"text": ak["text"], "start_s": round(spans[mine[0]].start * stride, 3),
                        "end_s": round(spans[mine[-1]].end * stride, 3),
                        "vowel_start_s": round(spans[vs[0]].start * stride, 3),
                        "vowel_end_s": round(spans[vs[-1]].end * stride, 3),
                        "vowel_score": round(float(np.mean([spans[k].score for k in vs])), 3),
                        "min_token_score": round(float(min(spans[k].score for k in mine)), 3)})
        return out


def alignment_stats(al: list[dict], aks: list[dict], pauses: list[dict], times, f0, clip_dur: float) -> dict:
    n = len(al)
    med = float(np.median(f0[f0 > 0])) if (f0 > 0).any() else None
    rows = []
    for i in range(n):
        nxt = al[i + 1]["start_s"] if i + 1 < n else clip_dur
        end = nxt
        for p in pauses:  # an inter-onset interval never runs into a pause
            if al[i]["start_s"] < p["start_s"] < nxt:
                end = p["start_s"]
        m = (times >= al[i]["vowel_start_s"]) & (times < max(end, al[i]["vowel_end_s"])) & (f0 > 0)
        f = float(np.median(f0[m])) if m.sum() >= 2 else None
        rows.append({"i": i, "text": aks[i]["text"], "pada": aks[i]["pada"], "weight": aks[i]["weight"],
                     "pada_final": aks[i]["pada_final"], "word_final": aks[i]["word_final"],
                     "inherent_a": aks[i]["vowel"] == "अ", "plain_open_a": aks[i]["vowel"] == "अ" and not aks[i]["mark"] and not aks[i]["coda"],
                     "start_s": al[i]["start_s"], "ioi_s": round(end - al[i]["start_s"], 3),
                     "vowel_score": al[i]["vowel_score"], "min_token_score": al[i]["min_token_score"],
                     "f0_hz": round(f, 1) if f else None,
                     "f0_st_re_median": round(12 * math.log2(f / med), 2) if f and med else None})
    body = [r for r in rows if not r["pada_final"]]
    g = [r["ioi_s"] for r in body if r["weight"] == "guru"]
    l = [r["ioi_s"] for r in body if r["weight"] == "laghu"]
    inh = [r for r in rows if r["plain_open_a"]]
    wf = [r for r in inh if r["word_final"]]
    low = lambda rs: [r["text"] + f"@{r['i']}" for r in rs if r["vowel_score"] < 0.5]
    # Every pause is attached to the last akshara whose VOWEL starts before it (a 250 ms silence
    # cannot sit inside a vowel, so this is robust to a consonant onset aligned a frame early/late).
    placed = []
    for p in pauses:
        ks = [i for i in range(n) if al[i]["vowel_start_s"] < p["start_s"]]
        k = ks[-1] if ks else None
        where = ("before first akshara" if k is None else "verse end" if k == n - 1 else
                 "half-verse or danda end" if aks[k]["line_final"] else "pada end" if aks[k]["pada_final"] else
                 "word end inside a pada" if aks[k]["word_final"] else "inside a word")
        placed.append({"start_s": p["start_s"], "dur_s": p["dur_s"], "after_akshara_index": k,
                       "after_akshara": aks[k]["text"] if k is not None else None, "where": where})
    bounds = []
    for i in range(n - 1):
        if aks[i]["pada_final"]:
            here = [q for q in placed if q["after_akshara_index"] == i]
            bounds.append({"after_pada": aks[i]["pada"], "line_end": bool(aks[i]["line_final"]),
                           "pause_s": round(sum(q["dur_s"] for q in here), 3)})
    in_pada = sum(1 for q in placed if q["where"] in ("word end inside a pada", "inside a word"))
    # per-akshara F0 sequences of the padas, correlated pairwise (same metrical positions)
    pk = sorted({r["pada"] for r in rows})
    seqs = {k: [r["f0_st_re_median"] for r in rows if r["pada"] == k] for k in pk}

    def seq_r(u, v):
        pairs = [(x, y) for x, y in zip(u, v) if x is not None and y is not None]
        if len(u) != len(v) or len(pairs) < 5:
            return None
        x, y = np.array(pairs).T
        if x.std() < 1e-6 or y.std() < 1e-6:
            return None
        return round(float(np.corrcoef(x, y)[0, 1]), 3)

    pada_r = {f"{i}-{j}": seq_r(seqs[i], seqs[j]) for i in pk for j in pk if i < j}
    vals = [v for v in pada_r.values() if v is not None]
    half_r = None
    if len(pk) == 4:
        half_r = seq_r(seqs[pk[0]] + seqs[pk[1]], seqs[pk[2]] + seqs[pk[3]])
    return {"aksharas": rows,
            "guru_mean_ioi_s": round(float(np.mean(g)), 3) if g else None, "n_guru": len(g),
            "laghu_mean_ioi_s": round(float(np.mean(l)), 3) if l else None, "n_laghu": len(l),
            "guru_over_laghu": round(float(np.mean(g) / np.mean(l)), 2) if g and l else None,
            "mean_alignment_score": round(float(np.mean([r["min_token_score"] for r in rows])), 3),
            "inherent_a_open": {"n": len(inh), "median_vowel_score": round(float(np.median([r["vowel_score"] for r in inh])), 3) if inh else None,
                                "n_score_below_0.5": len(low(inh)), "below_0.5": low(inh)},
            "inherent_a_open_word_final": {"n": len(wf), "n_score_below_0.5": len(low(wf)), "below_0.5": low(wf)},
            "pauses_placed": placed, "boundaries": bounds, "pauses_inside_a_pada": in_pada,
            "pada_f0_st": {str(k): seqs[k] for k in pk},
            "pada_f0_pairwise_r": pada_r, "pada_f0_mean_pairwise_r": round(float(np.mean(vals)), 3) if vals else None,
            "half_verse_f0_r": half_r}


# ------------------------------------------------------------------------------------ ASR round trip
class Asr:
    def __init__(self):
        import ctc_only_generic as G
        from load_susrota_ctc import ctc_logprobs_full_vocab
        self.G, self.lp = G, ctc_logprobs_full_vocab
        self.model, self.info = G.load_ctc_only(NEMO)

    def transcribe(self, x: np.ndarray, sr: int) -> str:
        from scipy.signal import resample_poly
        if sr != 16000:
            g = math.gcd(sr, 16000)
            x = resample_poly(x, 16000 // g, sr // g).astype(np.float32)
        return self.G.greedy_decode(self.model, self.info, self.lp(self.model, x))


def asr_scores(ref_text: str, hyp: str) -> dict:
    from common_text import align, canonicalise_for_alignment, char_error_rate, segment_aksharas
    r = segment_aksharas(canonicalise_for_alignment(ref_text))
    h = segment_aksharas(canonicalise_for_alignment(hyp))
    pairs = align(r, h)
    errs = [(a, b) for a, b in pairs if a != b]
    return {"hyp": hyp, "cer": round(char_error_rate(ref_text, hyp), 4),
            "akshara_errors": len(errs), "n_ref_aksharas": len(r),
            "akshara_error_rate": round(len(errs) / max(1, len(r)), 4),
            "akshara_diffs_ref_to_hyp": [[a, b] for a, b in errs]}


# ------------------------------------------------------------------------------------ driver
def measure(path: str, sloka: dict, aligner, asr, alt_ref: str | None = None) -> dict:
    x, sr = read_mono(path)
    info = sf.info(path)
    dur = len(x) / sr
    out = {"file": path, "sloka": sloka["id"],
           "wav": {"samplerate": sr, "channels": info.channels, "subtype": info.subtype, "seconds": round(dur, 3)},
           "peak_abs": round(float(np.abs(x).max()), 4),
           "rms_dbfs": round(float(20 * np.log10(max(1e-9, np.sqrt((x.astype(np.float64) ** 2).mean())))), 2)}
    pz = find_pauses(x, sr)
    out["pauses"] = pz
    n_ak = len(sloka["aksharas"])
    speaking = dur - pz["pause_total_s"] - pz["lead_silence_s"] - pz["trail_silence_s"]
    out["rate"] = {"n_aksharas": n_ak, "aksharas_per_s_overall": round(n_ak / dur, 2),
                   "aksharas_per_s_excluding_pauses": round(n_ak / speaking, 2),
                   "s_per_akshara_excluding_pauses": round(speaking / n_ak, 3)}
    times, f0 = f0_track(x, sr)
    lv = pitch_levels(f0)
    nonsil = max(1, int(round(speaking / HOP_S)))
    lv["voiced_share_of_non_silent"] = round(min(1.0, lv.get("voiced_frames", 0) / nonsil), 3)
    out["pitch"] = lv
    cuts = [0.0] + [p["start_s"] + p["dur_s"] / 2 for p in pz["pauses"]] + [dur]
    out["contour"] = contour_similarity(times, f0, list(zip(cuts[:-1], cuts[1:])))
    if aligner is not None:
        try:
            al = aligner.align(x, sr, sloka["aksharas"])
            out["alignment"] = alignment_stats(al, sloka["aksharas"], pz["pauses"], times, f0, dur)
        except Exception as e:  # report, do not hide
            out["alignment"] = {"error": f"{type(e).__name__}: {e}"}
    if asr is not None:
        hyp = asr.transcribe(x, sr)
        out["asr"] = {"vs_app_text": asr_scores(sloka["text"], hyp)}
        if alt_ref:
            out["asr"]["vs_text_as_sent_to_model"] = asr_scores(alt_ref, hyp)
    return out


def selftest() -> None:
    """The pitch-level metric on synthetic tones whose answer is known."""
    sr = 24000
    t = np.arange(int(4.0 * sr)) / sr
    steps = np.where(t < 1, 150, np.where(t < 2, 168.4, np.where(t < 3, 150, 133.6)))  # 0, +2, 0, -2 st
    tone = lambda f: 0.3 * np.sin(2 * np.pi * np.cumsum(f) / sr) * (1 + 0.3 * np.sin(2 * np.pi * 2 * np.cumsum(f) / sr))
    glide = 150 * 2 ** (np.linspace(-3, 3, len(t)) / 12)                               # 6 st in 4 s, never held
    wobble = 150 * 2 ** (3 * np.sin(2 * np.pi * 2.5 * t) / 12)                          # +-3 st at 2.5 Hz
    speechy = 150 * 2 ** ((2 * np.sin(2 * np.pi * 0.7 * t) + 1.5 * np.sin(2 * np.pi * 1.9 * t + 1)) / 12)
    for name, f in (("three held levels (0,+2,0,-2 st)", steps), ("slow glide 1.5 st/s", glide),
                    ("sweep +-3 st at 2.5 Hz", wobble), ("two-sine moving contour", speechy)):
        _, f0 = f0_track(tone(f).astype(np.float32), sr)
        r = pitch_levels(f0)
        print(f"{name:<34} held {r['held_share_of_voiced']:.2f} strict {r['held_strict_share_of_voiced']:.2f} | "
              f"levels {r['levels_re_most_used_st']} | within50c {r['share_voiced_within_50c_of_a_level']:.2f} "
              f"(uniform {r['uniform_spread_would_give_50c']:.2f}, ratio {r['concentration_ratio_50c']}) | "
              f"within25c ratio {r['concentration_ratio_25c']} | held-strict-and-near-level "
              f"{r['share_voiced_held_strict_and_within_50c_of_a_level']:.2f} | range {r['f0_range_p5_p95_st']} st")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--render-log", action="append", default=[])
    ap.add_argument("--extra", action="append", default=[], help="<wav>:<sloka-id>:<label>")
    ap.add_argument("--out")
    ap.add_argument("--no-asr", action="store_true")
    ap.add_argument("--no-align", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    items = []
    for lp in a.render_log:
        log = json.load(open(lp, encoding="utf-8"))
        for r in log["renders"]:
            sid = r["sloka"] + (f"@{r['max_lines']}" if r.get("max_lines") else "")
            if r.get("line_index") is not None:
                sid += f"#{r['line_index'] + 1}"
            items.append({"file": r["file"], "sloka": sid, "label": f"vagdhenu/{log['tag']}/{r['layout']}/s{r['seed']}",
                          "system": "vagdhenu", "tag": log["tag"], "layout": r["layout"], "seed": r["seed"]})
    for e in a.extra:
        f, sid, label = e.rsplit(":", 2)
        items.append({"file": f, "sloka": sid, "label": label, "system": label.split("/")[0]})
    aligner = None
    align_note = None
    if not a.no_align:
        try:
            aligner = Aligner()
        except Exception as e:
            align_note = f"{type(e).__name__}: {e}"
            print("[align] unavailable:", align_note, flush=True)
    asr = None if a.no_asr else Asr()
    cache = {}
    results = []
    for it in items:
        sl = cache.setdefault(it["sloka"], load_sloka(it["sloka"]))
        m = measure(it["file"], sl, aligner, asr)
        m.update({k: v for k, v in it.items() if k != "file"})
        results.append(m)
        p, al, asr_r = m["pitch"], m.get("alignment", {}), m.get("asr", {}).get("vs_app_text", {})
        print(f"{it['label']:<44} {m['wav']['seconds']:6.2f}s  {m['rate']['aksharas_per_s_excluding_pauses']:4.2f} ak/s  "
              f"pauses={len(m['pauses']['pauses'])} range={p.get('f0_range_p5_p95_st')}st heldstrict={p.get('held_strict_share_of_voiced')} "
              f"held&level={p.get('share_voiced_held_strict_and_within_50c_of_a_level')} "
              f"levels={p.get('levels_re_most_used_st')} G/L={al.get('guru_over_laghu')} "
              f"AER={asr_r.get('akshara_error_rate')}", flush=True)
    out = {"script": "research/pronunciation-ai/scripts/tune/vg_measure.py",
           "params": {"hop_s": HOP_S, "pause_min_s": PAUSE_MIN_S, "silence_db_below_p95": SILENCE_DB_BELOW_P95,
                      "f0_floor_hz": F0_FLOOR, "f0_ceiling_hz": F0_CEIL, "held_band_st": HELD_BAND_ST,
                      "held_min_s": HELD_MIN_S, "held_strict": "0.5 st band for >= 0.15 s",
                      "level_min_sep_st": LEVEL_MIN_SEP_ST, "level_min_share": LEVEL_MIN_SHARE,
                      "level_peak_over_uniform": LEVEL_PEAK_OVER_UNIFORM},
           "alignment_unavailable": align_note, "results": results}
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(out, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", a.out)


if __name__ == "__main__":
    main()
