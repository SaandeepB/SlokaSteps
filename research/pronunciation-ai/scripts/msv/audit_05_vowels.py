"""audit_05: V-01, V-02, V-05, V-06, V-09, V-13, V-19(not run) re-measured with own code.
 A: long/short nucleus ratio (aligned nuclei) + GROUP-LEVEL regression ratio (independent of intra-group aligner splits)
 B: word-final a vs medial a: aligned nucleus and own Praat-voicing (validated against voiceless sibilant spans)
 C: inline visarga: aligned nucleus lengthening vs matched controls AND own voiceless-run length (Praat voicing)
 D: anusvara: own low-band murmur feature validated on true nasal consonants, then anusvara tail vs matched controls."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
from scipy import stats
import audit_common as C
a = C.load_align(); byri = {r['ri']: r for r in a}
pr = np.load(C.OUT+"/f0_praat.npz"); tt = pr['t']; vo = pr['f0'] > 0
rng = np.random.default_rng(C.SEED)
out = {}
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
def nuc(r): return r['nucleusEndS']-r['nucleusStartS'] if r['nucleusOk'] else np.nan
def boot_diff(x, gx, y, gy, fn=np.mean, n=1000):
    x, y = np.array(x), np.array(y); gx, gy = np.array(gx), np.array(gy); ug = np.unique(np.concatenate([gx, gy]))
    ix = {g: np.where(gx == g)[0] for g in ug}; iy = {g: np.where(gy == g)[0] for g in ug}; res = []
    for _ in range(n):
        gs = rng.choice(ug, len(ug)); xs = np.concatenate([x[ix[g]] for g in gs]); ys = np.concatenate([y[iy[g]] for g in gs])
        if len(xs) and len(ys): res.append(fn(xs)-fn(ys))
    return float(np.percentile(res, 2.5)), float(np.percentile(res, 97.5))
def ratio_boot(x, gx, y, gy, n=1000):
    x, y = np.array(x), np.array(y); gx, gy = np.array(gx), np.array(gy); ug = np.unique(np.concatenate([gx, gy]))
    ix = {g: np.where(gx == g)[0] for g in ug}; iy = {g: np.where(gy == g)[0] for g in ug}; res = []
    for _ in range(n):
        gs = rng.choice(ug, len(ug)); xs = np.concatenate([x[ix[g]] for g in gs]); ys = np.concatenate([y[iy[g]] for g in gs]); res.append(xs.mean()/ys.mean())
    return [float(np.percentile(res, 2.5)), float(np.percentile(res, 97.5))]
# ---- A
def ok_body(r): return r['durationReliable'] and r['nucleusOk'] and not r['isGroupLast'] and not r['isPadaFinal'] and not r['mark'] and r['followCons'] < 2 and not r['extraMetrical']
pairs = {"aa/a": ('आ', 'अ'), "ii/i": ('ई', 'इ'), "uu/u": ('ऊ', 'उ')}
A = {}
for k, (lv, sv) in pairs.items():
    L = [r for r in a if ok_body(r) and r['vowel'] == lv]; S = [r for r in a if ok_body(r) and r['vowel'] == sv]
    A[k] = {"nLong": len(L), "nShort": len(S), "ratio_mean": float(np.mean([nuc(r) for r in L])/np.mean([nuc(r) for r in S])),
            "ci": ratio_boot([nuc(r) for r in L], [r['g'] for r in L], [nuc(r) for r in S], [r['g'] for r in S]),
            "median_ms": [1000*float(np.median([nuc(r) for r in L])), 1000*float(np.median([nuc(r) for r in S]))]}
for nm, vs in (("e", 'ए'), ("o", 'ओ'), ("ai", 'ऐ'), ("au", 'औ')):
    R_ = [r for r in a if ok_body(r) and r['vowel'] == vs]; A[nm] = {"n": len(R_), "median_ms": 1000*float(np.median([nuc(r) for r in R_]))}
A['aa_median_ms'] = A['aa/a']['median_ms'][0]
# vv ratios (vowel onset -> next vowel onset)
for k, (lv, sv) in pairs.items():
    L = [r['vowelIoiS'] for r in a if ok_body(r) and r['vowel'] == lv and r['vowelIoiS']]; S = [r['vowelIoiS'] for r in a if ok_body(r) and r['vowel'] == sv and r['vowelIoiS']]
    A[k]['vv_ratio'] = float(np.mean(L)/np.mean(S))
# group-level: T(first->last onset of group) = sum over body aksharas of class costs; classes: shortOpen(laghu), longOpen, shortConj, anusvara, visarga, other
def cls(r):
    if r['weight'] == 'laghu': return 0
    wr = r['weightReason']
    return {'long-vowel': 1, 'conjunct-follows': 2, 'anusvara': 3, 'visarga': 4}.get(wr, 5)
rows = []
for g, rs in G.items():
    if len(rs) >= 12 and rs[0]['kind'] == 'verse' and rs[0]['metre'] == 'anushtubh' and not any(r['extraMetrical'] for r in rs):
        body = rs[:-1]; cnt = np.zeros(6)
        for r in body: cnt[cls(r)] += 1
        rows.append((cnt, rs[-1]['startS']-rs[0]['startS'], g))
X = np.array([r[0] for r in rows]); y = np.array([r[1] for r in rows]); gg = np.array([r[2] for r in rows])
def fitX(X, y):
    X2 = X.copy(); return np.linalg.lstsq(X2, y, rcond=None)[0]
w = fitX(X, y); bs = []
for _ in range(1500):
    i = rng.integers(0, len(y), len(y)); ww = fitX(X[i], y[i]); bs.append([ww[1]/ww[0], ww[2]/ww[0], ww[3]/ww[0], ww[4]/ww[0]])
A['groupLevelRegression'] = {"nGroups": len(y), "classes": "0 laghu,1 long vowel open,2 short+conjunct,3 anusvara,4 visarga,5 other guru",
    "cost_ms": [1000*float(x) for x in w], "longOpen_over_laghu": float(w[1]/w[0]), "ci_longOpen_over_laghu": [float(np.percentile(np.array(bs)[:, 0], 2.5)), float(np.percentile(np.array(bs)[:, 0], 97.5))],
    "shortConj_over_laghu": float(w[2]/w[0]), "ci_shortConj": [float(np.percentile(np.array(bs)[:, 1], 2.5)), float(np.percentile(np.array(bs)[:, 1], 97.5))],
    "anusvara_over_laghu": float(w[3]/w[0]), "visarga_over_laghu": float(w[4]/w[0]), "nPerClassMean": [float(x) for x in X.mean(0)]}
out['A_vowel_length'] = A
# ---- B final a vs medial a
def voiced_share(s, e_):
    i0, i1 = np.searchsorted(tt, s), np.searchsorted(tt, e_)
    return float(vo[i0:i1].mean()) if i1 > i0 else np.nan
fin = [r for r in a if r['vowel'] == 'अ' and r['isWordFinal'] and not r['mark'] and not r['coda'] and r['durationReliable'] and r['nucleusOk'] and not r['isGroupLast'] and not r['isPadaFinal'] and r['followCons'] < 2]
med = [r for r in a if r['vowel'] == 'अ' and not r['isWordFinal'] and not r['mark'] and not r['coda'] and r['durationReliable'] and r['nucleusOk'] and not r['isGroupLast'] and not r['isPadaFinal'] and r['followCons'] < 2]
B = {"nFinal": len(fin), "nMedial": len(med), "median_nuc_ms": [1000*float(np.median([nuc(r) for r in fin])), 1000*float(np.median([nuc(r) for r in med]))],
     "mean_nuc_ms": [1000*float(np.mean([nuc(r) for r in fin])), 1000*float(np.mean([nuc(r) for r in med]))],
     "mean_diff_ci_ms": [1000*x for x in boot_diff([nuc(r) for r in fin], [r['g'] for r in fin], [nuc(r) for r in med], [r['g'] for r in med])]}
# vowel-onset IOI (does not depend on cluster split) for same sets
B['vv_mean_ms'] = [1000*float(np.mean([r['vowelIoiS'] for r in fin if r['vowelIoiS']])), 1000*float(np.mean([r['vowelIoiS'] for r in med if r['vowelIoiS']]))]
def crit(s, e_):  # own 'voiced vowel present': >=3 voiced frames and >=80% voiced over [s,e]
    i0, i1 = np.searchsorted(tt, s), np.searchsorted(tt, e_); v = vo[i0:i1]
    return len(v) >= 3 and v.mean() >= 0.8
B['voiced_criterion_final'] = float(np.mean([crit(r['nucleusStartS'], r['nucleusEndS']) for r in fin])); B['voiced_criterion_medial'] = float(np.mean([crit(r['nucleusStartS'], r['nucleusEndS']) for r in med]))
# validation: voiceless sibilant spans: akshara whose onset is a single s/sh/S and the first 60 ms of the akshara span (before vowel), need >=3 frames -> use [startS, nucleusStartS]
sib = [r for r in a if r['onset'] in ('स', 'श', 'ष') and r['nucleusOk'] and (r['nucleusStartS']-r['startS']) >= 0.06]
B['validation_voiceless_sibilant_span_pass_rate'] = float(np.mean([crit(r['startS'], r['nucleusStartS']) for r in sib])); B['validation_n'] = len(sib)
B['validation_sibilant_voiced_share_median'] = float(np.median([voiced_share(r['startS'], r['nucleusStartS']) for r in sib]))
# final a with next word starting with voiceless consonant: does the 'a' still voiced?
out['B_final_a'] = B
# ---- C inline visarga
def firstcls(nx):
    ch = nx['onset'][:1]
    if ch in 'कख': return 'k'
    if ch in 'पफ': return 'p'
    if ch in 'सशष': return 's'
    return None
vis, ctl = collections.defaultdict(list), collections.defaultdict(list)
for r in a:
    nx = byri.get(r['ri']+1)
    if nx is None or nx['g'] != r['g'] or not r['isWordFinal'] or not r['nucleusOk'] or r['isPadaFinal'] and False: continue
    c = firstcls(nx)
    if c is None or len(nx['onset']) != 1: continue
    if r['vowelLength'] != 'short' or r['vowel'] not in ('अ', 'इ', 'उ') or r['coda']: continue
    if r['mark'] == 'visarga': vis[c].append(r)
    elif not r['mark']: ctl[c].append(r)
Cres = {}
for c in ('k', 'p', 's'):
    for tag, rel in (("reliableOnly", True), ("all", False)):
        V = [r for r in vis[c] if (r['durationReliable'] or not rel) and byri[r['ri']+1]['reliable' if rel else 'ri'] ]; K = [r for r in ctl[c] if (r['durationReliable'] or not rel)]
        if len(V) < 5 or len(K) < 5: Cres[f"{c}_{tag}"] = {"nVis": len(V), "nCtl": len(K)}; continue
        dn = 1000*(np.mean([nuc(r) for r in V])-np.mean([nuc(r) for r in K]))
        ci = [1000*x for x in boot_diff([nuc(r) for r in V], [r['g'] for r in V], [nuc(r) for r in K], [r['g'] for r in K])]
        # own voicing: longest unvoiced run within [nucStart, next.startS+0.03]
        def unv(r):
            nx = byri[r['ri']+1]; i0, i1 = np.searchsorted(tt, r['nucleusStartS']), np.searchsorted(tt, nx['startS']+0.03); v = ~vo[i0:i1]
            best = cur = 0
            for x in v:
                cur = cur+1 if x else 0; best = max(best, cur)
            return best*0.01
        uv = 1000*(np.mean([unv(r) for r in V])-np.mean([unv(r) for r in K]))
        uci = [1000*x for x in boot_diff([unv(r) for r in V], [r['g'] for r in V], [unv(r) for r in K], [r['g'] for r in K])]
        # vowel-onset IOI difference
        vi = 1000*(np.mean([r['vowelIoiS'] for r in V if r['vowelIoiS']])-np.mean([r['vowelIoiS'] for r in K if r['vowelIoiS']]))
        Cres[f"{c}_{tag}"] = {"nVis": len(V), "nCtl": len(K), "nucleus_diff_ms": float(dn), "ci": ci, "own_longest_voiceless_run_diff_ms": float(uv), "own_ci": uci, "vowelIOI_diff_ms": float(vi),
                              "vis_voiceless_run_mean_ms": 1000*float(np.mean([unv(r) for r in V])), "ctl_voiceless_run_mean_ms": 1000*float(np.mean([unv(r) for r in K]))}
out['C_inline_visarga'] = Cres
# group-level independent: add per-visarga cost within groups regression (visarga akshara cost vs same-weight)
out['C_groupLevel'] = {"visarga_cost_over_laghu_from_A_regression": A['groupLevelRegression']['visarga_over_laghu'], "note": "class 4 includes short vowel + visarga (weightReason 'visarga'), inline and group-final(not in body)"}
# ---- D anusvara murmur
x16 = C.audio16()
def band_feat(s, e_):
    i0, i1 = int(s*16000), int(e_*16000)
    if i1-i0 < 400: return np.nan
    f, S = ss.welch(x16[i0:i1], 16000, nperseg=min(512, i1-i0))
    lo = S[(f >= 150) & (f < 900)].sum(); hi = S[(f >= 1500) & (f < 4000)].sum(); return float(10*np.log10((lo+1e-12)/(hi+1e-12)))
def auc(pos, neg):
    pos, neg = np.array([x for x in pos if x == x]), np.array([x for x in neg if x == x]); return float(stats.mannwhitneyu(pos, neg).statistic/(len(pos)*len(neg)))
# validation: nasal consonant (first akshara onset single म/न, span startS..nucleusStartS or first 80 ms) vs vowels (central nucleus of open long vowels)
nas = [r for r in a if r['onset'] in ('म', 'न') and r['nucleusOk'] and (r['nucleusStartS']-r['startS']) >= 0.04]
vow = [r for r in a if r['vowelLength'] == 'long' and r['followCons'] < 2 and not r['mark'] and r['nucleusOk'] and nuc(r) >= 0.16]
nf = [band_feat(r['startS'], r['nucleusStartS']) for r in nas]; vf = [band_feat(r['nucleusStartS']+0.03, r['nucleusStartS']+0.13) for r in vow]
Dval = {"nNasal": len(nf), "nVowel": len(vf), "auc_nasal_vs_vowel": auc(nf, vf), "median_feat_nasal": float(np.nanmedian(nf)), "median_feat_vowel": float(np.nanmedian(vf))}
# anusvara tail: from mark spike to next akshara start (>=80 ms), last 100 ms; control: last 100 ms of long open vowel nuclei before same next-onset class
def tail(r, nx_start, w=0.1): return band_feat(max(nx_start-w, 0), nx_start)
ans = collections.defaultdict(list); ctrl = collections.defaultdict(list)
def ncls(nx):
    ch = nx['onset'][:1]
    if ch in 'कखगघ': return 'velar'
    if ch in 'पफबभ': return 'labial'
    if ch in 'तथदध': return 'dental'
    if ch in 'सशष': return 'sib'
    if ch in 'यरलव': return 'semi'
    return None
for r in a:
    nx = byri.get(r['ri']+1)
    if nx is None or nx['g'] != r['g']: continue
    c = ncls(nx)
    if c is None: continue
    if r['mark'] == 'anusvara':
        mk = [ch for ch in r['chars'] if ch[1] == 'mark']
        if mk and nx['startS']-mk[0][2] >= 0.08: ans[c].append(tail(r, nx['startS']))
    elif r['vowelLength'] == 'long' and r['followCons'] < 2 and not r['mark'] and r['nucleusOk'] and nuc(r) >= 0.16 and r['isWordFinal']: ctrl[c].append(tail(r, nx['startS']))
D = {"validation": Dval}
for c in ans:
    D[c] = {"nAnusvara": len(ans[c]), "nControl": len(ctrl[c]), "auc_anusvara_tail_vs_control": auc(ans[c], ctrl[c]) if len(ans[c]) > 3 and len(ctrl[c]) > 3 else None,
            "median_anusvara": float(np.nanmedian(ans[c])), "median_control": float(np.nanmedian(ctrl[c]))}
out['D_anusvara'] = D
json.dump(out, open(C.OUT+"/audit_05_vowels.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
