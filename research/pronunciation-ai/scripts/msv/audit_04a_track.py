"""audit_04a: own pitch tracks. (1) librosa.pyin fmin 200 fmax 700 (64 ms frame, 10 ms hop); (2) Praat via parselmouth to_pitch_ac, floor 200, ceiling 700,
voicing threshold 0.5, 10 ms step. Saves OUT/f0_pyin.npz, f0_praat.npz (time grid = frame_centre). Both on the 16 kHz file."""
import sys, time; sys.path.insert(0, '.')
import numpy as np, librosa, parselmouth
import audit_common as C
x = C.audio16(); sr = 16000
which = sys.argv[1] if len(sys.argv) > 1 else "both"
if which in ("praat", "both"):
    t0 = time.time(); snd = parselmouth.Sound(x.astype(np.float64), sr)
    pi = snd.to_pitch_ac(time_step=0.01, pitch_floor=200, pitch_ceiling=700, voicing_threshold=0.5, silence_threshold=0.03, octave_cost=0.05, octave_jump_cost=0.8, voiced_unvoiced_cost=0.2, very_accurate=False)
    f = pi.selected_array['frequency']; tt = pi.xs()
    np.savez(C.OUT+"/f0_praat.npz", t=tt, f0=f, strength=pi.selected_array['strength'] if 'strength' in pi.selected_array.dtype.names else np.zeros_like(f))
    print("praat", len(f), "voiced frac", (f > 0).mean(), round(time.time()-t0), "s", flush=True)
if which in ("pyin", "both"):
    t0 = time.time()
    f0, vf, vp = librosa.pyin(x, fmin=200, fmax=700, sr=sr, frame_length=1024, hop_length=160, center=True, fill_na=0.0)
    tt = np.arange(len(f0))*160/sr
    np.savez(C.OUT+"/f0_pyin.npz", t=tt, f0=np.where(vf, f0, 0.0), vp=vp)
    print("pyin", len(f0), "voiced frac", vf.mean(), round(time.time()-t0), "s", flush=True)
