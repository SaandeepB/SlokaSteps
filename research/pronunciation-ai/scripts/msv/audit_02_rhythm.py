"""audit_02: own re-measurement of the rhythm claims R-01..R-20 (+C-11 pause part) from alignment.json, pauses.json and the audio.
Everything computed here from scratch; analysts' scripts not imported. Outputs OUT/audit_02_rhythm.json."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
from scipy import stats
import audit_common as C
a = C.load_align(); P = C.load_pauses(); E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
out = {}
maj = P['majorPauses']
# ---- R-01 pace
n = len(a); first = a[0]['startS']; last = a[-1]['voiceEndS']
span = last-first; psum = sum(p['durationS'] for p in maj if p['startS'] >= first and p['endS'] <= last)
out['R01'] = {"n": n, "span_s": span, "pauses_s": psum, "nPauses": len(maj), "incl": n/span, "excl": n/(span-psum),
              "cross_sum_voiced_group_spans": n/sum(rs[0]['voiceEndS']-rs[0]['groupStartS'] for rs in G.values()),
              "all_pauses_incl_Pausesbetween_group_end_and_next_start_check": None}
# independent: envelope peaks per voiced second (no use of akshara count)
voiced = 0; npk = 0
for rs in G.values():
    s, en = rs[0]['groupStartS'], rs[0]['voiceEndS']
    i0, i1 = np.searchsorted(t, s), np.searchsorted(t, en)
    pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16); npk += len(pk); voiced += en-s
out['R01']['independent_envelope_peaks_per_voiced_s'] = npk/voiced
# ---- R-02 sections
bypart = collections.defaultdict(list)
for r in a: bypart[r['part']].append(r)
sec = {}
for part, rs in bypart.items():
    if part == 'addenda': continue
    s, en = rs[0]['startS'], rs[-1]['voiceEndS']
    ps = sum(p['durationS'] for p in maj if p['startS'] >= s and p['endS'] <= en)
    sec[part] = {"n": len(rs), "excl": len(rs)/(en-s-ps), "incl": len(rs)/(en-s)}
out['R02'] = sec
# ---- R-03 Shukla
sh = [r for r in a if r['lineId'] in ('inv-v001.1', 'inv-v001.2') and r['lineRepeat'] == 1]
s, en = sh[0]['startS'], sh[-1]['voiceEndS']; pz = [p for p in maj if p['startS'] >= s and p['endS'] <= en]
l1 = [r for r in sh if r['lineId'] == 'inv-v001.1']; l2 = [r for r in sh if r['lineId'] == 'inv-v001.2']
out['R03'] = {"n": len(sh), "start": s, "end": en, "incl": len(sh)/(en-s), "pause_s": [p['durationS'] for p in pz], "excl": len(sh)/(en-s-sum(p['durationS'] for p in pz)),
              "line1": len(l1)/(l1[-1]['voiceEndS']-l1[0]['startS']), "line2": len(l2)/(l2[-1]['voiceEndS']-l2[0]['startS']),
              "line1_first_to_last_onset_excl_ringout": 15/(l1[-1]['startS']-l1[0]['startS']), "line2_first_to_last_onset": 15/(l2[-1]['startS']-l2[0]['startS'])}
# independent (envelope peaks in 6.94..15.65)
i0, i1 = np.searchsorted(t, s), np.searchsorted(t, en)
pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16)
out['R03']['independent_peaks_in_span'] = int(len(pk))
# ---- R-04: 16-akshara groups
g16 = [rs for rs in G.values() if len(rs) == 16 and rs[0]['metre'] == 'anushtubh']
pace_ex, pace_in, pace_noring = [], [], []
gk = sorted(G.keys())
nextgap = {}
for p in maj:
    nextgap[p['afterRi']] = p['durationS']
for rs in g16:
    d = rs[0]['voiceEndS']-rs[0]['startS']; pace_ex.append(16/d)
    gap = nextgap.get(rs[-1]['ri'], np.nan); pace_in.append(16/(d+gap) if gap == gap else np.nan)
    pace_noring.append(15/(rs[-1]['startS']-rs[0]['startS']))
q = [5, 10, 25, 50, 75, 90, 95]
out['R04'] = {"n": len(g16), "excl_pct": dict(zip(q, np.percentile(pace_ex, q))), "min": min(pace_ex), "max": max(pace_ex),
              "incl_pct": dict(zip(q, np.nanpercentile(pace_in, q))), "n_incl": int(np.sum(~np.isnan(pace_in))),
              "first_to_last_onset_pct": dict(zip(q, np.percentile(pace_noring, q)))}
# reliable-only first/last onsets
rg = [rs for rs in g16 if all(x['reliable'] for x in rs)]
out['R04']['allReliable16_n'] = len(rg); out['R04']['allReliable16_excl_median'] = float(np.median([16/(rs[0]['voiceEndS']-rs[0]['startS']) for rs in rg]))
# second aligner version of the pace (ctc starts) first-to-last onset
cp = [15/(rs[-1]['ctcStartS']-rs[0]['ctcStartS']) for rs in g16 if rs[0]['ctcStartKind'] == 'own' and rs[-1]['ctcStartKind'] == 'own']
out['R04']['ctcAligner_first_to_last_onset_median'] = float(np.median(cp)); out['R04']['ctc_n'] = len(cp)
# ---- R-06 drift (name verses)
nv = [rs for rs in g16 if rs[0]['part'] == 'nama']
tt = np.array([rs[0]['startS']/60 for rs in nv]); pp = np.array([16/(rs[0]['voiceEndS']-rs[0]['startS']) for rs in nv])
sl = stats.linregress(tt, pp); rng = np.random.default_rng(C.SEED); bs = []
for _ in range(2000):
    i = rng.integers(0, len(tt), len(tt)); bs.append(stats.linregress(tt[i], pp[i]).slope)
out['R06'] = {"n": len(nv), "slope_per_min": sl.slope, "ci_iid": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], "r": sl.rvalue,
              "note": "iid bootstrap over lines; lines in sequence are autocorrelated (lag1 below)"}
res = pp-(sl.intercept+sl.slope*tt); out['R06']['lag1_autocorr_resid'] = float(np.corrcoef(res[:-1], res[1:])[0, 1])
# block-bootstrap with blocks of 10 lines
bs = []
for _ in range(2000):
    idx = []
    while len(idx) < len(tt):
        st = rng.integers(0, len(tt)-10); idx += list(range(st, st+10))
    idx = np.array(idx[:len(tt)]); bs.append(stats.linregress(tt[idx], pp[idx]).slope)
out['R06']['ci_block10'] = [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
# ---- R-07: guru/laghu with vv (vowel onset -> next vowel onset), anushtubh body, not pada-final, not group-last
def sel(r, rel=True):
    return (r['metre'] == 'anushtubh' and not r['isPadaFinal'] and not r['isGroupLast'] and not r['extraMetrical'] and r['vowelIoiS'] is not None
            and (r['durationReliable'] if rel else True))
def ratio(rows, key):
    L = np.array([key(r) for r in rows if r['weight'] == 'laghu']); Gu = np.array([key(r) for r in rows if r['weight'] == 'guru'])
    gl = [r['g'] for r in rows if r['weight'] == 'laghu']; gg = [r['g'] for r in rows if r['weight'] == 'guru']
    rr = Gu.mean()/L.mean(); bsr = []; ug = list(G.keys()); 
    byg = collections.defaultdict(lambda: [[], []])
    for r in rows: byg[r['g']][0 if r['weight'] == 'laghu' else 1].append(key(r))
    keys = list(byg)
    for _ in range(1000):
        ks = rng.choice(len(keys), len(keys)); l = np.concatenate([byg[keys[k]][0] for k in ks]); g = np.concatenate([byg[keys[k]][1] for k in ks])
        bsr.append(g.mean()/l.mean())
    auc = float(stats.mannwhitneyu(Gu, L).statistic/(len(Gu)*len(L)))
    return {"nL": len(L), "nG": len(Gu), "laghu_ms": 1000*L.mean(), "guru_ms": 1000*Gu.mean(), "ratio": rr, "ci": [float(np.percentile(bsr, 2.5)), float(np.percentile(bsr, 97.5))], "auc": auc}
rowsR = [r for r in a if sel(r)]; rowsA = [r for r in a if sel(r, False)]
R07 = {"vv_reliable": ratio(rowsR, lambda r: r['vowelIoiS']), "vv_all": ratio(rowsA, lambda r: r['vowelIoiS']),
       "orth_reliable": ratio(rowsR, lambda r: r['durationS'])}
# second aligner vv: ctc starts of the next akshara minus this; use nucleus onset from MMS offset? use ctcStartS diffs (own-kind only)
byri = {r['ri']: r for r in a}
def ctc_dur(r):
    nx = byri.get(r['ri']+1)
    if nx is None or nx['g'] != r['g'] or r['ctcStartKind'] != 'own' or nx['ctcStartKind'] != 'own': return None
    return nx['ctcStartS']-r['ctcStartS']
rowsC = [r for r in rowsA if ctc_dur(r) is not None and ctc_dur(r) > 0]
R07['ctcAligner_orth_all'] = ratio(rowsC, ctc_dur)
# second aligner restricted to groups supported by both
# independent: envelope-peak IOI where peak count == akshara count
pairs = []
for g, rs in G.items():
    s, en = rs[0]['groupStartS']-0.05, rs[0]['voiceEndS']+0.05
    i0, i1 = np.searchsorted(t, s), np.searchsorted(t, en)
    pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16); pk = t[i0+pk]
    if len(pk) != len(rs): continue
    for k in range(len(rs)-1):
        r = rs[k]
        if r['metre'] == 'anushtubh' and not r['isPadaFinal'] and not r['extraMetrical'] and not rs[k+1]['extraMetrical']:
            pairs.append({'g': g, 'weight': r['weight'], 'ioi': pk[k+1]-pk[k], 'reason': r['weightReason']})
R07['envelopePeakIOI_groups_with_equal_count'] = {"groups": len({p['g'] for p in pairs}), "nGroupsTotal": len(G)}
byg = collections.defaultdict(lambda: [[], []])
for p in pairs: byg[p['g']][0 if p['weight'] == 'laghu' else 1].append(p['ioi'])
L = np.concatenate([v[0] for v in byg.values()]); Gu = np.concatenate([v[1] for v in byg.values()]); keys = list(byg); bsr = []
for _ in range(1000):
    ks = rng.choice(len(keys), len(keys)); l = np.concatenate([byg[keys[k]][0] for k in ks]); g_ = np.concatenate([byg[keys[k]][1] for k in ks]); bsr.append(g_.mean()/l.mean())
R07['envelopePeakIOI_groups_with_equal_count'].update({"nL": len(L), "nG": len(Gu), "laghu_ms": 1000*L.mean(), "guru_ms": 1000*Gu.mean(), "ratio": Gu.mean()/L.mean(), "ci": [float(np.percentile(bsr, 2.5)), float(np.percentile(bsr, 97.5))]})
# peak-count-mismatch groups too: assign by DP not done; note.
out['R07'] = R07
# ---- R-08 by cause on vv, reliable
cause = collections.defaultdict(list)
for r in rowsR: cause[r['weightReason']].append(r['vowelIoiS'])
Lm = np.mean([r['vowelIoiS'] for r in rowsR if r['weight'] == 'laghu'])
out['R08_vv_by_weightReason'] = {k: {"n": len(v), "mean_ms": 1000*float(np.mean(v)), "ratio_to_laghu": float(np.mean(v)/Lm)} for k, v in cause.items() if len(v) >= 5}
# by vowelLength x conjunct x mark using fields
def cat(r):
    return (r['vowelLength'], r['mark'] or '-', 'conj' if r['followCons'] >= 2 else 'noconj')
cc = collections.defaultdict(list)
for r in rowsR:
    if r['weight'] == 'guru': cc[cat(r)].append(r['vowelIoiS'])
out['R08_vv_by_cat'] = {str(k): {"n": len(v), "ratio_to_laghu": float(np.mean(v)/Lm)} for k, v in cc.items() if len(v) >= 10}
# ---- R-09 nuclei: long vs short nucleus; short before conjunct
def nuc(r): return r['nucleusEndS']-r['nucleusStartS'] if r['nucleusOk'] else None
body = [r for r in a if r['metre'] == 'anushtubh' and not r['isGroupLast'] and not r['extraMetrical'] and r['durationReliable'] and r['nucleusOk'] and not r['mark']]
sh_open = [nuc(r) for r in body if r['vowelLength'] == 'short' and r['followCons'] < 2]; lg = [nuc(r) for r in body if r['vowelLength'] == 'long' and r['followCons'] < 2]
sh_cj = [nuc(r) for r in body if r['vowelLength'] == 'short' and r['followCons'] >= 2]
out['R09'] = {"n_short_open": len(sh_open), "n_long": len(lg), "n_short_conj": len(sh_cj), "long_over_short": float(np.mean(lg)/np.mean(sh_open)), "shortconj_over_short": float(np.mean(sh_cj)/np.mean(sh_open)),
              "medians_ms": [1000*float(np.median(x)) for x in (sh_open, lg, sh_cj)]}
# ---- R-11/R-12/R-13
fin = [r for r in a if r['isLineFinal'] and r['metre'] == 'anushtubh' and r['weight'] and r['durationS'] is not None]
fd = np.array([r['voiceEndS']-r['startS'] for r in fin])
gb = np.array([r['vowelIoiS'] for r in rowsR if r['weight'] == 'guru'])
out['R13'] = {"n": len(fin), "median_ms": 1000*float(np.median(fd)), "mean_ms": 1000*float(fd.mean()), "ratio_to_body_guru_vv_mean": float(fd.mean()/gb.mean()), "ratio_median_to_median": float(np.median(fd)/np.median(gb))}
pf = [r['vowelIoiS'] for r in rowsR if r['isPadaFinal'] and r['weight'] == 'guru' and not r['isLineFinal']]
out['R11'] = {}
rowsPF = [r for r in a if r['metre'] == 'anushtubh' and r['isPadaFinal'] and not r['isLineFinal'] and r['durationReliable'] and r['weight'] == 'guru']
bodyG = [r for r in rowsR if r['weight'] == 'guru']
out['R11'] = {"padaFinalGuru_n": len(rowsPF), "padaFinalGuru_orth_ms": 1000*np.mean([r['durationS'] for r in rowsPF]), "bodyGuru_orth_ms": 1000*np.mean([r['durationS'] for r in bodyG]),
              "padaFinalGuru_vv_ms": 1000*np.mean([r['vowelIoiS'] for r in rowsPF if r['vowelIoiS'] is not None]), "bodyGuru_vv_ms": 1000*np.mean([r['vowelIoiS'] for r in bodyG])}
# ---- R-12 odd/even pada per matra
mat = lambda r: 1 if r['weight'] == 'laghu' else 2
oe = collections.defaultdict(list)
for rs in g16:
    for pi in (0, 1):
        pr = [r for r in rs if r['padaIndex'] % 2 == pi]
        if len(pr) == 8 and pi == 0: pass
    # pada duration = first akshara start of pada to first akshara start of next pada (or voice end)
    ps = collections.defaultdict(list)
    for r in rs: ps[r['padaIndex']].append(r)
    ks = sorted(ps)
    for j, k in enumerate(ks):
        pr = ps[k]; 
        if len(pr) != 8: continue
        endt = ps[ks[j+1]][0]['startS'] if j+1 < len(ks) else None
        if endt is None: continue
        oe[k % 2].append((endt-pr[0]['startS'])/sum(mat(r) for r in pr))
out['R12_s_per_matra_nonfinal_padas'] = {str(k): [len(v), float(np.mean(v))] for k, v in oe.items()}
# ---- R-16/17
cnt = collections.Counter(len(rs) for rs in G.values())
out['R16'] = {"groups": len(G), "groups_16_aksharas": cnt[16], "groups_contain_exactly_one_16_line": sum(1 for rs in G.values() if len(rs) == 16 and len({r['lineInstance'] for r in rs}) == 1)}
vo = [rs[0]['voiceEndS']-rs[0]['startS'] for rs in G.values() if rs[0]['part'] == 'nama' and len(rs) == 16]
out['R16']['name_group_voiced_median_s'] = float(np.median(vo)); out['R16']['n_name_groups'] = len(vo)
# R-17 per pada matra duration
x, y, xa = [], [], []
for rs in g16:
    ps = collections.defaultdict(list)
    for r in rs: ps[r['padaIndex']].append(r)
    ks = sorted(ps)
    for j, k in enumerate(ks):
        pr = ps[k]
        if len(pr) != 8 or j+1 >= len(ks): continue
        x.append(sum(mat(r) for r in pr)); y.append(ps[ks[j+1]][0]['startS']-pr[0]['startS'])
x, y = np.array(x), np.array(y); sl = stats.linregress(x, y)
out['R17'] = {"n_padas_nonfinal": len(x), "slope_s_per_matra": sl.slope, "r": sl.rvalue, "intercept": sl.intercept,
              "ratio_ss_per_matra_mean": float(np.mean(y/x))}
# group-level R2: matras vs aksharas, groups of 6..48
gx, gy, gn = [], [], []
for rs in G.values():
    if 6 <= len(rs) <= 48 and rs[0]['kind'] != 'label':
        gx.append(sum(mat(r) for r in rs)); gn.append(len(rs)); gy.append(rs[-1]['voiceEndS']-rs[0]['startS'])
gx, gy, gn = map(np.array, (gx, gy, gn))
out['R17']['group_R2_matras'] = stats.linregress(gx, gy).rvalue**2; out['R17']['group_R2_aksharas'] = stats.linregress(gn, gy).rvalue**2; out['R17']['n_groups'] = len(gx)
# ---- R-20 template cross-val: duration of 16-aks line ~ counts of laghu, guru, pada-final guru (OLS), 5-fold CV
X, Y = [], []
for rs in g16:
    nl = sum(r['weight'] == 'laghu' for r in rs); ng = sum(r['weight'] == 'guru' and not r['isPadaFinal'] for r in rs); npg = sum(r['weight'] == 'guru' and r['isPadaFinal'] for r in rs)
    npl = sum(r['weight'] == 'laghu' and r['isPadaFinal'] for r in rs)
    X.append([nl, ng, npg+npl, 1]); Y.append(rs[0]['voiceEndS']-rs[0]['startS'])
X = np.array(X, float); Y = np.array(Y); idx = rng.permutation(len(Y)); folds = np.array_split(idx, 5); pr = np.zeros(len(Y)); prc = np.zeros(len(Y)); prm = np.zeros(len(Y))
for f in folds:
    tr = np.setdiff1d(idx, f); w = np.linalg.lstsq(X[tr], Y[tr], rcond=None)[0]; pr[f] = X[f] @ w; prc[f] = Y[tr].mean()
    Xm = np.stack([X[:, 0]+2*X[:, 1]+2*X[:, 2], np.ones(len(Y))], 1); wm = np.linalg.lstsq(Xm[tr], Y[tr], rcond=None)[0]; prm[f] = Xm[f] @ wm
out['R20_lineDuration_incl_final_ringout'] = {"n": len(Y), "within5pct_template": float((np.abs(pr/Y-1) < .05).mean()), "within5pct_constant": float((np.abs(prc/Y-1) < .05).mean()), "within5pct_matras": float((np.abs(prm/Y-1) < .05).mean()),
    "note": "random 5-fold CV over lines; lines in the same verse/stretch are correlated so this is mildly optimistic. Durations include the final ring-out which is also noisy."}
# excluding ringout: first to last onset
Y2 = np.array([rs[-1]['startS']-rs[0]['startS'] for rs in g16]); X2 = X.copy(); X2[:, 2] -= np.array([ (rs[-1]['weight']=='guru' or rs[-1]['weight']=='laghu') and rs[-1]['isPadaFinal'] for rs in g16])  # drop last akshara from counts
X2[:, 2] = X2[:, 2]  # approx
pr2 = np.zeros(len(Y2)); prc2 = np.zeros(len(Y2))
for f in folds:
    tr = np.setdiff1d(idx, f); w = np.linalg.lstsq(X2[tr], Y2[tr], rcond=None)[0]; pr2[f] = X2[f] @ w; prc2[f] = Y2[tr].mean()
out['R20_lineDuration_first_to_last_onset'] = {"within5pct_template": float((np.abs(pr2/Y2-1) < .05).mean()), "within5pct_constant": float((np.abs(prc2/Y2-1) < .05).mean())}
json.dump(out, open(C.OUT+"/audit_02_rhythm.json", "w"), indent=1, default=float)
print(json.dumps(out, indent=1, default=float))
