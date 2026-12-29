"""
fe_05_pauses.py -- voice-pause / breath candidates on a recording with a continuous drone.

Why not plain energy gating: the drone never stops, so there is no silence, and a 1-second RMS
never drops. What does work (measured, see notes/02-frontend.md): at a 25 ms time scale the
level distribution is BIMODAL -- a "drone only" mode and a "voice" mode ~30 dB above it.

Detector (acoustic part; the ASR is used only as independent evidence, never to place a pause):
  1. 16 kHz mono, zero-phase 70 Hz high-pass. L(t) = 10*log10(mean square) of 25 ms frames every 10 ms.
  2. Local drone level D(t): within +-30 s, the MODE of L restricted to [-60, -36] dBFS (1 dB bins,
     3-bin smoothing). It follows slow changes of the drone level across the recording.
  3. Two thresholds on rel(t) = L(t) - D(t) (hysteresis):
       LO = the valley between the two modes of the whole-file histogram of rel (measured, printed,
            rounded to 0.5 dB) -- "the level is back at the drone floor";
       HI = 10 dB above the drone level (a fixed choice: ~20 dB below the voice mode) -- "not voice".
     A pause is a maximal stretch with rel < HI that contains at least one frame with rel < LO.
     Its core [startS, endS] runs from the first to the last frame below LO (small excursions of the
     drone above LO inside it do not split it); extStartS / extEndS are the outer HI crossings.
  4. Core duration >= MIN_PAUSE_S -> "pauses"; shorter -> kept separately as "microDips".
  5. Class by core duration: long >= 1.0 s, breath 0.30-1.0 s, short < 0.30 s.

Evidence attached to every pause (independent of step 1-4 unless noted):
  * level: meanLevelDb, minLevelDb, droneLevelDb, localVoiceLevelDb (median L of the frames that are
    >= HI above the drone level within +-5 s), depthDb = localVoiceLevelDb - meanLevelDb   [acoustic]
  * droneSpectrumCosine: cosine similarity (80-3000 Hz magnitude spectrum, 64 ms frames) between the
    pause's mean spectrum and a drone template = median spectrum of the file's long drone-only
    stretches (start-of-file fade-in excluded). Control values for voiced audio are printed.   [spectral]
  * CTC: ctcBlankFraction of the 40 ms ASR frames inside the pause, enclosing greedy blank run,
    previous / next greedy token and whether the next token starts a decoded word.         [ASR]
  * aksharasSincePrevPause: decoded aksharas between the previous breath/long pause and this one. [ASR]

Validation numbers printed and stored in the JSON "validation" block:
  duration histogram; coincidence with CTC blank runs vs a time-shifted control; rate at which the
  token after a pause is word-initial vs the base rate; decoded-akshara count between pauses;
  inter-pause interval; drone-spectrum similarity for pauses vs voiced controls; threshold sensitivity;
  long CTC blank runs that are NOT acoustic pauses (sustained sound, or the decoder missing speech).

Outputs (MSV_ROOT/asr):
  msv_pauses.json                {"meta", "validation", "pauses": [...], "microDips": [...]}
  msv_greedy_text_by_pause.txt   decoded text, one line per breath group (voice between two breath/long pauses):
                                 "<voiceStartS>\t<voiceEndS>\t<nDecodedAksharas>\t<pauseAfterS>\t<text>"
                                 (tokens are assigned to groups at pause MIDPOINTS)
Usage:  python fe_05_pauses.py
"""
from __future__ import annotations

import json
import os

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt, stft

import fe_common as C

FRAME = 400          # 25 ms at 16 kHz
HOP = 160            # 10 ms
FLOOR_HALF_WIN_S = 30.0
MODE_RANGE = (-60.0, -36.0)
HI_DB = 10.0         # outer (hysteresis) threshold, dB above the local drone level
MIN_PAUSE_S = 0.12
BREATH_MIN_S = 0.30
LONG_MIN_S = 1.0


def runs_of(mask: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0].tolist(), np.where(d == -1)[0].tolist()))


