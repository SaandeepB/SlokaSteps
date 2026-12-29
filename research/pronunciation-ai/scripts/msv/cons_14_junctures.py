"""Word junctures: is a word boundary inside a pada marked by any gap? Compare boundary types, stratified by the next akshara's onset class so that
intrinsic closures (stops) are not mistaken for gaps.
 boundary types (after akshara i, next j=i+1 in the same breath group): word-internal | word-final inside pada | pada-end (same group)
 measures: width (ms) and depth (dB) of the consonantal interval before j's vowel onset (cons_11_closures.interval); 'floor gap' = longest run (ms) in
 [nuc_i+0.03, nuc_j] where the 100-8000 Hz level is within 8 dB of the drone floor (voice truly absent).
 Also: short pauses (0.12-0.30 s) from pauses.json at word boundaries.
Run: python -I cons_14_junctures.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
import cons_11_closures as c11
a = c.load_aks(); P = json.load(open(c.PAUSES))
FLT = json.load(open(c.OUT + '/bands_meta.json'))['droneFloorDb']['T']['median']
T = c11.T; at = c11.at; HOP = c11.HOP
def ncls(x):
    if x['nc'] == 0: return 'vowel-initial'
    ch = x['cons'][0]; pl, mn, vo, asp = c.CINFO[ch]
    if mn == 'stop': return 'stop-voiceless' if vo == 0 else 'stop-voiced'
    return {'nasal': 'nasal', 'approx': 'approximant', 'sibilant': 'sibilant', 'h': 'h'}[mn]
def floor_gap(ti, tj):
    k0, k1 = at(ti), at(tj)
    if k1 - k0 < 3: return 0.0
    m = T[k0:k1 + 1] <= FLT + 8
    best = cur = 0
    for v in m:
        cur = cur + 1 if v else 0; best = max(best, cur)
    return best * HOP * 1000
rows = []
for i in range(len(a) - 1):
    x, y = a[i], a[i + 1]
    if x['g'] != y['g'] or not (x['reliable'] and y['reliable'] and y['nucleusOk'] and x['nucleusOk']) or y['nc'] > 1: continue
    if x['boundaryAfter'] == 'inside-pada': bt = 'word-final inside pada' if x['isWordFinal'] else 'word-internal'
    elif x['boundaryAfter'] == 'pada-end': bt = 'pada-end'
    else: continue
    m = c11.interval(y['nucleusStartS'], back=0.30)
    if m is None: continue
    rows.append({'bt': bt, 'cls': ncls(y), 'width': m['widthMs'], 'depth': m['depth'], 'gap': floor_gap(x['nucleusStartS'] + 0.03, y['nucleusStartS'])})
print('boundaries measured:', len(rows), {b: sum(1 for r in rows if r['bt'] == b) for b in ('word-internal', 'word-final inside pada', 'pada-end')})
def col(R, k): return np.array([r[k] for r in R])
CL = ['vowel-initial', 'nasal', 'approximant', 'stop-voiced', 'h', 'stop-voiceless', 'sibilant']
print('\nMEDIAN interval width ms / depth dB / floor-gap ms, by next-onset class and boundary type (n)')
for cl in CL:
    line = f'{cl:15s}'
    for bt in ('word-internal', 'word-final inside pada', 'pada-end'):
        R = [r for r in rows if r['cls'] == cl and r['bt'] == bt]
        line += f' | {bt[:13]:13s} n={len(R):4d} w={np.median(col(R, "width")) if R else float("nan"):6.1f} d={np.median(col(R, "depth")) if R else float("nan"):5.1f} g={np.median(col(R, "gap")) if R else float("nan"):5.1f}'
    print(line)
print('\nAUC (word-final inside pada > word-internal) within each class, and pooled by averaging class AUCs weighted by min-n')
tot = []
for cl in CL:
    A = [r for r in rows if r['cls'] == cl and r['bt'] == 'word-final inside pada']; B = [r for r in rows if r['cls'] == cl and r['bt'] == 'word-internal']
    if len(A) < 8 or len(B) < 8: continue
    for k in ('width', 'depth', 'gap'):
        lo, hi = c.auc_ci(col(A, k), col(B, k)); au = c.auc(col(A, k), col(B, k))
        print(f'  {cl:15s} {k:6s} nA={len(A):4d} nB={len(B):4d} AUC={au:.2f} [{lo:.2f},{hi:.2f}]')
        if k == 'width': tot.append((au, min(len(A), len(B))))
print('  weighted mean AUC(width) over classes:', round(sum(a_ * n for a_, n in tot) / sum(n for _, n in tot), 3))
print('\nAUC (pada-end > word-final inside pada) within each class')
for cl in CL:
    A = [r for r in rows if r['cls'] == cl and r['bt'] == 'pada-end']; B = [r for r in rows if r['cls'] == cl and r['bt'] == 'word-final inside pada']
    if len(A) < 8 or len(B) < 8: continue
    for k in ('width', 'gap'):
        lo, hi = c.auc_ci(col(A, k), col(B, k)); print(f'  {cl:15s} {k:6s} nA={len(A):4d} nB={len(B):4d} medA={np.median(col(A,k)):6.1f} medB={np.median(col(B,k)):6.1f} AUC={c.auc(col(A, k), col(B, k)):.2f} [{lo:.2f},{hi:.2f}]')
# floor gaps share >= 40 ms
print('\nShare of boundaries with a drone-floor gap >= 40 ms (voice truly absent), by type, non-stop/sibilant next onsets only')
for bt in ('word-internal', 'word-final inside pada', 'pada-end'):
    R = [r for r in rows if r['bt'] == bt and r['cls'] in ('vowel-initial', 'nasal', 'approximant', 'stop-voiced', 'h')]
    print(f'  {bt:24s} n={len(R)} share>=40ms: {np.mean(col(R, "gap") >= 40):.3f}')
# short pauses from pauses.json
sp = P['shortPauses']
n_in = [s for s in sp if s.get('boundaryType') == 'inside-pada']
print('\nshort pauses (0.12-0.30 s) in the pause file:', len(sp), 'by boundaryType:', {t: sum(1 for s in sp if s.get('boundaryType') == t) for t in set(s.get('boundaryType') for s in sp)})
print('  inside-pada short pauses followed by a word boundary:', sum(1 for s in n_in if s.get('followedByWordBoundary')), 'of', len(n_in))
wb_inside = sum(1 for i in range(len(a) - 1) if a[i]['g'] == a[i + 1]['g'] and a[i]['boundaryAfter'] == 'inside-pada' and a[i]['isWordFinal'])
print('  word boundaries inside padas (same group):', wb_inside, '-> share with a short pause:', round(sum(1 for s in n_in if s.get('followedByWordBoundary')) / wb_inside, 4))
# ASR-only sandhi / spelling realisation hint
from collections import Counter
cnt = Counter()
for x in a:
    pos = 'word-final' if x['isWordFinal'] else 'non-final'
    cnt[(pos, x['decodeMatch'])] += 1
for pos in ('word-final', 'non-final'):
    tot_ = sum(v for (p, m), v in cnt.items() if p == pos)
    print(f'  ASR decode match at {pos}: ' + ', '.join(f'{m} {100*cnt[(pos,m)]/tot_:.1f}%' for m in ('exact', 'near', 'sub', 'del')) + f' (n={tot_})')
