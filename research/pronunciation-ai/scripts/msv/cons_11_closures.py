"""Consonantal-interval durations from the 2.5 ms band-energy frames, anchored on the aligned vowel onset (nucleusStartS).
Interval = contiguous frames around the deepest dip of the full-band (100-8000 Hz) level in [nuc-0.20, nuc+0.01] that stay below the half-way level
between that minimum and the 90th-percentile level of [dip-0.25, dip+0.20]. Dips shallower than 6 dB are rejected.
Validation 1 (algorithm response): splice test on the band-energy arrays: lengthen each interval by a known 50 ms and re-measure.
Validation 2: dip depth separates stops from approximants (expected). Then: singles vs geminates vs clusters.
Run: python -I cons_11_closures.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
B = np.load(c.OUT + '/bands.npy'); meta = json.load(open(c.OUT + '/bands_meta.json'))
HOP = meta['hop'] / meta['sr']; OFF = meta['centreOffsetS']; bn = list(meta['bands']); jT = bn.index('T')
def sm(v, n=3): return np.convolve(v, np.ones(n) / n, mode='same')
T = sm(B[:, jT])
def at(t): return int(round((t - OFF) / HOP))

def interval(nuc, arr=None, back=0.20, fwd=0.01):
    T_ = T if arr is None else arr
    k0, k1 = at(nuc - back), at(nuc + fwd)
    c0 = k0 + int(np.argmin(T_[k0:k1 + 1]))
    ref = np.percentile(T_[c0 - at(0.25) + at(0): c0 + at(0.2) - at(0) + 1] if False else T_[max(c0 - 100, 0): c0 + 81], 90)
    tmin = T_[c0]
    if ref - tmin < 6: return None
    mid = tmin + 0.5 * (ref - tmin)
    lo = c0
    while lo > 0 and T_[lo - 1] <= mid: lo -= 1
    hi = c0
    while hi < len(T_) - 1 and T_[hi + 1] <= mid: hi += 1
    return {'widthMs': (hi - lo + 1) * HOP * 1000, 'depth': float(ref - tmin), 'c0': c0, 'lo': lo, 'hi': hi, 'endRelNucMs': (OFF + hi * HOP - nuc) * 1000}

def splice_test(a, n=300, add_frames=20, seed=3):
    """Insert add_frames (=50 ms) copies of the interval's central frame values into a copy of T (array-level) and re-measure the width."""
    r = np.random.default_rng(seed); diffs = []
    cand = [x for x in a if x['reliable'] and x['nucleusOk'] and x['nc'] == 1 and x['cons'][0] in 'कचतप' and x['posInGroup'] > 1]
    r.shuffle(cand)
    for x in cand:
        m = interval(x['nucleusStartS'])
        if m is None: continue
        c0 = m['c0']
        # copy local slice and lengthen the dip: duplicate frames lo..hi region centre
        seg0, seg1 = c0 - 100, c0 + 100
        loc = T[seg0:seg1].copy()
        mid_i = c0 - seg0
        ins = np.repeat(loc[mid_i - 1:mid_i + 1].mean(), add_frames)
        new = np.concatenate([loc[:mid_i], ins, loc[mid_i:]])
        tmp = np.concatenate([T[:seg0], new, T[seg1:]])
        # nuc shifts later by the inserted length for the part after the insertion
        m2 = interval(x['nucleusStartS'] + add_frames * HOP, arr=tmp)
        if m2 is None: continue
        diffs.append(m2['widthMs'] - m['widthMs'])
        if len(diffs) >= n: break
    return np.array(diffs)

