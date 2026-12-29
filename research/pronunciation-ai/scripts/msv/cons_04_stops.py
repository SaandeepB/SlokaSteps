"""Stops: closure / burst / voicing-onset measures on single-consonant onset stops, with validation on the voiced-vs-voiceless contrast.
Measures (all from the 2.5 ms band-energy frames; see cons_02_features.py):
  closureL   : L-band (100-1000 Hz) level at the closure minimum minus the drone floor (dB)  -> voicing during closure
  vot        : ms from burst (first H1 rise of >= 6 dB over the closure minimum) to voicing onset (L passes half-way between closure minimum and plateau)
  asp_ratio  : mean(H1) - mean(L) in 10-50 ms after burst, relative to the same difference in the vowel plateau (dB)  -> noise-vs-voicing balance
Writes per-token table (private) and prints summary. Run: python -I cons_04_stops.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c

B = np.load(c.OUT + '/bands.npy'); meta = json.load(open(c.OUT + '/bands_meta.json'))
HOP = meta['hop'] / meta['sr']; OFF = meta['centreOffsetS']; bn = list(meta['bands'])
j = {k: bn.index(k) for k in bn}
def sm(v, n=3): return np.convolve(v, np.ones(n) / n, mode='same')
Bs = np.stack([sm(B[:, i]) for i in range(B.shape[1])], 1)
def at(t): return int(round((t - OFF) / HOP))
FL = meta['droneFloorDb']['L']['median']

def measure(x, pre=0.08, post=0.06):
    s = x['startS']
    k0, k1 = at(s - pre), at(s + post)
    T = Bs[:, j['T']]; L = Bs[:, j['L']]; H1 = Bs[:, j['H1']]; H2 = Bs[:, j['H2']]
    c0 = k0 + int(np.argmin(T[k0:k1 + 1]))
    kp = at(B_t(c0) + 0.16)
    plateauL = np.percentile(L[c0 + 2:kp], 90)
    if plateauL - L[c0] < 8: return None
    # burst: first frame after c0 with H1 rise >= 6 dB over its closure minimum (min within +-20 ms of c0)
    h0 = H1[max(c0 - 8, 0):c0 + 9].min()
    f = c0
    while f < kp and H1[f] < h0 + 6: f += 1
    if f >= kp: return None
    burst = f
    thr = L[c0] + 0.5 * (plateauL - L[c0])
    v = c0
    while v < kp and L[v] < thr: v += 1
    if v >= kp: return None
    # aspiration balance in 10-50 ms after burst vs vowel plateau
    a0, a1 = burst + 4, burst + 20
    pl0, pl1 = v + 8, v + 24
    if pl1 >= len(L): return None
    asp = (H1[a0:a1].mean() - L[a0:a1].mean()) - (H1[pl0:pl1].mean() - L[pl0:pl1].mean())
    # closure start: last frame before c0 where T is above the half-way level between T[c0] and the previous vowel level
    pv = T[max(c0 - at(0.15) + at(0), 0): max(c0 - 20, 1)]
    return {'closureL': float(L[c0] - FL), 'vot': float((v - burst) * HOP * 1000), 'burstRelS': float((B_t(burst) - s) * 1000),
            'voicingRelS': float((B_t(v) - s) * 1000), 'aspRatio': float(asp), 'dip': float(plateauL - L[c0]), 'c0RelS': float((B_t(c0) - s) * 1000)}
def B_t(k): return OFF + k * HOP

if __name__ == '__main__':
    a = c.load_aks()
    rows = []; excl = 0; ntok = 0
    for i, x in enumerate(a):
        if x['nc'] != 1 or c.CINFO[x['cons'][0]][1] != 'stop': continue
        if x['posInGroup'] < 2 or x['isGroupFirst']: continue
        ntok += 1
        m = measure(x)
        if m is None: excl += 1; continue
        ch = x['cons'][0]; pl, mn, vo, asp = c.CINFO[ch]
        rows.append({'ri': x['ri'], 'cons': c.ROMAN[ch], 'place': pl, 'voiced': vo, 'aspSeries': asp, 'reliable': int(x['reliable']), 'vowel': x['vowel'], 'startS': x['startS'], **m})
    print('stop tokens (single onset, not group-first):', ntok, 'measured:', len(rows), 'excluded (no clear closure dip or no burst/voicing found):', excl)
    with open(c.OUT + '/stops_tokens.csv', 'w') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
