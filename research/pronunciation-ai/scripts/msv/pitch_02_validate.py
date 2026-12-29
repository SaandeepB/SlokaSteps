"""pitch_02_validate.py -- validate the two F0 trackers on THIS recording (drone capture, agreement, coverage),
independently re-measure the drone lines, and write a clean voice-F0 track in cents.

Inputs : ml/msv/analysis/pitch/f0_praat.npz, f0_pyin.npz (pitch_01_track.py); align/alignment.json; align/pauses.json.
Outputs: ml/msv/analysis/pitch/validate.json, voice_f0.npz (t, cents_praat, cents_pyin, cents, voiced) -- private.
REF_HZ = 340.0 Hz (= 2 x 170.0 Hz drone line ~ 3 x 113.35 Hz line): the chant's dominant level; cents are relative to it.
Usage: source ml/env.sh; python -I pitch_02_validate.py
"""
import json, os
import numpy as np, soundfile as sf
from scipy.signal import welch

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
PD = os.path.join(ML, "msv/analysis/pitch")
REF_HZ = 340.0
rng = np.random.default_rng(20261221)

def cents(f): 
    out = np.full(len(f), np.nan); m = f > 0; out[m] = 1200 * np.log2(f[m] / REF_HZ); return out

P = np.load(f"{PD}/f0_praat.npz"); Y = np.load(f"{PD}/f0_pyin.npz")
n = min(len(P["t"]), len(Y["t"])); t = P["t"][:n]
fp, fy = P["f0"][:n], Y["f0"][:n]
A = json.load(open(f"{ML}/msv/align/alignment.json")); aks = A["aksharas"]
pa = json.load(open(f"{ML}/msv/align/pauses.json"))["majorPauses"]
grp = {}
for a in aks: grp.setdefault(a["g"], (a["groupStartS"], a["voiceEndS"]))
vreg = np.zeros(n, bool)
for s, e in grp.values(): vreg |= (t >= s) & (t <= e)
inp = np.zeros(n, bool)
for p in pa: inp |= (t >= p["startS"] + .05) & (t <= p["endS"] - .05)
R = {"n_frames": int(n), "frames_in_voice_groups": int(vreg.sum()), "frames_in_major_pauses_(drone only)": int(inp.sum())}
for name, f in (("praat", fp), ("pyin", fy)):
    v = f > 0
    R[name] = {"voiced_share_in_voice_groups": float(v[vreg].mean()), "voiced_share_in_pauses": float(v[inp].mean()),
               "pause_voiced_median_hz": float(np.median(f[inp & v])) if (inp & v).any() else None,
               "pause_voiced_pct5_95_hz": [float(x) for x in np.percentile(f[inp & v], [5, 95])] if (inp & v).sum() > 5 else None}
# agreement inside voice groups
both = vreg & (fp > 0) & (fy > 0)
d = 1200 * np.log2(fy[both] / fp[both])
R["agreement"] = {"frames_both_voiced": int(both.sum()),
                  "share_within_50c": float((np.abs(d) <= 50).mean()), "share_within_25c": float((np.abs(d) <= 25).mean()),
                  "share_octave_off(|d|>1100)": float((np.abs(d) > 1100).mean()),
                  "median_abs_diff_c": float(np.median(np.abs(d))), "p90_abs_diff_c": float(np.percentile(np.abs(d), 90)),
                  "median_signed_pyin_minus_praat_c": float(np.median(d))}
# clean: voiced in both, within 50 cents, in a voice group
ok = both.copy(); ok[both] = np.abs(d) <= 50
cp, cy = cents(fp), cents(fy)
cm = np.where(ok, (cp + cy) / 2, np.nan)
R["clean_voiced_frames"] = int(ok.sum()); R["clean_share_of_voice_group_frames"] = float(ok.sum() / vreg.sum())
# nucleus coverage
nuc = np.zeros(n, bool)
for a in aks:
    if a["nucleusOk"]: nuc |= (t >= a["nucleusStartS"]) & (t < a["nucleusEndS"])
R["nucleus_frames"] = int(nuc.sum()); R["clean_share_of_nucleus_frames"] = float(ok[nuc].mean())
R["praat_voiced_share_of_nucleus"] = float((fp > 0)[nuc].mean()); R["pyin_voiced_share_of_nucleus"] = float((fy > 0)[nuc].mean())
# drone-capture control: is the tracked pitch merely sitting ON a drone harmonic? measure frame-level scatter vs drone line
dr = np.abs(1200 * np.log2(np.where(ok, fp, 1) / 340.0)) <= 8   # within 8 cents of 340 Hz
R["share_clean_frames_within_8c_of_340Hz"] = float(dr[ok].mean())
# independent drone re-measurement: average spectrum of pause audio at 48 kHz
w, sr = sf.read(f"{ML}/msv/audio/msv_48k_mono.wav", dtype="float32")
segs = [w[int((p["startS"] + .05) * sr): int((p["endS"] - .05) * sr)] for p in pa if p["endS"] - p["startS"] > .3]
x = np.concatenate([s for s in segs if len(s) > 4096])
f, pxx = welch(x, fs=sr, nperseg=2 ** 17, noverlap=2 ** 16)   # 0.37 Hz bins
def peak(lo, hi):
    m = (f >= lo) & (f <= hi); i = np.argmax(pxx[m]); k = np.where(m)[0][i]
    # parabolic interpolation on log power
    y0, y1, y2 = np.log(pxx[k - 1: k + 2]); dlt = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)
    return float(f[k] + dlt * (f[1] - f[0]))
R["drone_independent_peaks_hz"] = {"near113": peak(111, 116), "near170": peak(167, 173), "near340": peak(337, 343), "near227": peak(224, 229),
                                   "pause_audio_seconds": float(len(x) / sr)}
R["drone_ratio_170_over_113"] = R["drone_independent_peaks_hz"]["near170"] / R["drone_independent_peaks_hz"]["near113"]
json.dump(R, open(f"{PD}/validate.json", "w"), indent=1)
np.savez_compressed(f"{PD}/voice_f0.npz", t=t, cents=cm, cents_praat=cp, cents_pyin=cy, ok=ok, vreg=vreg, nuc=nuc)
print(json.dumps(R, indent=1))
