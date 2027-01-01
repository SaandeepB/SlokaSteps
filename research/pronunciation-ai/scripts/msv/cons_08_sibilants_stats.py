"""Statistics for sibilants_tokens.csv: pairwise AUCs, 3-way cross-validated classification, split-half stability, cluster-token check, ksha frication.
Run: python -I cons_08_sibilants_stats.py"""
import sys, os, csv, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.metrics import balanced_accuracy_score, confusion_matrix
rows = list(csv.DictReader(open(c.OUT + '/sibilants_tokens.csv')))
FE = ['durMs', 'hfMinusL', 'centroid', 'peak', 'e2_3k', 'e3_4k', 'e4_5k', 'e5_8k', 'slope']
FEC = ['centroid', 'e2_3k', 'e3_4k', 'e4_5k', 'e5_8k', 'slope']   # spectral only, no duration/level
def sel(cls, cons=None, rel=True, vowels=None):
    return [r for r in rows if r['cls'] == cls and (cons is None or r['cons'] == cons) and (not rel or r['reliable'] == '1') and (vowels is None or r['vowel'] in vowels)]
def col(R, k): return np.array([float(r[k]) for r in R])
OUT = {}
for tag, rel, vow in [('reliable, all vowels', True, None), ('ALL tokens, all vowels', False, None), ('reliable, following vowel a/aa only', True, ['अ', 'आ'])]:
    print('\n=====', tag)
    S = {k: sel('sib', k, rel, vow) for k in ['s', 'sh', 'S']}; Cn = sel('ctl', None, rel, vow)
    print('n:', {k: len(v) for k, v in S.items()}, 'control (nasal/semivowel onsets)', len(Cn))
    print('medians (feature: s / sh / S / control)')
    for f in FE:
        print(f'  {f:9s}', ' / '.join(f'{np.median(col(S[k], f)):8.2f}' for k in ['s', 'sh', 'S']), '/', f'{np.median(col(Cn, f)):8.2f}')
    print('pairwise AUC (A>B) with 95% bootstrap CI')
    for A, B in [('s', 'sh'), ('s', 'S'), ('sh', 'S')]:
        for f in ['slope', 'e5_8k', 'centroid', 'e2_3k', 'durMs', 'hfMinusL']:
            if len(S[A]) < 5 or len(S[B]) < 5: continue
            au = c.auc(col(S[A], f), col(S[B], f)); lo, hi = c.auc_ci(col(S[A], f), col(S[B], f))
            print(f'  {A:2s}>{B:2s} {f:9s} AUC={au:.2f} [{lo:.2f},{hi:.2f}]'); OUT[f'{tag}|{A}>{B}|{f}'] = [au, lo, hi]
    allS = S['s'] + S['sh'] + S['S']
    for f in ['slope', 'e5_8k', 'centroid']:
        au = c.auc(col(allS, f), col(Cn, f)); lo, hi = c.auc_ci(col(allS, f), col(Cn, f))
        print(f'  VALIDATION sibilant (any) > control onsets, {f}: AUC={au:.2f} [{lo:.2f},{hi:.2f}]'); OUT[f'{tag}|sib>ctl|{f}'] = [au, lo, hi]
    # 3-way classification, spectral features only vs with duration
    for nm, feats in [('spectral-only', FEC), ('spectral+duration+level', FE)]:
        X = np.array([[float(r[k]) for k in feats] for r in allS]); yv = np.array([r['cons'] for r in allS])
        accs = []; cm = None
        for seed in range(5):
            cv = StratifiedKFold(5, shuffle=True, random_state=seed)
            clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced'))
            p = cross_val_predict(clf, X, yv, cv=cv)
            accs.append(balanced_accuracy_score(yv, p)); cm = confusion_matrix(yv, p, labels=['s', 'sh', 'S']) if cm is None else cm
        print(f'  3-way CV balanced accuracy {nm}: {np.mean(accs):.2f} (chance 0.33) sd {np.std(accs):.3f} across 5 CV repeats; confusion rows=true s,sh,S cols=pred:\n{cm}')
        OUT[f'{tag}|cv3|{nm}'] = [float(np.mean(accs)), float(np.std(accs))]
        # 2-way sh vs S only
        m2 = np.isin(yv, ['sh', 'S']); 
        if m2.sum() > 20:
            ac2 = []
            for seed in range(5):
                cv = StratifiedKFold(5, shuffle=True, random_state=seed)
                clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced'))
                ac2.append(balanced_accuracy_score(yv[m2], cross_val_predict(clf, X[m2], yv[m2], cv=cv)))
            print(f'  sh vs S only CV balanced acc {nm}: {np.mean(ac2):.2f} (chance 0.50)'); OUT[f'{tag}|cv_sh_S|{nm}'] = [float(np.mean(ac2))]
        m2 = np.isin(yv, ['s', 'sh'])
        ac2 = []
        for seed in range(5):
            cv = StratifiedKFold(5, shuffle=True, random_state=seed)
            clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced'))
            ac2.append(balanced_accuracy_score(yv[m2], cross_val_predict(clf, X[m2], yv[m2], cv=cv)))
        print(f'  s vs sh only CV balanced acc {nm}: {np.mean(ac2):.2f}'); OUT[f'{tag}|cv_s_sh|{nm}'] = [float(np.mean(ac2))]
