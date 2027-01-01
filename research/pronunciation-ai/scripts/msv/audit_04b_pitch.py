"""audit_04b: own re-measurement of P-claims. Trackers: audit_04a (Praat floor 200, pYIN 200-700, both own settings; NOT the analysts' tracks).
Per-akshara pitch = median of agreeing frames (both voiced, |diff|<50 cents, inside voiced group) over the central half of the aligned nucleus, >=3 frames.
Levels relative to R=340 Hz. Checks: P-01 (drone capture in pauses), P-02, P-04, P-06/07/10 (template; leave-one-out + shuffle), P-11, P-13, plus
robustness: (a) Praat alone, (b) pYIN alone, (c) deliberately SHIFTED nuclei (+-60 ms) to see how much the template depends on alignment, (d) template accuracy by reliability."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
from scipy import stats
import audit_common as C
a = C.load_align(); P = C.load_pauses()
pr = np.load(C.OUT+"/f0_praat.npz"); py = np.load(C.OUT+"/f0_pyin.npz")
n = min(len(pr['t']), len(py['t'])); tt = pr['t'][:n]; fp, fy = pr['f0'][:n], py['f0'][:n]
tt_py = py['t'][:n]
R = 340.0
cents = lambda f: 1200*np.log2(f/R)
out = {}
# P-01
mask = np.zeros(n, bool)
for p in P['majorPauses']:
    i0, i1 = np.searchsorted(tt, p['startS']+0.05), np.searchsorted(tt, p['endS']-0.05)
    mask[i0:i1] = True
out['P01'] = {"pauseFrames": int(mask.sum()), "praat_voiced_frac": float((fp[mask] > 0).mean()), "pyin_voiced_frac": float((fy[mask] > 0).mean())}
# P-02 agreement in voice groups
ing = np.zeros(n, bool)
gs = {}
for r in a: gs[r['g']] = (r['groupStartS'], r['voiceEndS'])
for g, (s, e_) in gs.items(): ing[np.searchsorted(tt, s):np.searchsorted(tt, e_)] = True
both = (fp > 0) & (fy > 0) & ing
d = np.abs(cents(fp[both])-cents(fy[both]))
out['P02'] = {"bothVoicedFrames": int(both.sum()), "within50": float((d < 50).mean()), "within25": float((d < 25).mean()), "octaveApart_frac": float((d > 1000).mean()), "median_abs_cents": float(np.median(d))}
agree = both.copy(); agree[both] = d < 50
clean = np.where(agree, cents(0.5*(fp+fy)), np.nan)
cp = np.where((fp > 0) & ing, cents(np.where(fp > 0, fp, 1)), np.nan); cy = np.where((fy > 0) & ing, cents(np.where(fy > 0, fy, 1)), np.nan)
def akpitch(track, shift=0.0, minf=3):
    res = {}
    for r in a:
        if not r['nucleusOk']: continue
        s, e_ = r['nucleusStartS']+shift, r['nucleusEndS']+shift; w = e_-s
        i0, i1 = np.searchsorted(tt, s+0.25*w), np.searchsorted(tt, s+0.75*w)
        v = track[i0:i1]; v = v[~np.isnan(v)]
        if len(v) >= minf: res[r['ri']] = float(np.median(v))
    return res
AP = {"clean": akpitch(clean), "praat": akpitch(cp), "pyin": akpitch(cy)}
out['P02']['cleanCoverage_nuclei'] = len(AP['clean'])/sum(1 for r in a if r['nucleusOk'])
def levels_stats(ap):
    v = np.array(list(ap.values()))
    # three-way k-means 1D with fixed seed init
    rng = np.random.default_rng(C.SEED); c = np.array([-200., 0., 80.])
    for _ in range(100):
        lab = np.abs(v[:, None]-c[None]).argmin(1); c2 = np.array([v[lab == k].mean() for k in range(3)])
        if np.allclose(c, c2): break
        c = c2
    med = [float(np.median(v[lab == k])) for k in range(3)]
    sh = [float((lab == k).mean()) for k in range(3)]
    # share within +-40 cents of rounded medians
    within = float(np.mean([min(abs(x-m) for m in med) <= 40 for x in v]))
    return {"n": len(v), "centres_kmeans": [float(x) for x in c], "medians": med, "share": sh, "within40": within}, c
for k in ("clean", "praat", "pyin"):
    out['P04_'+k], cen = levels_stats(AP[k])
_, cen = levels_stats(AP['clean'])
def level_of(x): return int(np.abs(np.array(cen)-x).argmin())  # 0 L, 1 M, 2 H
# P-05 drift of main level: median of M by 5-min block
tS = {r['ri']: r['startS'] for r in a}
mainv = [(tS[ri], v) for ri, v in AP['clean'].items() if level_of(v) == 1]
mt = np.array([x[0] for x in mainv]); mv = np.array([x[1] for x in mainv]); sl = stats.linregress(mt/1800, mv)
out['P05'] = {"drift_cents_per_30min": float(sl.slope), "block_medians": [float(np.median(mv[(mt >= b*300) & (mt < (b+1)*300)])) for b in range(6)]}
# template for anushtubh 16-groups
def padas(ap):
    G = collections.defaultdict(list)
    for r in a: G[r['g']].append(r)
    res = []
    for g, rs in G.items():
        if len(rs) == 16 and rs[0]['metre'] == 'anushtubh':
            for pi in (0, 1):
                pr_ = rs[8*pi:8*pi+8]
                res.append({"g": g, "parity": pi, "pitch": [ap.get(r['ri'], np.nan) for r in pr_], "rel": [r['reliable'] for r in pr_], "weight": [r['weight'] for r in pr_], "ri": [r['ri'] for r in pr_]})
    return res
def template_eval(ap, label):
    PD = padas(ap); res = {}
    rng = np.random.default_rng(C.SEED)
    tmpl = {}
    for par in (0, 1):
        M = np.array([p['pitch'] for p in PD if p['parity'] == par]); tmpl[par] = np.nanmedian(M, 0)
        lv = [[level_of(x) if not np.isnan(x) else -1 for x in row] for row in M]
        modal = ''.join('LMH'[collections.Counter([l[j] for l in lv if l[j] >= 0]).most_common(1)[0][0]] for j in range(8))
        # accuracy of aksharas at modal level
        mm = ['LMH'.index(ch) for ch in modal]; tot = sum(1 for l in lv for j in range(8) if l[j] >= 0); ok = sum(1 for l in lv for j in range(8) if l[j] == mm[j])
        # per-pada LOO correlation vs shuffled
        rs_, sh_ = [], []
        for i, row in enumerate(M):
            others = np.delete(M, i, 0); t_ = np.nanmedian(others, 0); m = ~np.isnan(row)
            if m.sum() >= 6:
                rs_.append(np.corrcoef(row[m], t_[m])[0, 1])
                perm = rng.permutation(np.where(m)[0]); sh_.append(np.corrcoef(row[m], t_[perm])[0, 1])
        res[par] = {"nPadas": len(M), "modalLevels": modal, "median_cents_by_pos": [round(float(x)) for x in tmpl[par]], "levelAccuracy": ok/tot, "n_ak": tot,
                    "frac_r_gt_0.8": float((np.array(rs_) > 0.8).mean()), "frac_r_gt_0.8_shuffled": float((np.array(sh_) > 0.8).mean()), "nPadasScored": len(rs_)}
        # P-10: pada-end step from position 7 to 8
        st = M[:, 7]-M[:, 6]; res[par]["padaEndStep_median_cents"] = float(np.nanmedian(st)); res[par]['padaEndStep_n'] = int((~np.isnan(st)).sum())
        res[par]["padaFinal_median"] = float(np.nanmedian(M[:, 7]))
    # P-11 half-verse (pada 2 end) vs verse end (pada 4 end): groups are half-verses; verse ends = lineId .2 groups. use boundaryAfter
    he, ve = [], []
    for p in PD:
        if p['parity'] == 1 and not np.isnan(p['pitch'][7]):
            r = byri[p['ri'][7]]; (ve if r['boundaryAfter'] == 'verse-end' else he).append(p['pitch'][7])
    res['P11'] = {"halfVerseEnd_n": len(he), "verseEnd_n": len(ve), "median_diff_cents": float(np.median(ve)-np.median(he)) if he and ve else None,
                  "mwu_p": float(stats.mannwhitneyu(he, ve).pvalue) if he and ve else None}
    return res
byri = {r['ri']: r for r in a}
for k in ("clean", "praat", "pyin"): out['template_'+k] = template_eval(AP[k], k)
# reliable-only version: restrict to aksharas flagged reliable
rel_ap = {ri: v for ri, v in AP['clean'].items() if byri[ri]['reliable']}
out['template_clean_reliableOnly'] = template_eval(rel_ap, 'rel')
# shifted nuclei +-60 ms, +-120
for sh in (-0.12, -0.06, 0.06, 0.12):
    out[f'template_clean_shift{int(sh*1000)}ms'] = {par: {k: v for k, v in d.items() if k in ('levelAccuracy', 'frac_r_gt_0.8')} for par, d in template_eval(akpitch(clean, sh), 's').items() if par in (0, 1)}
# P-13: weight vs position
PD = padas(AP['clean']); rows = []
for p in PD:
    for j in range(8):
        if not np.isnan(p['pitch'][j]): rows.append((p['parity'], j, p['weight'][j] == 'guru', p['pitch'][j]))
rows_a = np.array(rows, float); y = rows_a[:, 3]
def r2(groups):
    pred = np.zeros(len(y))
    for gk in set(groups):
        m = np.array([g == gk for g in groups]); pred[m] = y[m].mean()
    return 1-((y-pred)**2).sum()/((y-y.mean())**2).sum()
out['P13'] = {"n": len(y), "R2_weight_only": r2(list(rows_a[:, 2])), "R2_position_x_parity": r2([(r[0], r[1]) for r in rows_a])}
json.dump(out, open(C.OUT+"/audit_04b_pitch.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
