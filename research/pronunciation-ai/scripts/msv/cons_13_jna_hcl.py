"""Conjunct ज्ञ and h-clusters (ह्म ह्न ह्य ह्व).
(a) consonantal-interval width/depth and release abruptness vs single ज and other stop+nasal clusters;
(b) palatal-glide cue: F2 at vowel onset minus F2 later in the vowel (validated first on y vs v singles);
(c) order test for h+nasal: where the lowest harmonics-to-noise (breath/aperiodic noise) falls relative to the deepest energy dip; control = bh (closure, then breathy release; order known).
Validation note: a nasal-murmur detector from the L/M band balance FAILED to separate nasals from stop closures (see report), so murmur timing is NOT used.
Run: python -I cons_13_jna_hcl.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, parselmouth
from parselmouth.praat import call
import cons_common as c
import cons_11_closures as c11
y, sr = c.load_audio(); a = c.load_aks()
at = c11.at; HOP = c11.HOP; OFF = c11.OFF
H1 = c11.sm(c11.B[:, c11.bn.index('H1')])
def formants_at(t0, t1):
    i0 = int((t0 - 0.03) * sr); i1 = int((t1 + 0.03) * sr)
    snd = parselmouth.Sound(y[i0:i1].astype(np.float64), sr)
    fm = snd.to_formant_burg(time_step=0.005, max_number_of_formants=5, maximum_formant=5500, window_length=0.025, pre_emphasis_from=50)
    ts = np.arange(0.03, 0.03 + (t1 - t0), 0.005)
    v = [call(fm, 'Get value at time', 2, t, 'Hertz', 'Linear') for t in ts]; v = [q for q in v if np.isfinite(q)]
    return float(np.median(v)) if len(v) >= 3 else None
def f2shift(x):
    n = x['nucleusStartS']
    if x['nucleusEndS'] - n < 0.14: return None
    e = formants_at(n + 0.005, n + 0.035); l = formants_at(n + 0.07, n + 0.12)
    return None if e is None or l is None else e - l
def tok(f, rel=True):
    return [x for x in a if f(x) and (x['reliable'] or not rel) and x['nucleusOk'] and x['posInGroup'] > 1 and not x['isGroupFirst']]
def cmp(label, A, B, key):
    x_ = np.array([r[key] for r in A]); y_ = np.array([r[key] for r in B])
    if len(x_) < 5 or len(y_) < 5: print(f'  {label:44s} {key:9s} nA={len(x_)} nB={len(y_)} too few'); return
    lo, hi = c.auc_ci(x_, y_)
    print(f'  {label:44s} {key:9s} nA={len(x_):4d} nB={len(y_):4d} medA={np.median(x_):7.1f} medB={np.median(y_):7.1f} AUC(A>B)={c.auc(x_, y_):.2f} [{lo:.2f},{hi:.2f}]')
def feats(xs, wantF2=True):
    out = []
    for x in xs:
        m = c11.interval(x['nucleusStartS'])
        if m is None: continue
        k0, k1 = at(x['nucleusStartS'] - 0.10), at(x['nucleusStartS'] + 0.02)
        ab = float(np.max(H1[k0 + 4:k1] - H1[k0:k1 - 4]))
        r = {'width': m['widthMs'], 'depth': m['depth'], 'abruptH1': ab}
        if wantF2:
            s = f2shift(x)
            if s is None: continue
            r['f2shift'] = s
        out.append(r)
    return out
print('--- (b) validation of the F2-onset-shift cue: y vs v singles (a palatal glide should start with a higher F2 than the vowel target)')
Y = feats(tok(lambda x: x['cons'] == ['य'])); V = feats(tok(lambda x: x['cons'] == ['व']))
cmp('y > v', Y, V, 'f2shift')
print('--- (a),(b) ज्ञ')
J = feats(tok(lambda x: 'ज्ञ' in x['onset'], rel=False)); J1 = feats(tok(lambda x: x['cons'] == ['ज'])); JR = feats(tok(lambda x: 'ज्ञ' in x['onset'], rel=True))
SN = feats(tok(lambda x: x['onset'] in ('प्न', 'त्म', 'द्म'), rel=False)); TY = feats(tok(lambda x: x['onset'] in ('त्य', 'व्य', 'न्य', 'स्य'), rel=False)); NS = feats(tok(lambda x: x['onset'] in ('न्त', 'न्द', 'ङ्ग', 'ण्ड'), rel=False))
print('  n: jna all', len(J), 'jna reliable', len(JR), 'single ja', len(J1), 'stop+nasal (pn tm dm)', len(SN), 'C+y (ty vy ny sy)', len(TY), 'nasal+stop', len(NS))
for k in ['width', 'depth', 'abruptH1', 'f2shift']:
    cmp('jna vs single ja', J, J1, k); cmp('jna vs stop+nasal clusters', J, SN, k); cmp('jna vs C+y clusters', J, TY, k); cmp('jna vs nasal+stop clusters', J, NS, k)
for nm, S in [('jna', J), ('ja', J1), ('C+y', TY), ('stop+nasal', SN), ('y', Y), ('v', V)]:
    if S and 'f2shift' in S[0]: print(f'  F2 onset shift median {nm:12s} {np.median([r["f2shift"] for r in S]):7.1f} Hz (n={len(S)})')
print('--- (c) order test h+nasal. Metric: time of the minimum HNR inside the consonant interval minus time of the deepest energy dip (ms); + means noise AFTER the dip')
def hnr_order(x):
    m = c11.interval(x['nucleusStartS'])
    if m is None: return None
    t0 = OFF + m['lo'] * HOP - 0.04; t1 = OFF + m['hi'] * HOP + 0.04
    i0 = int((t0 - 0.05) * sr); i1 = int((t1 + 0.05) * sr)
    snd = parselmouth.Sound(y[i0:i1].astype(np.float64), sr)
    h = snd.to_harmonicity_cc(time_step=0.005, minimum_pitch=100)
    ts = np.arange(max(t0, 0.05 + t0 - t0), 0, 1)  # placeholder
    tt = np.arange(0.05, 0.05 + (t1 - t0), 0.005)
    vals = np.array([call(h, 'Get value at time', t, 'cubic') for t in tt])
    ok = np.isfinite(vals) & (vals > -50)
    if ok.sum() < 5: return None
    jmin = np.argmin(np.where(ok, vals, 1e9))
    t_noise = t0 + (tt[jmin] - 0.05)
    t_dip = OFF + m['c0'] * HOP
    return (t_noise - t_dip) * 1000
res = {}
for nm, f, rel in [('ह्म (h+m)', lambda x: x['onset'] == 'ह्म', True), ('ह्न ह्य ह्व', lambda x: x['onset'] in ('ह्न', 'ह्य', 'ह्व'), True), ('bh (closure then breathy release, known order)', lambda x: x['cons'] == ['भ'], True),
                   ('m single (no noise expected)', lambda x: x['cons'] == ['म'], True), ('h single', lambda x: x['cons'] == ['ह'], True)]:
    d = [q for q in (hnr_order(x) for x in tok(f, rel)) if q is not None]
    d = np.array(d)
    if len(d) < 3: print(f'  {nm}: n={len(d)}'); continue
    res[nm] = d
    print(f'  {nm:50s} n={len(d):4d} median delta {np.median(d):7.1f} ms CI {tuple(round(q,1) for q in c.boot_ci(d))}  share noise AFTER dip {np.mean(d > 0):.2f}')
