"""Frame-level acoustic tracks for the vowel/nasal/visarga analysis (stage V).

Reads the 48 kHz mono recording (private, stays under ~/SlokaSteps/ml/msv) and writes
  analysis/vowels/frames.npz
with, on a 10 ms grid: Praat pitch (floor 200, ceiling 600 Hz; used mainly as a voicing indicator),
Praat Burg formants F1-F3 (ceiling 5500 Hz), and STFT band levels (dB, 1024-pt window at 48 kHz).
Run:  source ~/SlokaSteps/ml/env.sh && python -I vowel_01_frames.py
"""
import numpy as np, soundfile as sf, parselmouth, scipy.signal as ss, time
MSV = "/Users/bodas/SlokaSteps/ml/msv"
WAV = MSV + "/audio/msv_48k_mono.wav"
OUT = MSV + "/analysis/vowels/frames.npz"
HOP = 0.01

t0 = time.time()
y, sr = sf.read(WAV, dtype="float64")
assert sr == 48000
print("loaded", len(y) / sr, "s")
snd = parselmouth.Sound(y, sampling_frequency=sr)

pitch = snd.to_pitch_ac(time_step=HOP, pitch_floor=200.0, pitch_ceiling=600.0, very_accurate=False)
f0 = pitch.selected_array["frequency"]            # 0 = unvoiced
tp = pitch.xs()
print("pitch frames", len(tp), "voiced share", (f0 > 0).mean(), time.time() - t0)

fm = snd.to_formant_burg(time_step=HOP, max_number_of_formants=5, maximum_formant=5500.0,
                         window_length=0.03, pre_emphasis_from=50.0)
tf = fm.xs()
F = np.full((len(tf), 3), np.nan)
B = np.full((len(tf), 3), np.nan)
for i, t in enumerate(tf):
    for k in range(3):
        v = fm.get_value_at_time(k + 1, t)
        b = fm.get_bandwidth_at_time(k + 1, t)
        F[i, k] = v; B[i, k] = b
print("formant frames", len(tf), time.time() - t0)

# STFT band levels
nfft = 1024; hop = int(HOP * sr)
f, tt, S = ss.stft(y, fs=sr, window="hann", nperseg=nfft, noverlap=nfft - hop, boundary=None, padded=False)
P = np.abs(S) ** 2 + 1e-14
tt = tt  # frame centres in s
def band(lo, hi):
    m = (f >= lo) & (f < hi)
    return 10 * np.log10(P[m].sum(0))
bands = {"b0_100_600": band(100, 600), "b1_600_3000": band(600, 3000), "b2_3000_5000": band(3000, 5000),
         "b3_5000_8000": band(5000, 8000), "b4_8000_12000": band(8000, 12000), "b_tot_100_8000": band(100, 8000)}
# spectral centroid 3-12 kHz (frication) and 100-4000 centroid
def centroid(lo, hi):
    m = (f >= lo) & (f < hi)
    return (f[m, None] * P[m]).sum(0) / P[m].sum(0)
cen_hi = centroid(3000, 12000)
# nasal-zone measure: energy 200-500 vs 700-1200 (first formant region of oral vowels); computed via bands
bands["n_250_500"] = band(250, 500); bands["n_700_1200"] = band(700, 1200)
np.savez_compressed(OUT, tp=tp, f0=f0, tf=tf, F=F, B=B, tt=tt, cen_hi=cen_hi, **bands)
print("saved", OUT, "STFT frames", len(tt), "elapsed", time.time() - t0)
