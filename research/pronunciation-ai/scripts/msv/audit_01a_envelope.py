"""audit_01a: own syllabic-nucleus detector (band energy envelope), validated by peak count per breath group vs akshara count.
Writes OUT/envelope.npz (5 ms hop). Seed/params at top."""
import sys, json; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
from scipy.ndimage import gaussian_filter1d
import audit_common as C
HOP = 80  # 5 ms
def envelope(x, lo=500, hi=3500, win=400, sigma_ms=15):
    f, t, S = ss.stft(x, 16000, nperseg=win, noverlap=win-HOP, nfft=512, boundary=None, padded=False)
    P = np.abs(S)**2
    m = (f >= lo) & (f <= hi)
    e = 10*np.log10(P[m].sum(0)+1e-12)
    e = gaussian_filter1d(e, sigma_ms/5)
    times = t  # centre of frame
    return times, e
if __name__ == "__main__":
    x = C.audio16()
    t, e = envelope(x)
    np.savez(C.OUT+"/envelope.npz", t=t.astype(np.float32), e=e.astype(np.float32))
    print("frames", len(t), "t0", t[0], "step", t[1]-t[0])
    a = C.load_align()
    # peak detector, validate against per-group counts
    import collections
    G = collections.defaultdict(list)
    for r in a: G[r['g']].append(r)
    for prom in (1.0, 2.0, 3.0, 4.0):
        for dist_ms in (80, 100):
            rat = []
            for g, rs in G.items():
                s, en = rs[0]['groupStartS'], rs[0]['voiceEndS']
                i0, i1 = np.searchsorted(t, s), np.searchsorted(t, en)
                pk, _ = ss.find_peaks(e[i0:i1], prominence=prom, distance=dist_ms//5)
                rat.append(len(pk)/len(rs))
            print(f"prom {prom} dist {dist_ms}: peaks/aksharas per group median {np.median(rat):.2f} p10 {np.percentile(rat,10):.2f} p90 {np.percentile(rat,90):.2f}")