if __name__ == '__main__':
    a = c.load_aks()
    d = splice_test(a)
    print(f'VALIDATION 1 (splice of +50 ms into the closure, array level): n={len(d)} median recovered increase {np.median(d):.1f} ms, IQR [{np.percentile(d,25):.1f},{np.percentile(d,75):.1f}]')
    CLS = {
     'voiceless stop (k c t p)': lambda x: x['nc'] == 1 and x['cons'][0] in 'कचतप',
     'voiced stop (g j d b)': lambda x: x['nc'] == 1 and x['cons'][0] in 'गजदब',
     'aspirated stop (kh th gh dh bh)': lambda x: x['nc'] == 1 and x['cons'][0] in 'खथघधभछ',
     'nasal (m n N)': lambda x: x['nc'] == 1 and x['cons'][0] in 'मनण',
     'v': lambda x: x['cons'] == ['व'], 'y': lambda x: x['cons'] == ['य'], 'r': lambda x: x['cons'] == ['र'], 'l': lambda x: x['cons'] == ['ल'], 'h': lambda x: x['cons'] == ['ह'],
     'sibilant (s sh S)': lambda x: x['nc'] == 1 and x['cons'][0] in 'शषस',
     'geminate tt': lambda x: x['cons'] == ['त', 'त'], 'geminate nn': lambda x: x['cons'] == ['न', 'न'],
     'geminate dd+dh (द्ध)': lambda x: x['onset'] == 'द्ध',
     'repha + t (र्त)': lambda x: x['onset'] == 'र्त', 'repha + m (र्म)': lambda x: x['onset'] == 'र्म', 'repha + v (र्व)': lambda x: x['onset'] == 'र्व',
     'k+t (क्त)': lambda x: x['onset'] == 'क्त', 'p+t (प्त)': lambda x: x['onset'] == 'प्त', 's+t (स्त)': lambda x: x['onset'] == 'स्त', 'n+t (न्त)': lambda x: x['onset'] == 'न्त', 'n+d (न्द)': lambda x: x['onset'] == 'न्द',
    }
    rows = []; summ = {}
    for name, f in CLS.items():
        for rel in (True, False):
            vals = []; nt = 0
            for x in a:
                if not f(x) or x['posInGroup'] < 2 or x['isGroupFirst'] or not x['nucleusOk']: continue
                if rel and not x['reliable']: continue
                nt += 1
                m = interval(x['nucleusStartS'])
                if m is None: continue
                vals.append(m)
                if (rel and not name.startswith(('geminate', 'repha', 'k+t', 'p+t', 's+t', 'n+t', 'n+d'))) or (not rel and name.startswith(('geminate', 'repha', 'k+t', 'p+t', 's+t', 'n+t', 'n+d'))):
                    rows.append({'cls': name, 'rel': int(x['reliable']), 'ri': x['ri'], 'widthMs': m['widthMs'], 'depth': m['depth'], 'onsetSpanMs': (x['nucleusStartS'] - x['startS']) * 1000})
            w = np.array([v['widthMs'] for v in vals]); dp = np.array([v['depth'] for v in vals])
            summ[f"{name}|{'rel' if rel else 'all'}"] = dict(nTokens=nt, nMeasured=len(vals), medWidth=float(np.median(w)) if len(w) else None, ci=c.boot_ci(w) if len(w) > 2 else None, medDepth=float(np.median(dp)) if len(w) else None)
            print(f"{name:34s} {'reliable' if rel else 'ALL     '} tokens={nt:4d} measured={len(vals):4d} median interval={np.median(w) if len(w) else float('nan'):6.1f} ms CI={tuple(round(q,1) for q in c.boot_ci(w)) if len(w)>2 else None} IQR=[{np.percentile(w,25) if len(w) else float('nan'):.0f},{np.percentile(w,75) if len(w) else float('nan'):.0f}] median depth {np.median(dp) if len(w) else float('nan'):.1f} dB")
    with open(c.OUT + '/closures_tokens.csv', 'w') as f:
        w_ = csv.DictWriter(f, fieldnames=list(rows[0])); w_.writeheader(); w_.writerows(rows)
    json.dump(summ, open(c.OUT + '/closures_summary.json', 'w'), indent=1)
    # comparisons
    def g(name, rel_only=False): return np.array([float(r['widthMs']) for r in rows if r['cls'] == name and (not rel_only or r['rel'] == 1)])
    print('\nCOMPARISONS (interval width; AUC(A>B) with CI)')
    for A, Bn, ro in [('geminate tt', 'voiceless stop (k c t p)', False), ('geminate nn', 'nasal (m n N)', False), ('repha + t (र्त)', 'voiceless stop (k c t p)', True), ('repha + t (र्त)', 'geminate tt', False),
                      ('k+t (क्त)', 'voiceless stop (k c t p)', True), ('n+t (न्त)', 'voiceless stop (k c t p)', True), ('voiceless stop (k c t p)', 'voiced stop (g j d b)', True), ('aspirated stop (kh th gh dh bh)', 'voiced stop (g j d b)', True), ('voiced stop (g j d b)', 'nasal (m n N)', True)]:
        x_, y_ = g(A, ro), g(Bn, ro)
        if len(x_) < 5 or len(y_) < 5: print('  too few', A, Bn); continue
        lo, hi = c.auc_ci(x_, y_)
        print(f'  {A:34s} > {Bn:30s} nA={len(x_):4d} nB={len(y_):4d} medA={np.median(x_):6.1f} medB={np.median(y_):6.1f} AUC={c.auc(x_, y_):.2f} [{lo:.2f},{hi:.2f}]  {"(reliable only)" if ro else "(all tokens)"}')
    # doubling-after-r test: if र्त were recited as r + doubled t, the interval should be near (r single + geminate tt), not near (r single + t single)
    rr = {k: g(k) for k in ['repha + t (र्त)', 'repha + m (र्म)', 'repha + v (र्व)', 'geminate tt', 'geminate nn', 'voiceless stop (k c t p)', 'nasal (m n N)', 'v', 'r']}
    print('\nDOUBLING-AFTER-r TEST (all tokens; widths in ms)')
    for nm, single, gem in [('repha + t (र्त)', 'voiceless stop (k c t p)', 'geminate tt'), ('repha + m (र्म)', 'nasal (m n N)', 'geminate nn')]:
        rs = np.median(g('r', True)); s1 = np.median(g(single, True)); gm = np.median(g(gem))
        obs = rr[nm]
        print(f'  {nm}: n={len(obs)} observed median {np.median(obs):.1f} | predicted r+single = {rs + s1:.1f} | predicted r+geminate = {rs + gm:.1f} | share of tokens >= midpoint of the two predictions ({(rs + s1 + rs + gm) / 2:.1f}): {np.mean(obs >= (rs + s1 + rs + gm) / 2):.2f}')
