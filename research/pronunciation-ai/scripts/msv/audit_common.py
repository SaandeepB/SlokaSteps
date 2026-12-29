"""Shared helpers for the audit_*.py scripts (verification stage, 2026-12-23). Own code; does not import analyst scripts."""
import json, os
import numpy as np
MSV = "/Users/bodas/SlokaSteps/ml/msv"
OUT = MSV + "/verify/audit"
WAV16 = MSV + "/audio/msv_16k_mono.wav"
WAV48 = MSV + "/audio/msv_48k_mono.wav"
SEED = 20261223
os.makedirs(OUT, exist_ok=True)

def load_align():
    a = json.load(open(MSV + "/align/alignment.json"))
    return a["aksharas"]

def load_pauses():
    return json.load(open(MSV + "/align/pauses.json"))

def audio16():
    import soundfile as sf
    x, sr = sf.read(WAV16, dtype="float32")
    assert sr == 16000
    return x

def cluster_boot(values, groups, stat=np.mean, n=2000, seed=SEED, alpha=0.05):
    """Cluster bootstrap (resample groups) CI for stat(values)."""
    rng = np.random.default_rng(seed)
    values = np.asarray(values, float); groups = np.asarray(groups)
    ug = np.unique(groups)
    idx = {g: np.where(groups == g)[0] for g in ug}
    out = []
    for _ in range(n):
        gs = rng.choice(ug, len(ug), replace=True)
        v = np.concatenate([values[idx[g]] for g in gs])
        out.append(stat(v))
    return float(np.percentile(out, 100*alpha/2)), float(np.percentile(out, 100*(1-alpha/2)))

def wilson(k, n, z=1.96):
    if n == 0: return (float('nan'), float('nan'))
    p = k/n; d = 1+z*z/n
    c = (p+z*z/(2*n))/d; h = z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return float(c-h), float(c+h)