# split-half (reliable): odd vs even ri
print('\nSPLIT-HALF stability of the class medians (slope, e5_8k) odd/even ri')
for k in ['s', 'sh', 'S']:
    R = sel('sib', k)
    for f in ['slope', 'e5_8k']:
        o = np.median(col([r for r in R if int(r['ri']) % 2], f)); e = np.median(col([r for r in R if not int(r['ri']) % 2], f))
        print(f'  {k:2s} {f:6s} odd {o:7.2f} even {e:7.2f}')
# clusters: train on single-onset sibilants (reliable), predict cluster tokens by written class
print('\nCLUSTER CHECK: classifier trained on single-onset sibilants (spectral-only), applied to sibilant-initial clusters (sh r, s t, S N ...)')
tr = sel('sib'); X = np.array([[float(r[k]) for k in FEC] for r in tr]); yv = np.array([r['cons'] for r in tr])
clf = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced')).fit(X, yv)
cl = sel('sibcl', rel=False)
Xc = np.array([[float(r[k]) for k in FEC] for r in cl]); pc = clf.predict(Xc); tc = np.array([r['cons'] for r in cl])
from collections import Counter
print('  n cluster tokens', len(cl), 'agree with written class:', round(float((pc == tc).mean()), 3), 'balanced acc', round(balanced_accuracy_score(tc, pc), 3))
print('  confusion rows=written s,sh,S cols=predicted s,sh,S\n', confusion_matrix(tc, pc, labels=['s', 'sh', 'S']))
OUT['cluster_check'] = {'n': len(cl), 'agree': float((pc == tc).mean()), 'balAcc': float(balanced_accuracy_score(tc, pc))}
# ksha frication
ks = sel('ksha', rel=False)
print('\nKSHA: frication run found in', len(ks), 'of', sum(1 for _ in range(1)) and 'n tokens in det file')
if ks:
    Xk = np.array([[float(r[k]) for k in FEC] for r in ks]); pk = clf.predict(Xk)
    print('  predicted class of the ksha frication (trained on single sibilants):', Counter(pk))
    print('  medians slope/e5_8k/centroid/dur:', [round(float(np.median(col(ks, f))), 2) for f in ['slope', 'e5_8k', 'centroid', 'durMs']])
    OUT['ksha'] = {'n': len(ks), 'pred': dict(Counter(pk))}
det = json.load(open(c.OUT + '/sibilants_detection.json'))
print('detection counts', {k: v for k, v in det.items() if k.startswith('ksha') or k.startswith('sibcl')})
json.dump(OUT, open(c.OUT + '/sibilants_stats.json', 'w'), indent=1)
