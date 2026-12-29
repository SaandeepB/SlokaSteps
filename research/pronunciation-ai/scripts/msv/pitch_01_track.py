"""pitch_01_track.py -- two independent F0 trackers over the whole MSV recording (private study).

Tracker P: Praat autocorrelation (parselmouth to_pitch_ac), 10 ms step, floor 150, ceiling 700 Hz.
Tracker Y: librosa pYIN, 10 ms hop, fmin 150, fmax 700 Hz.
Both on /ml/msv/audio/msv_16k_mono.wav. Output arrays (times, f0, voiced/probability) stay under ml/msv/analysis/pitch.
Usage: source ml/env.sh; python -I pitch_01_track.py [--which praat|pyin|both]
"""
import argparse, os, sys, time
import numpy as np, soundfile as sf

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
WAV = os.path.join(ML, "msv/audio/msv_16k_mono.wav")
OUT = os.path.join(ML, "msv/analysis/pitch")
FMIN, FMAX, HOP = 150.0, 700.0, 0.01

def praat():
    import parselmouth
    snd = parselmouth.Sound(WAV)
    p = snd.to_pitch_ac(time_step=HOP, pitch_floor=FMIN, pitch_ceiling=FMAX, very_accurate=True,
                        silence_threshold=0.03, voicing_threshold=0.45)
    t = p.xs(); f = p.selected_array["frequency"]; st = p.selected_array["strength"]
    np.savez_compressed(os.path.join(OUT, "f0_praat.npz"), t=t, f0=f, strength=st)
    print("praat frames", len(t), "voiced", int((f > 0).sum()))

def pyin():
    import librosa
    y, sr = sf.read(WAV, dtype="float32")
    assert sr == 16000
    hop = int(sr * HOP)
    f0, vflag, vprob = librosa.pyin(y, fmin=FMIN, fmax=FMAX, sr=sr, frame_length=2048, hop_length=hop,
                                    center=True, resolution=0.1)
    t = np.arange(len(f0)) * hop / sr
    f0 = np.where(np.isnan(f0), 0.0, f0)
    np.savez_compressed(os.path.join(OUT, "f0_pyin.npz"), t=t, f0=f0, vflag=vflag, vprob=vprob)
    print("pyin frames", len(t), "voiced", int((f0 > 0).sum()))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--which", default="both")
    a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    if a.which in ("praat", "both"): praat(); print("praat s", time.time() - t0)
    if a.which in ("pyin", "both"): pyin(); print("pyin s", time.time() - t0)
