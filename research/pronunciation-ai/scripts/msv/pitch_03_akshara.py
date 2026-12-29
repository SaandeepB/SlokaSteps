"""pitch_03_akshara.py -- per-akshara pitch (vowel nucleus) from the clean voice track; pitch-set histogram; drift.

Per akshara (alignment.json, nucleusOk): cents re 340 Hz of
  mid   = median of clean frames in the central part of the nucleus (fractions 0.25..0.75 of nucleusStartS..nucleusEndS)
  early = median over 0.0..0.33, late = median over 0.67..1.0   (for within-syllable movement)
  slope = least-squares slope (cents/s) over the nucleus with >= 8 clean frames, rng = p90-p10 of cents in the nucleus.
mid needs >= 3 clean frames. 'praatMid' is the same from the Praat track alone (sensitivity).
Outputs (private, under ml/msv/analysis/pitch): akshara_pitch.json (per akshara), pitch_set.json (levels, drift).
Usage: source ml/env.sh; python -I pitch_03_akshara.py
"""
import json, os
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
V = np.load(f"{PD}/voice_f0.npz"); t = V["t"]; cm = V["cents"]; cp = V["cents_praat"]; cy = V["cents_pyin"]
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]
dt = 0.01

def seg(arr, s, e):
    i0 = int(np.ceil(s / dt - 1e-9)); i1 = int(np.ceil(e / dt - 1e-9))
    x = arr[i0:i1]; return x[~np.isnan(x)]

rows = []
for a in A:
    r = {"ri": a["ri"], "ok": False}
    if a["nucleusOk"] and a["nucleusStartS"] is not None:
        s, e = a["nucleusStartS"], a["nucleusEndS"]; L = e - s
        r["nucDur"] = L
        m = seg(cm, s + .25 * L, s + .75 * L); mp = seg(cp, s + .25 * L, s + .75 * L)
        r["nMid"] = int(len(m))
        if len(m) >= 3:
            r["mid"] = float(np.median(m)); r["ok"] = True
        if len(mp) >= 3: r["praatMid"] = float(np.median(mp))
        for nm, lo, hi in (("early", 0, .33), ("late", .67, 1.0)):
            x = seg(cm, s + lo * L, s + hi * L)
            if len(x) >= 2: r[nm] = float(np.median(x))
        full = cm[int(np.ceil(s / dt)): int(np.ceil(e / dt))]; tt = t[int(np.ceil(s / dt)): int(np.ceil(e / dt))]
        g = ~np.isnan(full)
        if g.sum() >= 8:
            r["slope"] = float(np.polyfit(tt[g], full[g], 1)[0]); r["rng"] = float(np.percentile(full[g], 90) - np.percentile(full[g], 10))
            r["nFull"] = int(g.sum())
            gp = ~np.isnan(cp[int(np.ceil(s / dt)): int(np.ceil(e / dt))])
            fp_ = cp[int(np.ceil(s / dt)): int(np.ceil(e / dt))]
            if gp.sum() >= 8: r["slopePraat"] = float(np.polyfit(tt[gp], fp_[gp], 1)[0]); r["rngPraat"] = float(np.percentile(fp_[gp], 90) - np.percentile(fp_[gp], 10))
            gy = ~np.isnan(cy[int(np.ceil(s / dt)): int(np.ceil(e / dt))])
            fy_ = cy[int(np.ceil(s / dt)): int(np.ceil(e / dt))]
            if gy.sum() >= 8: r["slopePyin"] = float(np.polyfit(tt[gy], fy_[gy], 1)[0]); r["rngPyin"] = float(np.percentile(fy_[gy], 90) - np.percentile(fy_[gy], 10))
    rows.append(r)
json.dump(rows, open(f"{PD}/akshara_pitch.json", "w"))
ok = [r for r in rows if r["ok"]]; print("aksharas", len(rows), "with mid pitch", len(ok), f"{len(ok)/len(rows):.3f}")
rel = {a["ri"]: a for a in A}
mid = np.array([r["mid"] for r in ok]); rel_ok = np.array([rel[r["ri"]]["reliable"] for r in ok])
print("reliable subset", int(rel_ok.sum()))

def levels(x, label):
    # histogram in 5-cent bins, Gaussian-smoothed (sigma 10 cents); peaks with prominence >= 2% of max
    edges = np.arange(-1300, 400, 5.0); h, _ = np.histogram(x, bins=edges); c = (edges[:-1] + edges[1:]) / 2
    hs = gaussian_filter1d(h.astype(float), 2.0)
    pk, pr = find_peaks(hs, prominence=0.02 * hs.max())
    out = []
    for i in pk:
        lo, hi = c[i] - 40, c[i] + 40; s = x[(x >= lo) & (x <= hi)]
        out.append({"centre_cents": float(c[i]), "share_within_pm40": float(len(s) / len(x)), "n": int(len(s)), "median": float(np.median(s)) if len(s) else None})
    return {"label": label, "n": int(len(x)), "peaks": out}

R = {"all_with_pitch": levels(mid, "all aksharas with pitch"), "reliable_only": levels(mid[rel_ok], "reliable aksharas"),
     "percentiles_all_5_25_50_75_95": [float(v) for v in np.percentile(mid, [5, 25, 50, 75, 95])],
     "percentiles_all_1_99": [float(v) for v in np.percentile(mid, [1, 99])]}
# frame-level histogram over nuclei, for reference
nuc = V["nuc"]; fr = cm[nuc & ~np.isnan(cm)]; R["frame_level_nucleus"] = levels(fr, "clean nucleus frames")
# drift: time-block medians of the dominant cluster (cluster nearest 0 cents, +-60) and of all
tt = np.array([(rel[r["ri"]]["nucleusStartS"]) for r in ok])
blocks = []
for b0 in range(0, 1800, 300):
    m = (tt >= b0) & (tt < b0 + 300)
    if m.sum() < 20: continue
    x = mid[m]; main = x[(x > -60) & (x < 40)]
    lo = x[(x > -260) & (x < -140)]; hi = x[(x > 30) & (x < 120)]
    blocks.append({"block": f"{b0}-{b0+300}s", "n": int(m.sum()), "median_main_cluster": float(np.median(main)), "n_main": int(len(main)),
                   "median_lower_cluster": float(np.median(lo)), "median_upper_cluster": float(np.median(hi))})
R["drift_5min_blocks"] = blocks
main_all = mid[(mid > -60) & (mid < 40)]; tm = tt[(mid > -60) & (mid < 40)]
R["main_cluster_drift_cents_per_30min_linear"] = float(np.polyfit(tm, main_all, 1)[0] * 1785.84)
# bootstrap CI of drift slope
rng = np.random.default_rng(20261221); sl = []
for _ in range(500):
    i = rng.integers(0, len(tm), len(tm)); sl.append(np.polyfit(tm[i], main_all[i], 1)[0] * 1785.84)
R["main_cluster_drift_ci95"] = [float(np.percentile(sl, 2.5)), float(np.percentile(sl, 97.5))]
# span
R["span_cents_p1_p99"] = R["percentiles_all_1_99"]
json.dump(R, open(f"{PD}/pitch_set.json", "w"), indent=1); print(json.dumps(R, indent=1))
