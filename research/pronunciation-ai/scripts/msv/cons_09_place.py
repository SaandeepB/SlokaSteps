"""Place of articulation: (A) stop burst spectra (validation on p / t / k, then retroflex vs dental clusters);
(B) formant (F2, F3) tracking validation on vowels, then F3 around retroflex ण vs dental न.
Run: python -I cons_09_place.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, parselmouth
from parselmouth.praat import call
import cons_common as c
import cons_04_stops as s4

y, sr = c.load_audio()
a = c.load_aks()
NFFT = 512; fr = np.fft.rfftfreq(NFFT, 1 / sr); win = np.hanning(NFFT)
HOPS = s4.meta['hop']

def burst_spec(anchor, pre=0.08, post=0.06):
    m = s4.measure({'startS': anchor}, pre=pre, post=post)
    if m is None: return None
    t_b = anchor + m['burstRelS'] / 1000
    k = int(round((t_b - s4.OFF) / s4.HOP))
    acc = np.zeros(len(fr))
    for kk in range(k - 1, k + 3):
        i0 = kk * HOPS
        acc += np.abs(np.fft.rfft(y[i0:i0 + NFFT] * win)) ** 2
    acc /= 4
    mk = (fr >= 1000) & (fr < 8000)
    cen = float((fr[mk] * acc[mk]).sum() / acc[mk].sum())
    ps = np.convolve(10 * np.log10(acc[mk] + 1e-14), np.ones(9) / 9, mode='same')
    pk = float(fr[mk][4:-4][np.argmax(ps[4:-4])])
    def band(lo, hi): return 10 * np.log10(acc[(fr >= lo) & (fr < hi)].sum() + 1e-14)
    return {'burstCentroid': cen, 'burstPeak': pk, 'hiLo': band(4000, 8000) - band(1000, 4000), 'burstLevel': band(1000, 8000), 'closureL': m['closureL']}

out = {}
def cmp(label, A, B, key, tag=''):
    a_ = np.array([r[key] for r in A]); b_ = np.array([r[key] for r in B])
    if len(a_) < 5 or len(b_) < 5:
        print(f'  {label:42s} {key:12s} nA={len(a_)} nB={len(b_)} too few'); return
    au = c.auc(a_, b_); lo, hi = c.auc_ci(a_, b_)
    print(f'  {label:42s} {key:12s} nA={len(a_):4d} nB={len(b_):4d} medA={np.median(a_):8.1f} medB={np.median(b_):8.1f} AUC(A>B)={au:.2f} [{lo:.2f},{hi:.2f}]')
    out[f'{label}|{key}'] = dict(nA=len(a_), nB=len(b_), medA=float(np.median(a_)), medB=float(np.median(b_)), auc=au, aucCI=[lo, hi])

# ---- A. burst spectra
rows = []
for x in a:
    if not x['reliable'] or x['posInGroup'] < 2 or not x['cons']: continue
    cl = x['cons'][-1]
    if c.CINFO[cl][1] != 'stop' or c.CINFO[cl][2] != 0 or c.CINFO[cl][3] != 0 and cl not in 'ठथखछफ': continue
    if x['nc'] == 1: anchor = x['startS']; kind = 'single'
    elif x['nc'] == 2 and x['cons'][0] in 'षसणन' and x['nucleusOk']: anchor = x['nucleusStartS'] - 0.03; kind = 'cluster'
    else: continue
    b = burst_spec(anchor)
    if b: rows.append({'ri': x['ri'], 'kind': kind, 'onset': x['onset'], 'cl': c.ROMAN[cl], 'vowel': x['vowel'], **b})
print('burst rows', len(rows))
R = lambda f: [r for r in rows if f(r)]
print('\nA1 VALIDATION on single voiceless unaspirated stops: labial p vs dental t vs velar k vs palatal c (known: dental/alveolar burst has more high-frequency energy than labial)')
for k in ['burstCentroid', 'hiLo']:
    cmp('t > p (single)', R(lambda r: r['kind'] == 'single' and r['cl'] == 't'), R(lambda r: r['kind'] == 'single' and r['cl'] == 'p'), k)
    cmp('t > k (single)', R(lambda r: r['kind'] == 'single' and r['cl'] == 't'), R(lambda r: r['kind'] == 'single' and r['cl'] == 'k'), k)
    cmp('k > p (single)', R(lambda r: r['kind'] == 'single' and r['cl'] == 'k'), R(lambda r: r['kind'] == 'single' and r['cl'] == 'p'), k)
print('\nA2 TEST retroflex (after ष / ण) vs dental (after स / न) clusters; unaspirated and aspirated pooled by series')
ret = lambda r: r['kind'] == 'cluster' and r['onset'] in ('ष्ट', 'ष्ठ', 'ण्ड', 'ण्ठ')
den = lambda r: r['kind'] == 'cluster' and r['onset'] in ('स्त', 'स्थ', 'न्त', 'न्थ')
for k in ['burstCentroid', 'burstPeak', 'hiLo']:
    cmp('retroflex (ṣṭ ṣṭh) vs dental (st sth nt)', R(lambda r: r['onset'] in ('ष्ट', 'ष्ठ')), R(lambda r: r['onset'] in ('स्त', 'स्थ', 'न्त')), k)
    cmp('ṣṭ vs st (same preceding sibilant series)', R(lambda r: r['onset'] == 'ष्ट'), R(lambda r: r['onset'] == 'स्त'), k)
print('  counts per onset:', {o: len(R(lambda r, o=o: r['onset'] == o)) for o in ['ष्ट', 'ष्ठ', 'स्त', 'स्थ', 'न्त', 'ण्ड']})
with open(c.OUT + '/burst_tokens.csv', 'w') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

# ---- B. formants
def formants(t0, t1, ceil=5500):
    i0 = int((t0 - 0.03) * sr); i1 = int((t1 + 0.03) * sr)
    snd = parselmouth.Sound(y[i0:i1].astype(np.float64), sr)
    fm = snd.to_formant_burg(time_step=0.005, max_number_of_formants=5, maximum_formant=ceil, window_length=0.025, pre_emphasis_from=50)
    ts = np.arange(0.03, 0.03 + (t1 - t0), 0.005)
    res = {}
    for n in (1, 2, 3):
        v = [call(fm, 'Get value at time', n, t, 'Hertz', 'Linear') for t in ts]
        v = [q for q in v if np.isfinite(q)]
        res[f'F{n}'] = float(np.median(v)) if len(v) >= max(3, len(ts) // 2) else None
    return res
print('\nB1 VALIDATION of the formant tracker on vowel nuclei (middle 60 ms, long nuclei only): F2 for i-vowels vs u-vowels vs a-vowels; expected F2: i > a > u')
V = {'i': ['इ', 'ई'], 'u': ['उ', 'ऊ'], 'a': ['अ', 'आ']}
vf = {k: [] for k in V}
for x in a:
    if not (x['reliable'] and x['nucleusOk'] and x['mark'] == '' and x['nucleusEndS'] - x['nucleusStartS'] >= 0.16 and not x['isGroupLast']): continue
    for k, vs in V.items():
        if x['vowel'] in vs and len(vf[k]) < 400:
            t_mid = (x['nucleusStartS'] + x['nucleusEndS']) / 2
            f = formants(t_mid - 0.03, t_mid + 0.03)
            if f['F2'] and f['F3']: vf[k].append(f)
for k in V: print(f'  vowel {k}: n={len(vf[k])} median F1/F2/F3 =', [round(float(np.median([f[q] for f in vf[k]]))) for q in ('F1', 'F2', 'F3')])
cmp('F2 i > a', vf['i'], vf['a'], 'F2'); cmp('F2 a > u', vf['a'], vf['u'], 'F2'); cmp('F2 i > u', vf['i'], vf['u'], 'F2')
print('\nB2 TEST F3 (and F2) after the nasal: ण vs न, preceding and following vowel both a (अ/आ). Window = 20-60 ms after the nasal-to-vowel boundary (nucleusStartS), and 40-0 ms before startS (end of preceding vowel)')
nas = []
for i, x in enumerate(a):
    if not (x['cons'] in (['ण'], ['न']) and x['reliable'] and x['nucleusOk'] and x['vowel'] in ('अ', 'आ') and i > 0 and a[i - 1]['vowel'] in ('अ', 'आ') and a[i - 1]['g'] == x['g'] and a[i - 1]['reliable'] and a[i-1]['coda'] == ''): continue
    post = formants(x['nucleusStartS'] + 0.02, x['nucleusStartS'] + 0.06)
    pre = formants(x['startS'] - 0.06, x['startS'] - 0.02)
    if post['F3'] and pre['F3']:
        nas.append({'cl': 'N' if x['cons'] == ['ण'] else 'n', 'postF3': post['F3'], 'postF2': post['F2'], 'preF3': pre['F3'], 'preF2': pre['F2']})
print('  tokens', len(nas), {k: sum(1 for r in nas if r['cl'] == k) for k in 'Nn'})
for k in ['postF3', 'preF3', 'postF2', 'preF2']:
    cmp('N (retroflex) < n (dental)  [AUC(n>N) shown as A=n]', [r for r in nas if r['cl'] == 'n'], [r for r in nas if r['cl'] == 'N'], k)
json.dump(out, open(c.OUT + '/place_stats.json', 'w'), indent=1)
