"""v / y / b: release abruptness (max H1+H2... T-band rise over 10 ms in the 100 ms before the vowel onset), dip depth, HF-minus-L in the dip.
Validation: abruptness separates stops (b d g p t k, release) from approximants (l, y, r). Then where v falls.
Run: python -I cons_12_approximants.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
import cons_11_closures as c11
B = c11.B; bn = c11.bn
H1 = c11.sm(B[:, bn.index('H1')]); L = c11.sm(B[:, bn.index('L')]); Tt = c11.T
at = c11.at; HOP = c11.HOP
a = c.load_aks()
def abrupt(x):
    nuc = x['nucleusStartS']
    k0, k1 = at(nuc - 0.10), at(nuc + 0.02)
    st = 4  # 10 ms
    seg = Tt[k0:k1]; seg_h = H1[k0:k1]; seg_l = L[k0:k1]
    return float(np.max(seg[st:] - seg[:-st])), float(np.max(seg_h[st:] - seg_h[:-st]))
rows = []
for x in a:
    if not (x['nc'] == 1 and x['reliable'] and x['nucleusOk'] and x['posInGroup'] > 1 and not x['isGroupFirst']): continue
    ch = x['cons'][0]
    if ch not in 'वयरलबभमनपतकदगज': continue
    m = c11.interval(x['nucleusStartS'])
    if m is None: continue
    ab, abh = abrupt(x)
    rows.append({'cons': c.ROMAN[ch], 'abruptT': ab, 'abruptH1': abh, 'depth': m['depth'], 'width': m['widthMs']})
R = lambda cs: [r for r in rows if r['cons'] in cs]
def col(R_, k): return np.array([r[k] for r in R_])
print('median release abruptness (dB per 10 ms, T band / H1 band) and dip depth, by consonant (reliable single onsets):')
for cs in ['p', 't', 'k', 'b', 'd', 'g', 'bh', 'm', 'v', 'y', 'r', 'l']:
    q = R([cs]); print(f'  {cs:3s} n={len(q):4d} abruptT={np.median(col(q,"abruptT")):5.1f} abruptH1={np.median(col(q,"abruptH1")):5.1f} depth={np.median(col(q,"depth")):5.1f} width={np.median(col(q,"width")):5.1f}')
def cmp(lab, A, Bq, k):
    x_, y_ = col(A, k), col(Bq, k); lo, hi = c.auc_ci(x_, y_)
    print(f'  {lab:46s} {k:9s} nA={len(x_):4d} nB={len(y_):4d} AUC(A>B)={c.auc(x_, y_):.2f} [{lo:.2f},{hi:.2f}]')
print('VALIDATION: stops (b d g p t k) vs approximants (l y r): release abruptness')
for k in ['abruptT', 'abruptH1', 'depth']: cmp('stops > approximants (l y r)', R(['b', 'd', 'g', 'p', 't', 'k']), R(['l', 'y', 'r']), k)
print('TEST: where does v fall?')
for k in ['abruptT', 'abruptH1', 'depth']:
    cmp('v vs b (bilabial stop)', R(['v']), R(['b']), k); cmp('v vs bh', R(['v']), R(['bh']), k); cmp('v vs approximants (l y r)', R(['v']), R(['l', 'y', 'r']), k); cmp('v vs m', R(['v']), R(['m']), k)
# frication in the dip, from sibilants_tokens.csv control rows
sr = list(csv.DictReader(open(c.OUT + '/sibilants_tokens.csv')))
print('HF-minus-L in the voice-weak run (control onsets, reliable) median by consonant: (a labiodental fricative would raise it)')
for cs in ['v', 'y', 'm', 'n', 'r', 'l']:
    q = [float(r['hfMinusL']) for r in sr if r['cls'] == 'ctl' and r['cons'] == cs and r['reliable'] == '1']
    print(f'  {cs}: n={len(q)} median hfMinusL={np.median(q):.2f}')
q1 = np.array([float(r['hfMinusL']) for r in sr if r['cls'] == 'ctl' and r['cons'] == 'v' and r['reliable'] == '1']); q2 = np.array([float(r['hfMinusL']) for r in sr if r['cls'] == 'ctl' and r['cons'] == 'm' and r['reliable'] == '1'])
print('  v vs m hfMinusL AUC', round(c.auc(q1, q2), 2), c.auc_ci(q1, q2))
