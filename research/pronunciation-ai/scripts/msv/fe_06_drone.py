"""
fe_06_drone.py -- pitch of the drone, measured where the voice is absent.

Uses the 48 kHz mono file and the breath/long pauses of fe_05_pauses.py (msv_pauses.json).

Steps
  1. For every breath/long pause (core interval, 40 ms trimmed at both ends, minimum 0.2 s left):
     Hann window, zero-padded FFT (NFFT = 2**18 at 48 kHz -> 0.183 Hz bins). The file's first
     (fade-in) and last (fade-out) drone-only stretches are analysed separately as "head" and "tail".
  2. Average pause spectrum (each pause normalised to unit power in 60-3000 Hz, then averaged):
     list of spectral peaks (frequency, level).
  3. Harmonic series in the average pause spectrum. For f0 on a 0.02 Hz grid in [60, 400] Hz,
        score(f0) = mean over harmonics h (h*f0 <= 2500 Hz) of [ A_dB(h*f0) - A_dB((h+0.5)*f0) ]
     (harmonic-minus-interharmonic contrast; a sub-multiple or multiple of a true fundamental scores
     lower). Series 1 = the best f0. Its harmonics are then masked (+-30 cents set to the spectrum's
     median floor) and the search is repeated -> series 2. The ratio of the two fundamentals is reported.
  4. Every peak of the average spectrum is labelled: harmonic of series 1, of series 2, of both, or
     of neither (components that do NOT belong to a series are listed, not explained away).
  5. Per-pause refinement, separately for each series, using only harmonics that belong to that
     series alone and are strong in the average spectrum: local spectral peak within +-1.2 % of
     h*f0 (>= 10 dB above the local median), parabolic interpolation; f0_pause = amplitude-weighted
     mean of peak/h (needs >= 3 harmonics). One estimate per pause -> stability across the 30 minutes
     (median, spread, 5-minute medians, linear drift) and the per-pause ratio of the two series.
  6. Where the VOICE sits relative to the drone: praat-parselmouth autocorrelation pitch
     (10 ms step, 120-700 Hz) on the 16 kHz file, voiced frames >= 15 dB above the local drone
     level only; histogram in 20-cent bins; the most used pitches are printed as ratios to both
     drone fundamentals. (Only to relate the drone to the singing; the melody itself is another
     stage's job.)

Outputs (MSV_ROOT/asr):  msv_drone.json  (all numbers printed here; no audio, no images)
Usage:  python fe_06_drone.py [--skip-voice]
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import soundfile as sf

import fe_common as C

NFFT = 2 ** 18
FMAX = 3000.0
A4 = 440.0
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(f: float) -> str:
    midi = 69 + 12 * np.log2(f / A4)
    k = int(round(midi))
    return f"{NOTE_NAMES[k % 12]}{k // 12 - 1} {100 * (midi - k):+.0f} cents (A4=440)"


def cents(a: float, b: float) -> float:
    return float(1200 * np.log2(a / b))


def spectrum(seg: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray]:
    w = np.hanning(len(seg))
    X = np.abs(np.fft.rfft(seg * w, NFFT))
    fr = np.fft.rfftfreq(NFFT, 1 / sr)
    m = fr <= FMAX
    return fr[m], X[m].astype(np.float64)


def parabolic_peak(fr: np.ndarray, mag: np.ndarray, k: int) -> tuple[float, float]:
    if k <= 0 or k >= len(mag) - 1:
        return float(fr[k]), float(mag[k])
    a, b, c = np.log(mag[k - 1] + 1e-20), np.log(mag[k] + 1e-20), np.log(mag[k + 1] + 1e-20)
    den = a - 2 * b + c
    d = 0.5 * (a - c) / den if den != 0 else 0.0
    return float(fr[k] + d * (fr[1] - fr[0])), float(np.exp(b - 0.25 * (a - c) * d))


def find_peaks(fr: np.ndarray, db: np.ndarray, min_db: float, min_sep_hz: float = 6.0, fmin: float = 60.0) -> list[tuple[float, float]]:
    step = fr[1] - fr[0]
    w = int(round(min_sep_hz / step))
    out = []
    k0 = int(fmin / step)
    for k in range(max(k0, w), len(db) - w):
        if db[k] >= min_db and db[k] == db[k - w: k + w + 1].max():
            f, _ = parabolic_peak(fr, 10 ** (db / 20), k)
            out.append((f, float(db[k])))
    return out


def comb_score(fr: np.ndarray, db: np.ndarray, f0: float) -> float:
    h = np.arange(1, int(2500 // f0) + 1)
    on = np.interp(h * f0, fr, db)
    off = np.interp((h + 0.5) * f0, fr, db)
    return float(np.mean(on - off))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-voice", action="store_true")
    a = ap.parse_args()
    A = C.ASR_DIR
    P = json.load(open(os.path.join(A, "msv_pauses.json"), encoding="utf-8"))
    f = sf.SoundFile(C.WAV_48K)
    sr = f.samplerate
    dur = f.frames / sr

    def read(t0: float, t1: float) -> np.ndarray:
        f.seek(int(round(t0 * sr)))
        return f.read(int(round((t1 - t0) * sr)), dtype="float32")

    major = [p for p in P["pauses"] if p["class"] in ("breath", "long")]
    head = [p for p in major if p["startS"] < 1.0]
    tail = [p for p in major if p["endS"] > dur - 1.0]
    mid = [p for p in major if p not in head and p not in tail]

    specs, times, durs = [], [], []
    fr = None
    for p in mid:
        t0, t1 = p["startS"] + 0.04, p["endS"] - 0.04
        if t1 - t0 < 0.2:
            continue
        fr, X = spectrum(read(t0, t1), sr)
        specs.append(X)
        times.append(0.5 * (t0 + t1))
        durs.append(t1 - t0)
    specs = np.array(specs)
    times = np.array(times)
    band = (fr >= 60) & (fr <= FMAX)
    pw = specs ** 2
    pw = pw / pw[:, band].sum(axis=1, keepdims=True)
    avg_db = 10 * np.log10(pw.mean(axis=0) + 1e-30)
    avg_db -= avg_db[band].max()
    out: dict = {"audio": C.WAV_48K, "nPausesUsed": int(len(specs)), "pauseAnalysisDurationS": {"median": float(np.median(durs)), "min": float(np.min(durs)), "total": float(np.sum(durs))},
                 "nfft": NFFT, "binHz": float(fr[1] - fr[0])}

    # ---- 3. harmonic series in the average pause spectrum (two-stage comb search)
    grid = np.arange(60.0, 400.0, 0.02)
    floor = float(np.median(avg_db[band]))

    def search(db: np.ndarray):
        sc = np.array([comb_score(fr, db, g) for g in grid])
        order = np.argsort(-sc)
        cands = []
        for k in order:
            g = float(grid[k])
            if all(abs(cents(g, c[0])) > 50 for c in cands):
                cands.append((g, float(sc[k])))
            if len(cands) == 5:
                break
        return cands

    def mask_series(db: np.ndarray, f0: float) -> np.ndarray:
        out_ = db.copy()
        for h in range(1, int(FMAX // f0) + 1):
            lo, hi = np.searchsorted(fr, h * f0 * 2 ** (-30 / 1200)), np.searchsorted(fr, h * f0 * 2 ** (30 / 1200))
            out_[lo:hi] = floor
        return out_

    c1 = search(avg_db)
    f1 = c1[0][0]
    c2 = search(mask_series(avg_db, f1))
    f2 = c2[0][0]
    c3 = search(mask_series(mask_series(avg_db, f1), f2))
    out["combSearch"] = {
        "range": [60, 400], "stepHz": 0.02,
        "stage1_candidates_f0_scoreDb": [[round(g, 2), round(sc_, 2)] for g, sc_ in c1],
        "stage2_afterMaskingSeries1_candidates_f0_scoreDb": [[round(g, 2), round(sc_, 2)] for g, sc_ in c2],
        "stage3_afterMaskingBoth_candidates_f0_scoreDb": [[round(g, 2), round(sc_, 2)] for g, sc_ in c3],
        "series1Hz": f1, "series2Hz": f2, "ratioHighOverLow": max(f1, f2) / min(f1, f2),
        "ratioVsThreeHalvesCents": cents(max(f1, f2) / min(f1, f2), 1.5),
    }
    print("COMB SEARCH", json.dumps(out["combSearch"]))
    fA, fB = (f1, f2) if f1 < f2 else (f2, f1)      # A = lower series, B = higher series

    # ---- 2/4. peaks of the average spectrum, labelled against both series
    def harm(pf: float, f0: float):
        h = max(1, int(round(pf / f0)))
        return h, cents(pf, h * f0)

    peaks = find_peaks(fr, avg_db, min_db=max(floor + 12.0, -45.0))
    lab = []
    for pf, pdb in sorted(peaks, key=lambda x: -x[1])[:32]:
        hA, cA = harm(pf, fA)
        hB, cB = harm(pf, fB)
        inA, inB = abs(cA) <= 25, abs(cB) <= 25
        lab.append({"hz": round(pf, 2), "dbRelMax": round(pdb, 1),
                    "lowSeriesHarmonic": (hA if inA else None), "lowSeriesCents": (round(cA, 1) if inA else None),
                    "highSeriesHarmonic": (hB if inB else None), "highSeriesCents": (round(cB, 1) if inB else None),
                    "belongsTo": ("both" if inA and inB else "low" if inA else "high" if inB else "neither")})
    lab.sort(key=lambda d: d["hz"])
    out["averagePauseSpectrum"] = {"medianFloorDbRelMax": round(floor, 1), "lowSeriesHz": fA, "highSeriesHz": fB, "peaks": lab}
    print(f"AVERAGE PAUSE SPECTRUM peaks; low series {fA:.2f} Hz, high series {fB:.2f} Hz:")
    for d in lab:
        print(f"   {d['hz']:8.2f} Hz  {d['dbRelMax']:6.1f} dB   low h={d['lowSeriesHarmonic']} ({d['lowSeriesCents']} c)   high h={d['highSeriesHarmonic']} ({d['highSeriesCents']} c)   -> {d['belongsTo']}")

    # ---- 5. per-pause refinement, per series, using harmonics unique to the series
    def strong_unique(which: str, key: str) -> list[int]:
        own = sorted([d for d in lab if d["belongsTo"] == which], key=lambda d: -d["dbRelMax"])[:7]
        return sorted({d[key] for d in own})

    hsA, hsB = strong_unique("low", "lowSeriesHarmonic"), strong_unique("high", "highSeriesHarmonic")
    out["harmonicsUsedForRefinement"] = {"lowSeries": hsA, "highSeries": hsB}

    def refine(X: np.ndarray, f0: float, hs: list[int], frq: np.ndarray = None, need: int = 3):
        frq = fr if frq is None else frq
        est, wts = [], []
        for h in hs:
            lo, hi = np.searchsorted(frq, h * f0 * 0.988), np.searchsorted(frq, h * f0 * 1.012)
            k = lo + int(np.argmax(X[lo:hi]))
            if k in (lo, hi - 1):
                continue                                   # maximum at the edge of the search band: no peak
            pf, pa = parabolic_peak(frq, X, k)
            l2, h2 = np.searchsorted(frq, pf - 40), np.searchsorted(frq, pf + 40)
            if 20 * np.log10(pa / (np.median(X[l2:h2]) + 1e-20)) < 10:
                continue
            est.append(pf / h)
            wts.append(pa)
        if len(est) < need:
            return None
        est, wts = np.array(est), np.array(wts)
        m = float((est * wts).sum() / wts.sum())
        return m, float(np.sqrt(((est - m) ** 2 * wts).sum() / wts.sum())), len(est)

    def series_stats(f0: float, hs: list[int]) -> tuple[dict, dict]:
        per = []
        for X, tt in zip(specs, times):
            r = refine(X, f0, hs)
            if r:
                per.append((tt, r[0], r[1], r[2]))
        per = np.array(per)
        f0s = per[:, 1]
        med = float(np.median(f0s))
        slope, icpt = np.polyfit(per[:, 0], f0s, 1)
        blocks = {}
        for b in range(0, int(dur // 300) + 1):
            sel = f0s[(per[:, 0] >= b * 300) & (per[:, 0] < (b + 1) * 300)]
            if len(sel):
                blocks[f"{b * 5}-{b * 5 + 5}min"] = {"n": int(len(sel)), "medianHz": round(float(np.median(sel)), 3),
                                                     "centsVsOverallMedian": round(cents(float(np.median(sel)), med), 1)}
        st = {
            "nWithEstimate": int(len(per)), "nPausesAnalysed": int(len(specs)),
            "medianF0Hz": med, "meanF0Hz": float(f0s.mean()), "sdHz": float(f0s.std()),
            "p5Hz": float(np.percentile(f0s, 5)), "p25Hz": float(np.percentile(f0s, 25)), "p75Hz": float(np.percentile(f0s, 75)), "p95Hz": float(np.percentile(f0s, 95)),
            "minHz": float(f0s.min()), "maxHz": float(f0s.max()),
            "p5_to_p95_spreadCents": cents(float(np.percentile(f0s, 95)), float(np.percentile(f0s, 5))),
            "iqrCents": cents(float(np.percentile(f0s, 75)), float(np.percentile(f0s, 25))),
            "withinPauseHarmonicDisagreementCents_median": float(np.median(1200 * np.log2(1 + per[:, 2] / per[:, 1]))),
            "linearTrend": {"slopeHzPerMinute": float(slope * 60), "startHz": float(icpt), "endHz": float(icpt + slope * dur),
                            "driftStartToEndCents": cents(float(icpt + slope * dur), float(icpt))},
            "fiveMinuteBlocks": blocks,
            "noteName": note_name(med), "octaveAboveHz": 2 * med, "octaveAboveNote": note_name(2 * med),
        }
        return st, {round(float(tt), 3): float(v) for tt, v in zip(per[:, 0], f0s)}

    stA, mapA = series_stats(fA, hsA)
    stB, mapB = series_stats(fB, hsB)
    out["lowSeries"], out["highSeries"] = stA, stB
    common = sorted(set(mapA) & set(mapB))
    rat = np.array([mapB[k] / mapA[k] for k in common])
    out["ratioHighOverLow_perPause"] = {"n": int(len(rat)), "median": float(np.median(rat)), "p5": float(np.percentile(rat, 5)), "p95": float(np.percentile(rat, 95)),
                                        "medianVsThreeHalvesCents": cents(float(np.median(rat)), 1.5)}
    medA, medB = stA["medianF0Hz"], stB["medianF0Hz"]
    for nm, st in (("LOW SERIES", stA), ("HIGH SERIES", stB)):
        print(nm, json.dumps({k: v for k, v in st.items() if k != "fiveMinuteBlocks"}))
        print("   5-minute blocks:", json.dumps(st["fiveMinuteBlocks"]))
    print("RATIO high/low per pause:", json.dumps(out["ratioHighOverLow_perPause"]))

    # components that belong to neither series: frequency stability across pauses
    unexplained = []
    for d in lab:
        if d["belongsTo"] != "neither":
            continue
        fs_ = []
        for X in specs:
            lo, hi = np.searchsorted(fr, d["hz"] * 0.985), np.searchsorted(fr, d["hz"] * 1.015)
            k = lo + int(np.argmax(X[lo:hi]))
            if k in (lo, hi - 1):
                continue
            pf, pa = parabolic_peak(fr, X, k)
            l2, h2 = np.searchsorted(fr, pf - 40), np.searchsorted(fr, pf + 40)
            if 20 * np.log10(pa / (np.median(X[l2:h2]) + 1e-20)) >= 10:
                fs_.append(pf)
        unexplained.append({"hz": d["hz"], "dbRelMax": d["dbRelMax"], "nPausesWithClearPeak": len(fs_),
                            "medianHz": (round(float(np.median(fs_)), 2) if fs_ else None),
                            "ratioToLowSeries": round(d["hz"] / medA, 4), "ratioToHighSeries": round(d["hz"] / medB, 4)})
    out["componentsInNeitherSeries"] = unexplained
    print("COMPONENTS IN NEITHER SERIES:", json.dumps(unexplained))

    # ---- head / tail of the file
    for name, plist in (("head", head), ("tail", tail)):
        res = None
        if plist:
            p = plist[0]
            # the head begins with digital silence and a fade-in: take the last 2.2 s before the voice enters;
            # the tail fades out: take the first 1.2 s after the voice stops
            t0, t1 = (max(p["startS"], p["endS"] - 2.3), p["endS"] - 0.1) if name == "head" else (p["startS"] + 0.1, min(p["endS"], p["startS"] + 1.3))
            seg = read(t0, t1)
            frq, X = spectrum(seg, sr)
            db = 20 * np.log10(X / X.max() + 1e-20)
            rA, rB = refine(X, fA, hsA, frq), refine(X, fB, hsB, frq)
            pk = sorted(find_peaks(frq, db, min_db=-30.0), key=lambda x: -x[1])[:14]
            rows = []
            for pf, pdb in sorted(pk):
                hA, cA = harm(pf, medA)
                hB, cB = harm(pf, medB)
                rows.append([round(pf, 2), round(pdb, 1), ("low h%d %+.0fc" % (hA, cA)) if abs(cA) <= 25 else None,
                             ("high h%d %+.0fc" % (hB, cB)) if abs(cB) <= 25 else None])
            res = {"segmentS": [round(t0, 2), round(t1, 2)], "rmsDbfs": round(float(10 * np.log10(np.mean(seg ** 2) + 1e-20)), 1),
                   "lowSeriesF0Hz": (rA[0] if rA else None), "lowSeriesCentsVsPauseMedian": (round(cents(rA[0], medA), 1) if rA else None),
                   "lowSeriesHarmonicsFound": (rA[2] if rA else 0),
                   "highSeriesF0Hz": (rB[0] if rB else None), "highSeriesCentsVsPauseMedian": (round(cents(rB[0], medB), 1) if rB else None),
                   "highSeriesHarmonicsFound": (rB[2] if rB else 0),
                   "peaks_hz_db_low_high": rows}
        out[name] = res
        print(name.upper(), json.dumps(res))

    # ---- 6. where the voice sits relative to the series
    if not a.skip_voice:
        import parselmouth
        from scipy.signal import butter, sosfiltfilt

        x, sr16 = sf.read(C.WAV_16K, dtype="float32")
        snd = parselmouth.Sound(x.astype(np.float64), sampling_frequency=sr16)
        pitch = snd.to_pitch_ac(time_step=0.01, pitch_floor=120.0, pitch_ceiling=700.0)
        pv = pitch.selected_array["frequency"]
        pt = pitch.xs()
        # level relative to the local drone level, same definition as fe_05
        import fe_05_pauses as P5
        xf = sosfiltfilt(butter(4, 70, btype="high", fs=sr16, output="sos"), x).astype(np.float32)
        n = (len(xf) - P5.FRAME) // P5.HOP + 1
        cs = np.concatenate([[0.0], np.cumsum(xf.astype(np.float64) ** 2)])
        st_ = np.arange(n) * P5.HOP
        L = 10 * np.log10((cs[st_ + P5.FRAME] - cs[st_]) / P5.FRAME + 1e-12)
        t = (st_ + P5.FRAME / 2) / sr16
        D = P5.local_mode(L, t, P5.FLOOR_HALF_WIN_S)
        rel = np.interp(pt, t, L - D)
        ok = (pv > 0) & (rel >= 15.0)
        v = pv[ok]
        ref = 2 * medB                                    # reference = octave above the higher drone series (= 3 x the lower one)
        c = 1200 * np.log2(v / ref)
        edges = np.arange(-1200, 2400 + 20, 20)
        h, _ = np.histogram(c, bins=edges)
        hs = np.convolve(h, np.ones(3) / 3, mode="same")
        pk = [k for k in range(1, len(hs) - 1) if hs[k] > hs[k - 1] and hs[k] >= hs[k + 1] and hs[k] > 0.15 * hs.max()]
        pk = sorted(pk, key=lambda k: -hs[k])[:8]
        rows = []
        for k in pk:
            cc = edges[k] + 10
            sel = c[(c > cc - 50) & (c < cc + 50)]
            cm = float(np.median(sel))                       # refined centre: median of the frames within +-50 cents of the bin
            hz = ref * 2 ** (cm / 1200)
            rows.append({"centsReTwiceHighSeries": round(cm, 1), "hz": round(float(hz), 1),
                         "ratioToLowSeries": round(float(hz / medA), 3), "ratioToHighSeries": round(float(hz / medB), 3),
                         "shareOfVoicedFramesWithin50c": round(float(len(sel) / len(c)), 3)})
        out["voicePitch"] = {
            "method": "parselmouth to_pitch_ac, 10 ms step, 120-700 Hz, frames >= 15 dB above local drone level",
            "nVoicedFramesUsed": int(ok.sum()), "medianHz": float(np.median(v)), "p5Hz": float(np.percentile(v, 5)), "p95Hz": float(np.percentile(v, 95)),
            "referenceHz_twiceHighSeries": ref,
            "medianRatioToLowSeries": float(np.median(v) / medA), "medianRatioToHighSeries": float(np.median(v) / medB),
            "histogramPeaks": rows,
        }
        print("VOICE PITCH:", json.dumps(out["voicePitch"]))

    json.dump(out, open(os.path.join(A, "msv_drone.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", os.path.join(A, "msv_drone.json"))


if __name__ == "__main__":
    main()
