"""audit_06: C-01 (voiced aspirates breathier than plain), C-04 (three sibilants separable), C-18 (band-limited recording). Own code on 48 kHz / 16 kHz audio.
C-01: Praat HNR (to_harmonicity_cc, min pitch 200, 5 ms step) and level, windows at several delays after the aligned vowel onset; vowel a only, single-consonant onsets.
      confound checks: window-delay decay, F0 and level differences between classes, plain-vs-aspirate difference in aligned consonant duration.
C-04: 16 kHz spectra of the aligned frication span, features = log band energies (1-2,2-3,3-4,4-5,5-6,6-7,7-8 kHz, level removed) + centroid; LDA, 5-fold grouped by breath group, balanced accuracy;
      baselines: following-vowel-only classifier; permutation test of labels."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss, soundfile as sf, parselmouth
from scipy import stats
import audit_common as C
a = C.load_align(); byri = {r['ri']: r for r in a}; out = {}
rng = np.random.default_rng(C.SEED)
x48, sr48 = sf.read(C.WAV48, dtype='float64'); assert sr48 == 48000
snd = parselmouth.Sound(x48, 48000)
har = snd.to_harmonicity_cc(time_step=0.005, minimum_pitch=200, silence_threshold=0.1, periods_per_window=4.5)
ht = har.xs(); hv = har.values[0].copy(); hv[hv < -100] = np.nan
inten = snd.to_intensity(minimum_pitch=200, time_step=0.005); it = inten.xs(); iv = inten.values[0]
def win_mean(t, v, s, e_):
    i0, i1 = np.searchsorted(t, s), np.searchsorted(t, e_); w = v[i0:i1]; w = w[~np.isnan(w)]; return float(np.mean(w)) if len(w) >= 3 else np.nan
def auc(pos, neg):
    pos, neg = np.array([x for x in pos if x == x]), np.array([x for x in neg if x == x]); return float(stats.mannwhitneyu(pos, neg).statistic/(len(pos)*len(neg)))
asp, pln = ('घ', 'ध', 'भ'), ('ग', 'द', 'ब')
def pick(chars):
    return [r for r in a if r['onset'] in chars and r['vowel'] == 'अ' and r['reliable'] and r['nucleusOk'] and not r['isGroupFirst'] and not r['mark'] and byri.get(r['ri']-1, r)['g'] == r['g']]
A_, P_ = pick(asp), pick(pln)
C1 = {"nAsp": len(A_), "nPlain": len(P_), "byLetter": {ch: len([r for r in A_+P_ if r['onset'] == ch]) for ch in asp+pln}}
for d0 in (0.0, 0.02, 0.04, 0.06, 0.08, 0.10):
    f = lambda r: win_mean(ht, hv, r['nucleusStartS']+d0, r['nucleusStartS']+d0+0.05)
    xa, xp = [f(r) for r in A_], [f(r) for r in P_]
    C1[f"HNR_win{int(d0*1000)}-{int(d0*1000)+50}ms"] = {"AUC_asp_higher": auc(xa, xp), "median_asp": float(np.nanmedian(xa)), "median_plain": float(np.nanmedian(xp))}
# window relative to the CONSONANT spike (independent of the aligner's vowel onset): 0-50,... after startS
for d0 in (0.0, 0.04, 0.08, 0.12):
    f = lambda r: win_mean(ht, hv, r['startS']+d0, r['startS']+d0+0.05)
    C1[f"HNR_fromConsonantSpike_{int(d0*1000)}ms"] = {"AUC_asp_higher": auc([f(r) for r in A_], [f(r) for r in P_])}
# confounds: level, F0 (pitch) , aligned consonant->vowel lag
lv = lambda r: win_mean(it, iv, r['nucleusStartS']+0.02, r['nucleusStartS']+0.07)
C1['level_dB_median'] = {"asp": float(np.nanmedian([lv(r) for r in A_])), "plain": float(np.nanmedian([lv(r) for r in P_]))}
C1['aligned_consonant_to_vowel_ms_median'] = {"asp": 1000*float(np.median([r['nucleusStartS']-r['startS'] for r in A_])), "plain": 1000*float(np.median([r['nucleusStartS']-r['startS'] for r in P_]))}
C1['frac_voiced_onset_chars'] = {"asp_roman_chars_median_len": float(np.median([len(r['chars']) for r in A_])), "plain": float(np.median([len(r['chars']) for r in P_]))}
C1['example_chars_asp'] = A_[0]['chars']; C1['example_chars_plain'] = P_[0]['chars']
# permutation test on best window with groups shuffled across letters? simple label permutation
f = lambda r: win_mean(ht, hv, r['nucleusStartS']+0.02, r['nucleusStartS']+0.07)
xa, xp = np.array([f(r) for r in A_]), np.array([f(r) for r in P_]); ok = np.concatenate([~np.isnan(xa), ~np.isnan(xp)]); allx = np.concatenate([xa, xp])[ok]; lab = np.concatenate([np.ones(len(xa)), np.zeros(len(xp))])[ok]
obs = auc(allx[lab == 1], allx[lab == 0]); perm = [auc(allx[l == 1], allx[l == 0]) for l in (rng.permutation(lab) for _ in range(300))]
C1['perm_p_two_sided_20-70ms'] = float(np.mean(np.abs(np.array(perm)-0.5) >= abs(obs-0.5)))
# cluster-bootstrap CI for AUC (groups = breath group)
ga = np.array([r['g'] for r in A_]); gp = np.array([r['g'] for r in P_]); ug = np.unique(np.concatenate([ga, gp])); res = []
for _ in range(500):
    gs = rng.choice(ug, len(ug)); ia = np.concatenate([np.where(ga == g)[0] for g in gs]); ip = np.concatenate([np.where(gp == g)[0] for g in gs])
    if len(ia) > 5 and len(ip) > 5: res.append(auc(xa[ia], xp[ip]))
C1['AUC_20-70_cluster_ci'] = [float(np.percentile(res, 2.5)), float(np.percentile(res, 97.5))]
# letter-level (dh vs d etc.)
for cp_, cn_ in (('ध', 'द'), ('भ', 'ब'), ('घ', 'ग')):
    xs = [f(r) for r in A_ if r['onset'] == cp_]; ys = [f(r) for r in P_ if r['onset'] == cn_]
    if len(xs) > 3 and len(ys) > 3: C1[f"AUC_{cp_}_vs_{cn_}"] = [len(xs), len(ys), auc(xs, ys)]
out['C01'] = C1
# C-18
f_, S = ss.welch(x48, 48000, nperseg=8192)
def lvl(lo, hi): m = (f_ >= lo) & (f_ < hi); return float(10*np.log10(S[m].mean()))
out['C18'] = {"dB_per_Hz_band": {f"{lo}-{hi}": lvl(lo, hi) for lo, hi in ((100, 1000), (1000, 2000), (3500, 4500), (7500, 8500), (10000, 12000), (15000, 20000))}}
# ---- C-04
x16 = C.audio16()
def sib_feat(r):
    s = r['startS']; e_ = r['nucleusStartS'] if r['nucleusOk'] else r['endS']
    if e_-s < 0.04: return None
    # central part of the frication span
    s2, e2 = s+0.2*(e_-s), e_-0.1*(e_-s); i0, i1 = int(s2*16000), int(e2*16000)
    if i1-i0 < 400: return None
    f, S = ss.welch(x16[i0:i1], 16000, nperseg=min(512, i1-i0)); edges = [1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000]
    b = np.array([S[(f >= lo) & (f < hi)].sum() for lo, hi in zip(edges, edges[1:])]); tot = b.sum()
    cen = (f[(f >= 1000)]*S[(f >= 1000)]).sum()/S[(f >= 1000)].sum()
    return np.concatenate([10*np.log10(b/tot+1e-12), [cen/1000]])
labs = {'स': 0, 'श': 1, 'ष': 2}
rows = []
for r in a:
    if r['onset'] in labs and r['reliable'] and r['nucleusOk'] and r['vowel'] in ('अ', 'आ', 'इ', 'ई', 'उ', 'ऊ', 'ए', 'ओ'):
        ft = sib_feat(r)
        if ft is not None: rows.append((ft, labs[r['onset']], r['g'], r['vowel']))
X = np.array([r[0] for r in rows]); y = np.array([r[1] for r in rows]); gg = np.array([r[2] for r in rows]); vv = [r[3] for r in rows]
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
from sklearn.model_selection import GroupKFold
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
from sklearn.linear_model import LogisticRegression
def cv_bacc(Xm, y, gg, seed=0):
    pred = np.zeros(len(y), int)
    for tr, te in GroupKFold(5).split(Xm, y, gg):
        m = LogisticRegression(max_iter=2000, class_weight='balanced').fit(Xm[tr], y[tr]); pred[te] = m.predict(Xm[te])
    return balanced_accuracy_score(y, pred), confusion_matrix(y, pred)
b, cm = cv_bacc(X, y, gg)
Xv = np.array([[1.0 if v == k else 0.0 for k in ('अ', 'आ', 'इ', 'ई', 'उ', 'ऊ', 'ए', 'ओ')] for v in vv]); bv, cmv = cv_bacc(Xv, y, gg)
perm = [cv_bacc(X, rng.permutation(y), gg)[0] for _ in range(30)]
# within same following-vowel: a only
ia = np.array([v == 'अ' for v in vv]); ba, _ = cv_bacc(X[ia], y[ia], gg[ia])
# pairwise AUCs on centroid
cen = X[:, -1]
out['C04'] = {"n": {k: int((y == i).sum()) for k, i in (('s', 0), ('sh(palatal)', 1), ('S(retroflex)', 2))}, "balancedAcc_acoustic": float(b), "confusion_rows_true_s_sh_S": cm.tolist(),
              "balancedAcc_following_vowel_only": float(bv), "balancedAcc_permuted_labels_mean": float(np.mean(perm)), "balancedAcc_permuted_max": float(np.max(perm)),
              "balancedAcc_vowel_a_only_n": int(ia.sum()), "balancedAcc_vowel_a_only": float(ba),
              "centroid_kHz_median": {k: float(np.median(cen[y == i])) for k, i in (('s', 0), ('sh', 1), ('S', 2))},
              "AUC_centroid_s_vs_sh": auc(cen[y == 0], cen[y == 1]), "AUC_centroid_s_vs_S": auc(cen[y == 0], cen[y == 2]), "AUC_centroid_sh_vs_S": auc(cen[y == 1], cen[y == 2])}
# acoustic 2-way: sh vs S only
m2 = y > 0; b2, _ = cv_bacc(X[m2], y[m2]-1, gg[m2]); out['C04']['balancedAcc_sh_vs_S_only'] = float(b2)
m1 = y != 2; b1, _ = cv_bacc(X[m1], (y[m1] == 1).astype(int), gg[m1]); out['C04']['balancedAcc_s_vs_sh_only'] = float(b1)
json.dump(out, open(C.OUT+"/audit_06_consonants.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
