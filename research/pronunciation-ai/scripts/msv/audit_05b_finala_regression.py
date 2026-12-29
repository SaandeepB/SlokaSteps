"""audit_05b: independent test of 'word-final a is kept': group-level regression (first->last onset of each anushtubh half-verse) on class counts, separating
laghu aksharas that are word-final with a (and other vowels) from laghu medial aksharas. If word-final a were dropped/shortened, its fitted cost would be well below a medial laghu's."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
a = C.load_align(); G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
rng = np.random.default_rng(C.SEED)
def cls(r):
    if r['weight'] == 'laghu':
        if r['isWordFinal']: return 1 if r['vowel'] == 'अ' else 2
        return 0
    return {'long-vowel': 3, 'conjunct-follows': 4}.get(r['weightReason'], 5)
names = ["laghu medial", "laghu word-final a", "laghu word-final i/u", "guru long vowel", "guru short+conjunct", "other guru"]
rows = []
for g, rs in G.items():
    if len(rs) == 16 and rs[0]['metre'] == 'anushtubh' and not any(r['extraMetrical'] for r in rs):
        cnt = np.zeros(6)
        for r in rs[:-1]: cnt[cls(r)] += 1
        rows.append((cnt, rs[-1]['startS']-rs[0]['startS']))
X = np.array([r[0] for r in rows]); y = np.array([r[1] for r in rows])
w = np.linalg.lstsq(X, y, rcond=None)[0]; bs = []
for _ in range(2000):
    i = rng.integers(0, len(y), len(y)); ww = np.linalg.lstsq(X[i], y[i], rcond=None)[0]; bs.append(ww)
bs = np.array(bs)
out = {"nGroups": len(y), "meanCounts": dict(zip(names, X.mean(0).round(2).tolist())), "cost_ms": dict(zip(names, (1000*w).round(1).tolist())),
       "ci95_ms": {n: [round(1000*float(np.percentile(bs[:, k], 2.5)), 1), round(1000*float(np.percentile(bs[:, k], 97.5)), 1)] for k, n in enumerate(names)},
       "finalA_minus_medialLaghu_ms": 1000*float(w[1]-w[0]), "diff_ci_ms": [1000*float(np.percentile(bs[:, 1]-bs[:, 0], q)) for q in (2.5, 97.5)]}
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_05b_finala_regression.json", "w"), indent=1)
