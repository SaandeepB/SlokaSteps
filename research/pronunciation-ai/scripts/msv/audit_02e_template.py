"""audit_02e: R-20 with a richer class template (laghu, single-cause guru, double-cause guru, pada-final aksharas) + constant for ring-out; 5-fold CV over lines AND
leave-one-verse-out style grouped CV (folds grouped by lineId prefix = verse unit) to address non-independence. Target = voice end - first onset (ring-out included)
and first->last onset."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
a = C.load_align(); G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
g16 = [rs for rs in G.values() if len(rs) == 16 and rs[0]['metre'] == 'anushtubh']
def feat(rs):
    f = np.zeros(5)
    for i, r in enumerate(rs):
        if r['isPadaFinal'] or i == 15: f[3] += 1; continue
        if r['weight'] == 'laghu': f[0] += 1
        else:
            double = '+' in r['weightReason']; f[2 if double else 1] += 1
    f[4] = 1; return f
X = np.array([feat(rs) for rs in g16]); units = np.array([rs[0]['unitId'] for rs in g16])
res = {}
for nm, y in (("voiceEnd_minus_first_onset", np.array([rs[0]['voiceEndS']-rs[0]['startS'] for rs in g16])), ("first_to_last_onset", np.array([rs[-1]['startS']-rs[0]['startS'] for rs in g16]))):
    for cvname in ("random5fold", "grouped_by_verse"):
        rng = np.random.default_rng(C.SEED)
        if cvname == "random5fold": folds = np.array_split(rng.permutation(len(y)), 5)
        else:
            uu = rng.permutation(np.unique(units)); fu = np.array_split(uu, 5); folds = [np.where(np.isin(units, f))[0] for f in fu]
        pr = np.zeros(len(y)); prc = np.zeros(len(y))
        for f in folds:
            tr = np.setdiff1d(np.arange(len(y)), f); w = np.linalg.lstsq(X[tr], y[tr], rcond=None)[0]; pr[f] = X[f] @ w; prc[f] = y[tr].mean()
        res[f"{nm}|{cvname}"] = {"template_within5pct": float((np.abs(pr/y-1) < .05).mean()), "constant_within5pct": float((np.abs(prc/y-1) < .05).mean()), "template_within10pct": float((np.abs(pr/y-1) < .10).mean())}
w = np.linalg.lstsq(X, np.array([rs[0]['voiceEndS']-rs[0]['startS'] for rs in g16]), rcond=None)[0]
res['fitted_ms_voiceEnd'] = {"laghu": 1000*w[0], "singleGuru": 1000*w[1], "doubleGuru": 1000*w[2], "padaFinal": 1000*w[3], "const": 1000*w[4]}
print(json.dumps(res, indent=1)); json.dump(res, open(C.OUT+"/audit_02e_template.json", "w"), indent=1)
