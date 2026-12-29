"""Sibilant frication: detect the frication run near each sibilant onset, average its spectrum (48 kHz), compare श / ष / स.
Frication frames = frames in [startS-0.10, startS+0.08] with L-band >= 10 dB below the window's L maximum (voicing weak) AND HF (3.5-8 kHz) >= floor+6 dB.
Run: python -I cons_07_sibilants.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
B = np.load(c.OUT + '/bands.npy'); meta = json.load(open(c.OUT + '/bands_meta.json'))
HOP = meta['hop'] / meta['sr']; OFF = meta['centreOffsetS']; bn = list(meta['bands']); j = {k: bn.index(k) for k in bn}
def at(t): return int(round((t - OFF) / HOP))
fl = meta['droneFloorDb']
Ffloor = 10 * np.log10(10 ** (fl['H1']['median'] / 10) + 10 ** (fl['H2']['median'] / 10))
F = 10 * np.log10(10 ** (B[:, j['H1']] / 10) + 10 ** (B[:, j['H2']] / 10)); L = B[:, j['L']]
NFFT = 512; SR = 48000; fr = np.fft.rfftfreq(NFFT, 1 / SR); win = np.hanning(NFFT)

def frication(s, pre=0.10, post=0.08, minframes=5):
    k0, k1 = at(s - pre), at(s + post)
    Lw = L[k0:k1 + 1]; Fw = F[k0:k1 + 1]
    m = (Lw <= Lw.max() - 10) & (Fw >= Ffloor + 6)
    # longest run
    best = (0, 0); st = None
    for i, v in enumerate(list(m) + [False]):
        if v and st is None: st = i
        if not v and st is not None:
            if i - st > best[1] - best[0]: best = (st, i)
            st = None
    if best[1] - best[0] < minframes: return None
    return k0 + best[0], k0 + best[1]

_y = {}
def spectrum(y, k0, k1):
    """mean power spectrum over frames k0..k1-1"""
    acc = np.zeros(len(fr))
    for k in range(k0, k1):
        i0 = k * meta['hop']
        acc += np.abs(np.fft.rfft(y[i0:i0 + NFFT] * win)) ** 2
    return acc / (k1 - k0)

def feats(P):
    m = (fr >= 2000) & (fr < 8000)
    f, p = fr[m], P[m]
    cen = float((f * p).sum() / p.sum())
    # smooth log spectrum 500 Hz boxcar, peak
    ps = np.convolve(10 * np.log10(p + 1e-14), np.ones(11) / 11, mode='same')
    pk = float(f[5:-5][np.argmax(ps[5:-5])])
    def band(lo, hi): return 10 * np.log10(P[(fr >= lo) & (fr < hi)].sum() + 1e-14)
    return {'centroid': cen, 'peak': pk, 'e2_3k': band(2000, 3000) - band(2000, 8000), 'e3_4k': band(3000, 4000) - band(2000, 8000),
            'e4_5k': band(4000, 5000) - band(2000, 8000), 'e5_8k': band(5000, 8000) - band(2000, 8000), 'slope': band(5500, 8000) - band(3500, 5500)}

if __name__ == '__main__':
    y, sr = c.load_audio()
    a = c.load_aks(); rows = []; det = {}
    for x in a:
        if x['posInGroup'] < 2 or x['isGroupFirst'] or not x['cons']: continue
        ch = x['cons'][0]
        if x['nc'] == 1 and ch in 'शषस': cls = 'sib'
        elif x['nc'] == 1 and ch in 'मनणवयरल': cls = 'ctl'
        elif x['nc'] >= 2 and ch in 'शषस': cls = 'sibcl'
        elif x['cons'][:2] == ['क', 'ष']: cls = 'ksha'
        else: continue
        r = frication(x['startS'], pre=0.03, post=0.14) if cls == 'ksha' else frication(x['startS'])
        key = cls + ':' + c.ROMAN[ch] + (':rel' if x['reliable'] else ':unrel')
        d = det.setdefault(key, [0, 0]); d[1] += 1
        if r is None: continue
        d[0] += 1
        P = spectrum(y, r[0], r[1])
        ft = feats(P)
        rows.append({'ri': x['ri'], 'cons': c.ROMAN[ch], 'cls': cls, 'onset': x['onset'], 'reliable': int(x['reliable']), 'vowel': x['vowel'], 'prevVowel': a[x['ri'] - 1]['vowel'],
                     'durMs': (r[1] - r[0]) * HOP * 1000, 'hfMinusL': float(F[r[0]:r[1]].mean() - L[r[0]:r[1]].mean()), 'Fmean': float(F[r[0]:r[1]].mean()),
                     'startRelMs': (OFF + r[0] * HOP - x['startS']) * 1000, **ft})
    print('detection (detected, total):', det)
    with open(c.OUT + '/sibilants_tokens.csv', 'w') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    json.dump(det, open(c.OUT + '/sibilants_detection.json', 'w'), indent=1)
