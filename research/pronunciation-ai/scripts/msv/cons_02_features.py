"""Frame-level band energies of the 48 kHz recording (2.5 ms hop, 512-sample Hann window) and the drone floor.
Outputs (private) in MSV/analysis/consonants: bands.npy (frames x nb, dB re full-scale power), bands_meta.json.
Run: source /Users/bodas/SlokaSteps/ml/env.sh; python -I cons_02_features.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c

HOP = 120; NFFT = 512; SR = 48000
BANDS = {'L': (100, 1000), 'M': (1000, 3500), 'H1': (3500, 5500), 'H2': (5500, 8000), 'LL': (100, 400), 'T': (100, 8000)}

def main():
    y, sr = c.load_audio()
    win = np.hanning(NFFT).astype(np.float32)
    nfr = (len(y) - NFFT) // HOP + 1
    freqs = np.fft.rfftfreq(NFFT, 1 / SR)
    masks = {k: (freqs >= lo) & (freqs < hi) for k, (lo, hi) in BANDS.items()}
    out = np.zeros((nfr, len(BANDS)), np.float32)
    CH = 20000
    for s in range(0, nfr, CH):
        e = min(nfr, s + CH)
        idx = (np.arange(s, e)[:, None] * HOP + np.arange(NFFT)[None, :])
        fr = y[idx] * win
        P = np.abs(np.fft.rfft(fr, axis=1)) ** 2 / (win ** 2).sum()
        for j, k in enumerate(BANDS):
            out[s:e, j] = 10 * np.log10(P[:, masks[k]].sum(1) + 1e-14)
    np.save(c.OUT + '/bands.npy', out)
    meta = {'hop': HOP, 'nfft': NFFT, 'sr': SR, 'bands': BANDS, 'frames': int(nfr), 'centreOffsetS': NFFT / 2 / SR}
    # drone floor: bands inside major pauses (interior, 60 ms trimmed each side)
    P = json.load(open(c.PAUSES))['majorPauses']
    tc = (np.arange(nfr) * HOP + NFFT / 2) / SR
    floor = {k: [] for k in BANDS}
    nused = 0
    for p in P:
        if p['durationS'] < 0.25: continue
        m = (tc > p['startS'] + 0.06) & (tc < p['endS'] - 0.06)
        if m.sum() < 5: continue
        nused += 1
        for j, k in enumerate(BANDS): floor[k].append(np.median(out[m, j]))
    meta['droneFloorDb'] = {k: {'median': float(np.median(v)), 'p10': float(np.percentile(v, 10)), 'p90': float(np.percentile(v, 90))} for k, v in floor.items()}
    meta['nPausesUsed'] = nused
    # typical voiced vowel level for comparison: nucleus spans of reliable aksharas
    a = c.load_aks()
    vl = {k: [] for k in BANDS}
    for x in a:
        if x['reliable'] and x['nucleusOk'] and x['nucleusEndS'] - x['nucleusStartS'] > 0.12 and not x['isGroupLast']:
            m = (tc > x['nucleusStartS'] + 0.03) & (tc < x['nucleusEndS'] - 0.03)
            if m.sum() > 3:
                for j, k in enumerate(BANDS): vl[k].append(np.median(out[m, j]))
    meta['vowelNucleusDb'] = {k: {'median': float(np.median(v)), 'p10': float(np.percentile(v, 10)), 'p90': float(np.percentile(v, 90)), 'n': len(v)} for k, v in vl.items()}
    json.dump(meta, open(c.OUT + '/bands_meta.json', 'w'), indent=1)
    for k in BANDS: print(k, 'drone floor', meta['droneFloorDb'][k], 'vowel', meta['vowelNucleusDb'][k])
    print('pauses used', nused, 'frames', nfr)

if __name__ == '__main__':
    main()