def local_mode(L: np.ndarray, t: np.ndarray, half_win: float) -> np.ndarray:
    """Mode of L in MODE_RANGE within +-half_win seconds, evaluated every 5 s and interpolated."""
    centres = np.arange(0.0, t[-1] + 5.0, 5.0)
    edges = np.arange(MODE_RANGE[0], MODE_RANGE[1] + 1.0, 1.0)
    out = []
    for c in centres:
        sel = L[(t >= c - half_win) & (t < c + half_win)]
        h, _ = np.histogram(sel, bins=edges)
        hs = np.convolve(h, np.ones(3) / 3, mode="same")
        k = int(hs.argmax())
        # parabolic refinement of the mode position
        if 0 < k < len(hs) - 1 and hs[k - 1] + hs[k + 1] - 2 * hs[k] != 0:
            delta = 0.5 * (hs[k - 1] - hs[k + 1]) / (hs[k - 1] - 2 * hs[k] + hs[k + 1])
        else:
            delta = 0.0
        out.append(edges[k] + 0.5 + delta)
    return np.interp(t, centres, np.array(out))


def main() -> None:
    A = C.ASR_DIR
    x, sr = sf.read(C.WAV_16K, dtype="float32")
    assert sr == C.SR
    dur = len(x) / sr
    xf = sosfiltfilt(butter(4, 70, btype="high", fs=sr, output="sos"), x).astype(np.float32)
    n = (len(xf) - FRAME) // HOP + 1
    cs = np.concatenate([[0.0], np.cumsum(xf.astype(np.float64) ** 2)])
    st_ = np.arange(n) * HOP
    L = 10 * np.log10((cs[st_ + FRAME] - cs[st_]) / FRAME + 1e-12)
    t = (st_ + FRAME / 2) / sr

    D = local_mode(L, t, FLOOR_HALF_WIN_S)
    rel = L - D
    # valley between the drone mode (rel ~ 0) and the voice mode, from the whole-file histogram of rel
    edges = np.arange(-10.0, 45.0, 0.5)
    h, _ = np.histogram(rel, bins=edges)
    hs = np.convolve(h, np.ones(5) / 5, mode="same")
    ctr = edges[:-1] + 0.25
    lo_mode = int(np.argmax(np.where((ctr > -5) & (ctr < 5), hs, 0)))
    hi_mode = int(np.argmax(np.where(ctr > 15, hs, 0)))
    valley = lo_mode + int(np.argmin(hs[lo_mode:hi_mode]))
    margin = float(np.round(ctr[valley] * 2) / 2)
    hist_info = {"droneModeRelDb": float(ctr[lo_mode]), "voiceModeRelDb": float(ctr[hi_mode]), "valleyRelDb": float(ctr[valley]),
                 "countAtDroneMode": float(hs[lo_mode]), "countAtValley": float(hs[valley]), "countAtVoiceMode": float(hs[hi_mode]),
                 "marginDbUsed": margin}
    print("LEVEL HISTOGRAM (L - local drone level):", json.dumps(hist_info))
    print("local drone level D(t) dBFS: min %.1f  median %.1f  max %.1f ; first minute %.1f, last minute %.1f"
          % (D.min(), np.median(D), D.max(), np.median(D[t < 60]), np.median(D[t > dur - 60])))

    def detect(lo_db: float, hi_db: float = HI_DB):
        """Hysteresis. Returns (inside_mask, [(core_start, core_end, ext_start, ext_end)]) in 10 ms frames, ends exclusive."""
        lo_m = rel < lo_db
        inside = np.zeros(len(rel), dtype=bool)
        out = []
        for s, e in runs_of(rel < max(hi_db, lo_db)):
            k = np.flatnonzero(lo_m[s:e])
            if len(k):
                cs_, ce_ = s + int(k[0]), s + int(k[-1]) + 1
                out.append((cs_, ce_, s, e))
                inside[cs_:ce_] = True
        return inside, out

    _inside, runs4 = detect(margin)
    runs = [(a_, b_) for a_, b_, _, _ in runs4]
    ext = {(a_, b_): (c_, d_) for a_, b_, c_, d_ in runs4}
    voiced_mask = rel >= HI_DB

    # ---------------- ASR evidence ------------------------------------------------------------
    lp = np.load(os.path.join(A, "msv_emissions_lp257.f16.npy")).astype(np.float32)
    ids = lp.argmax(1)
    fs_ = json.load(open(os.path.join(A, "msv_emissions_meta.json")))["frameStrideS"]
    toks = json.load(open(os.path.join(A, "msv_token_stream.json"), encoding="utf-8"))["tokens"]
    aks = json.load(open(os.path.join(A, "msv_akshara_stream.json"), encoding="utf-8"))["aksharas"]
    tok_peak = np.array([tk["peakS"] for tk in toks])
    aks_peak = np.array([a["peakS"] for a in aks])
    blank_runs = runs_of(ids == 0)                      # frames
    br_start = np.array([r[0] for r in blank_runs])
    br_end = np.array([r[1] for r in blank_runs])

    def ctc_evidence(s: float, e: float) -> dict:
        f0 = int(np.ceil(s / fs_ - 1e-9))
        f1 = int(np.floor(e / fs_ + 1e-9)) + 1
        f1 = min(max(f1, f0 + 1), len(ids))
        f0 = min(f0, f1 - 1)
        seg = ids[f0:f1]
        mid = int(round(0.5 * (s + e) / fs_))
        mid = min(max(mid, 0), len(ids) - 1)
        k = int(np.searchsorted(br_start, mid, side="right") - 1)
        if k >= 0 and br_start[k] <= mid < br_end[k]:
            enc = [round(float(br_start[k] * fs_), 3), round(float(br_end[k] * fs_), 3)]
        else:
            enc = None
        j = int(np.searchsorted(tok_peak, 0.5 * (s + e)))
        prev_t = toks[j - 1] if j > 0 else None
        next_t = toks[j] if j < len(toks) else None
        k0, k1 = int(np.searchsorted(tok_peak, s)), int(np.searchsorted(tok_peak, e))
        inside_toks = [{"piece": toks[k]["piece"], "peakS": toks[k]["peakS"], "beforePauseEndS": round(e - toks[k]["peakS"], 3)} for k in range(k0, k1)]
        return {
            "ctcBlankFraction": round(float((seg == 0).mean()), 3),
            "ctcFramesInside": int(len(seg)),
            "ctcTokenPeaksInside": inside_toks,
            "ctcNoTokenPeakExceptLast80ms": bool(all(tk["beforePauseEndS"] <= 0.08 for tk in inside_toks)),
            "enclosingBlankRunS": enc,
            "enclosingBlankRunDurationS": (round(enc[1] - enc[0], 3) if enc else 0.0),
            "prevToken": ({"piece": prev_t["piece"], "peakS": prev_t["peakS"]} if prev_t else None),
            "nextToken": ({"piece": next_t["piece"], "peakS": next_t["peakS"], "wordStart": next_t["wordStart"]} if next_t else None),
        }

    # ---------------- spectral evidence -------------------------------------------------------
    nfft = 1024
    f_ax, t_ax, Z = stft(xf, fs=sr, window="hann", nperseg=nfft, noverlap=nfft - HOP, boundary=None, padded=False)
    band = (f_ax >= 80) & (f_ax <= 3000)
    S = np.abs(Z[band]).astype(np.float32)             # [F, n_frames], frame k centred at t_ax[k]
    assert abs(t_ax[0] - (nfft / 2) / sr) < 1e-9, "expected scipy to report segment CENTRE times when boundary=None"
    cand = [(s, e) for s, e in runs if (e - s) * HOP / sr >= MIN_PAUSE_S]

    def mean_spec(s: float, e: float):
        k0, k1 = np.searchsorted(t_ax, s + 0.032), np.searchsorted(t_ax, e - 0.032)
        if k1 <= k0:
            k0 = int(np.searchsorted(t_ax, 0.5 * (s + e)))
            k1 = k0 + 1
        k1 = min(k1, S.shape[1])
        k0 = min(k0, k1 - 1)
        return S[:, k0:k1].mean(axis=1)

    def run_times(s: int, e: int) -> tuple[float, float]:
        return float(t[s] - HOP / (2 * sr)), float(t[e - 1] + HOP / (2 * sr))

    # drone template: median spectrum of frames inside runs >= 1.0 s, excluding the first 4 s and last 3 s of the file
    tmpl_frames = []
    for s, e in cand:
        ts, te = run_times(s, e)
        if te - ts >= LONG_MIN_S and ts > 4.0 and te < dur - 3.0:
            k0, k1 = np.searchsorted(t_ax, ts + 0.1), np.searchsorted(t_ax, te - 0.1)
            tmpl_frames.append(S[:, k0:k1])
    tmpl = np.median(np.concatenate(tmpl_frames, axis=1), axis=1)
    n_tmpl_frames = int(sum(a.shape[1] for a in tmpl_frames))

    def cosine(v: np.ndarray) -> float:
        return float(np.dot(v, tmpl) / (np.linalg.norm(v) * np.linalg.norm(tmpl) + 1e-12))

    # ---------------- build the pause list ----------------------------------------------------
    pauses, micro = [], []
    for s, e in runs:
        ts, te = run_times(s, e)
        d = te - ts
        if d < MIN_PAUSE_S:
            micro.append({"startS": round(ts, 3), "endS": round(te, 3), "durationS": round(d, 3),
                          "minLevelDb": round(float(L[s:e].min()), 1)})
            continue
        w0, w1 = np.searchsorted(t, ts - 5.0), np.searchsorted(t, te + 5.0)
        vl = L[w0:w1][voiced_mask[w0:w1]]
        ev = {
            "meanLevelDb": round(float(10 * np.log10(np.mean(10 ** (L[s:e] / 10)))), 1),
            "minLevelDb": round(float(L[s:e].min()), 1),
            "droneLevelDb": round(float(D[(s + e) // 2]), 1),
            "localVoiceLevelDb": (round(float(np.median(vl)), 1) if len(vl) else None),
            "droneSpectrumCosine": round(cosine(mean_spec(ts, te)), 3),
        }
        ev["depthDb"] = (round(ev["localVoiceLevelDb"] - ev["meanLevelDb"], 1) if ev["localVoiceLevelDb"] is not None else None)
        ev.update(ctc_evidence(ts, te))
        cls = "long" if d >= LONG_MIN_S else ("breath" if d >= BREATH_MIN_S else "short")
        xs, xe = run_times(*ext[(s, e)])
        ev["extStartS"], ev["extEndS"] = round(xs, 3), round(xe, 3)
        pauses.append({"i": len(pauses), "startS": round(ts, 3), "endS": round(te, 3), "durationS": round(d, 3), "class": cls, "evidence": ev})

    # breath groups: decoded aksharas between consecutive breath/long pauses. The group boundary is the
    # pause MIDPOINT, because the first token of a phrase often peaks in the last <= 80 ms of the pause.
    major = [p for p in pauses if p["class"] in ("breath", "long")]
    for p in pauses:
        p["evidence"]["aksharasSincePrevPause"] = None
    groups = []          # (boundary_lo, boundary_hi, voice_start, voice_end, n_aksharas, pause_after_s)
    prev_mid, prev_end = 0.0, 0.0
    for p in major:
        mid = 0.5 * (p["startS"] + p["endS"])
        cnt = int(((aks_peak >= prev_mid) & (aks_peak < mid)).sum())
        p["evidence"]["aksharasSincePrevPause"] = cnt
        if p["startS"] - prev_end > 0.05:          # skip the empty "group" before a pause that starts the file
            groups.append((prev_mid, mid, prev_end, p["startS"], cnt, p["durationS"]))
        prev_mid, prev_end = mid, p["endS"]
    if dur - prev_end > 0.05:
        groups.append((prev_mid, dur, prev_end, dur, int((aks_peak >= prev_mid).sum()), 0.0))

    # ---------------- validation ---------------------------------------------------------------
    durs = np.array([p["durationS"] for p in pauses])
    all_d = np.array([(run_times(s, e)[1] - run_times(s, e)[0]) for s, e in runs])
    dh_edges = [0, 0.03, 0.06, 0.09, 0.12, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.7, 0.8, 1.0, 1.5, 2.0, 3.0, 5.0]
    dh, _ = np.histogram(all_d, bins=dh_edges)
    val: dict = {"levelHistogram": hist_info,
                 "allCandidatesInclMicroDips": {"n": int(len(all_d)), "totalS": float(all_d.sum()),
                                           "durationHistogram": {f"{a:g}-{b:g}": int(c) for a, b, c in zip(dh_edges, dh_edges[1:], dh)}},
                 "counts": {c: int(sum(p["class"] == c for p in pauses)) for c in ("long", "breath", "short")},
                 "nMicroDips": len(micro)}
    md = np.array([p["durationS"] for p in major])
    val["breathAndLongDurationS"] = {"n": int(len(md)), "p5": float(np.percentile(md, 5)), "p25": float(np.percentile(md, 25)),
                                     "median": float(np.median(md)), "p75": float(np.percentile(md, 75)), "p95": float(np.percentile(md, 95)),
                                     "max": float(md.max()), "totalS": float(md.sum())}
    only_b = np.array([p["durationS"] for p in pauses if p["class"] == "breath"])
    val["breathOnlyDurationS"] = {"n": int(len(only_b)), "mean": float(only_b.mean()), "sd": float(only_b.std()), "median": float(np.median(only_b))}
    starts = np.array([p["startS"] for p in major])
    ivl = np.diff(starts)
    val["intervalBetweenBreathOrLongPauseStartsS"] = {"n": int(len(ivl)), "p5": float(np.percentile(ivl, 5)), "p25": float(np.percentile(ivl, 25)),
                                                      "median": float(np.median(ivl)), "p75": float(np.percentile(ivl, 75)),
                                                      "p95": float(np.percentile(ivl, 95)), "max": float(ivl.max())}
    # (a) CTC blank coincidence vs time-shifted control
    def blank_stats(shift: float, plist) -> dict:
        all_blank = interior = 0
        fr = []
        for p in plist:
            s_, e_ = p["startS"] + shift, p["endS"] + shift
            f0 = int(np.ceil(s_ / fs_ - 1e-9))
            f1 = int(np.floor(e_ / fs_ + 1e-9)) + 1
            f0 = max(0, min(f0, len(ids) - 1)); f1 = max(f0 + 1, min(f1, len(ids)))
            all_blank += bool((ids[f0:f1] == 0).all())
            fr.append(float((ids[f0:f1] == 0).mean()))
            k0, k1 = np.searchsorted(tok_peak, s_), np.searchsorted(tok_peak, e_ - 0.08 - 1e-9)
            interior += bool(k1 <= k0)
        n_ = max(1, len(plist))
        return {"fractionEntirelyBlank": all_blank / n_, "fractionNoTokenPeakExceptLast80ms": interior / n_, "meanBlankFraction": float(np.mean(fr))}

    val["ctcBlank"] = {
        "overallBlankFrameFraction": float((ids == 0).mean()),
        "breathLong": blank_stats(0.0, major),
        "breathLong_control_shifted": {f"{sh:+.1f}s": blank_stats(sh, major) for sh in (-2.0, -1.0, 1.0, 2.0)},
        "short": blank_stats(0.0, [p for p in pauses if p["class"] == "short"]),
    }
    ins = [tk for p in major for tk in p["evidence"]["ctcTokenPeaksInside"]]
    val["tokenPeaksInsideBreathLongPauses"] = {
        "n": len(ins), "nPausesWithAny": int(sum(bool(p["evidence"]["ctcTokenPeaksInside"]) for p in major)),
        "beforePauseEndS_percentiles_5_50_95": ([float(v) for v in np.percentile([tk["beforePauseEndS"] for tk in ins], [5, 50, 95])] if ins else None),
        "fractionWordInitialPieces": (float(np.mean([tk["piece"].startswith("\u2581") for tk in ins])) if ins else None),
    }
    # spike timing relative to the acoustic pause (for the alignment stage)
    lag_last, lag_first = [], []
    for p in major:
        k = int(np.searchsorted(tok_peak, p["startS"]))
        if k > 0:
            lag_last.append(p["startS"] - tok_peak[k - 1])
        k = int(np.searchsorted(tok_peak, 0.5 * (p["startS"] + p["endS"])))
        if k < len(tok_peak):
            lag_first.append(tok_peak[k] - p["endS"])
    val["ctcSpikeTimingAroundBreathLongPauses"] = {
        "lastTokenPeakToPauseStartS_p5_p50_p95": [float(v) for v in np.percentile(lag_last, [5, 50, 95])],
        "firstTokenPeakMinusPauseEndS_p5_p50_p95": [float(v) for v in np.percentile(lag_first, [5, 50, 95])],
    }
    # (b) next token word-initial?
    nxt = [p["evidence"]["nextToken"]["wordStart"] for p in major if p["evidence"]["nextToken"]]
    nxt_s = [p["evidence"]["nextToken"]["wordStart"] for p in pauses if p["class"] == "short" and p["evidence"]["nextToken"]]
    val["wordBoundary"] = {
        "baseRate_tokenIsWordInitial": float(np.mean([tk["wordStart"] for tk in toks])),
        "breathLong_nextTokenWordInitial": float(np.mean(nxt)), "n": len(nxt),
        "short_nextTokenWordInitial": (float(np.mean(nxt_s)) if nxt_s else None), "nShort": len(nxt_s),
    }
    # (c) converse: long CTC blank runs vs acoustic pauses
    conv = {}
    below_frac_cache = np.concatenate([[0.0], np.cumsum((rel < HI_DB).astype(np.float64))])   # "not voice" frames

    def acoustic_below_fraction(s: float, e: float) -> float:
        k0, k1 = np.searchsorted(t, s), np.searchsorted(t, e)
        return float((below_frac_cache[k1] - below_frac_cache[k0]) / max(1, k1 - k0))

    unexplained = []
    for thr_s in (0.4, 0.6, 1.0, 1.5, 2.0):
        sel = [(a, b) for a, b in blank_runs if (b - a) * fs_ >= thr_s]
        hit = 0
        for a, b in sel:
            s, e = a * fs_, b * fs_
            has = any(p["startS"] < e and p["endS"] > s for p in major)
            hit += has
            if thr_s == 1.5 and not has:
                unexplained.append({"startS": round(s, 2), "endS": round(e, 2), "durationS": round(e - s, 2),
                                    "fractionOfFramesWithin10dBOfDrone": round(acoustic_below_fraction(s, e), 3)})
        conv[f">={thr_s:g}s"] = {"nBlankRuns": len(sel), "overlapBreathOrLongPause": int(hit)}
    val["ctcBlankRunsVsPauses"] = conv
    val["ctcBlankRuns_1.5s_or_longer_withNoBreathOrLongPause"] = unexplained
    # (d) aksharas per breath group
    gc = np.array([g[4] for g in groups])
    hist = np.bincount(gc)
    val["decodedAksharasPerBreathGroup"] = {
        "nGroups": int(len(gc)), "median": float(np.median(gc)), "mean": float(gc.mean()),
        "histogram": {str(k): int(v) for k, v in enumerate(hist) if v},
        "fraction_exactly_16": float((gc == 16).mean()), "fraction_15_to_17": float(((gc >= 15) & (gc <= 17)).mean()),
        "fraction_exactly_8": float((gc == 8).mean()), "fraction_7_to_9": float(((gc >= 7) & (gc <= 9)).mean()),
        "fraction_31_to_33": float(((gc >= 31) & (gc <= 33)).mean()),
        "fraction_zero": float((gc == 0).mean()),
        "zeroAksharaGroups_voicePresentNothingDecoded": [{"startS": round(g[2], 2), "endS": round(g[3], 2)} for g in groups if g[4] == 0],
    }
    # (e) drone-spectrum similarity: pauses vs voiced controls taken 1.0 s before each breath pause
    cos_p = np.array([p["evidence"]["droneSpectrumCosine"] for p in major])
    cos_c = []
    for p in major:
        s, e = p["startS"] - 1.0 - p["durationS"], p["startS"] - 1.0
        if s > 0 and acoustic_below_fraction(s, e) < 0.2:
            cos_c.append(cosine(mean_spec(s, e)))
    cos_c = np.array(cos_c)
    cos_s = np.array([p["evidence"]["droneSpectrumCosine"] for p in pauses if p["class"] == "short"])
    val["droneSpectrumCosine"] = {
        "templateFrames": n_tmpl_frames,
        "breathLong": {"n": int(len(cos_p)), "p5": float(np.percentile(cos_p, 5)), "median": float(np.median(cos_p)), "p95": float(np.percentile(cos_p, 95))},
        "voicedControl": {"n": int(len(cos_c)), "p5": float(np.percentile(cos_c, 5)), "median": float(np.median(cos_c)), "p95": float(np.percentile(cos_c, 95))},
        "short": ({"n": int(len(cos_s)), "p5": float(np.percentile(cos_s, 5)), "median": float(np.median(cos_s)), "p95": float(np.percentile(cos_s, 95))} if len(cos_s) else None),
        "fraction_breathLong_above_voicedControl_p95": float((cos_p > np.percentile(cos_c, 95)).mean()),
    }
    dep = np.array([p["evidence"]["depthDb"] for p in major if p["evidence"]["depthDb"] is not None])
    val["depthDb_breathLong"] = {"p5": float(np.percentile(dep, 5)), "median": float(np.median(dep)), "p95": float(np.percentile(dep, 95))}
    # (f) threshold sensitivity (LO around the measured valley; HI around 10 dB)
    sens = {}
    for lo_, hi_ in ((margin - 3, HI_DB), (margin - 1.5, HI_DB), (margin, HI_DB), (margin + 1.5, HI_DB), (margin + 3, HI_DB),
                     (margin, 7.0), (margin, 13.0), (margin, margin)):
        _, rr = detect(lo_, hi_)
        dd = np.array([(run_times(a_, b_)[1] - run_times(a_, b_)[0]) for a_, b_, _, _ in rr])
        sens[f"lo{lo_:g}_hi{max(hi_, lo_):g}"] = {
            "long": int((dd >= LONG_MIN_S).sum()), "breath": int(((dd >= BREATH_MIN_S) & (dd < LONG_MIN_S)).sum()),
            "short": int(((dd >= MIN_PAUSE_S) & (dd < BREATH_MIN_S)).sum()), "microDips": int((dd < MIN_PAUSE_S).sum()),
            "medianBreathLongS": float(np.median(dd[dd >= BREATH_MIN_S]))}
    val["thresholdSensitivity"] = sens
    xd = np.array([(p["evidence"]["extEndS"] - p["evidence"]["extStartS"]) - p["durationS"] for p in major])
    val["extendedMinusCoreDurationS_breathLong"] = {"median": float(np.median(xd)), "p95": float(np.percentile(xd, 95))}
    val["longPauses"] = [{"startS": p["startS"], "endS": p["endS"], "durationS": p["durationS"]} for p in pauses if p["class"] == "long"]

    meta = {
        "audio": C.WAV_16K, "durationS": dur,
        "detector": {"highpassHz": 70, "frameMs": 25, "hopMs": 10, "droneLevel": "mode of L in [-60,-36] dBFS within +-30 s",
                     "loThresholdDbAboveDroneLevel": margin, "hiThresholdDbAboveDroneLevel": HI_DB, "minPauseS": MIN_PAUSE_S,
                     "rule": "pause = maximal stretch with level < drone+HI containing a frame < drone+LO; startS/endS = first/last frame < drone+LO (core); evidence.extStartS/extEndS = the HI crossings",
                     "classes": {"long": f">= {LONG_MIN_S} s", "breath": f"{BREATH_MIN_S}-{LONG_MIN_S} s", "short": f"{MIN_PAUSE_S}-{BREATH_MIN_S} s"},
                     "boundaryPrecision": "boundaries are threshold crossings of a 25 ms level measured every 10 ms. startS is when the level has fully decayed to the drone floor (later than the end of phonation); extStartS/extEndS bracket it from outside. Treat each boundary as uncertain by the core-vs-ext difference"},
        "interpretation": "voice-absent stretches (level back at the drone floor). 'breath' is a duration class, NOT a claim that a breath was taken or is audible; microDips are probably consonant closures (inference, unverified).",
    }
    json.dump({"meta": meta, "validation": val, "pauses": pauses, "microDips": micro},
              open(os.path.join(A, "msv_pauses.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    lines = []
    for (b0, b1, vs, ve, cnt, pd_) in groups:
        txt = C.pieces_to_text([tk["piece"] for tk in toks if b0 <= tk["peakS"] < b1])
        lines.append(f"{vs:.2f}\t{ve:.2f}\t{cnt}\t{pd_:.2f}\t{txt}")
    open(os.path.join(A, "msv_greedy_text_by_pause.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    print(json.dumps(val, ensure_ascii=False, indent=1))
    print("wrote", os.path.join(A, "msv_pauses.json"), "and msv_greedy_text_by_pause.txt")


if __name__ == "__main__":
    main()
