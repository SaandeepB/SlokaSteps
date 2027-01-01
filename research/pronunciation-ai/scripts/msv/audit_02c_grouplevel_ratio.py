"""audit_02c: guru/laghu ratio from GROUP-LEVEL durations only (first onset -> last onset of a breath group = sum of the first n-1 akshara durations),
regressed on the counts of laghu and guru aksharas, no intercept. Independent of how the aligner splits time INSIDE a group (uses only 2 times per group).
Also the same with the Su-srota aligner times (ctcStartS) and with pitch-free envelope? (no)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
a = C.load_align(); G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
rng = np.random.default_rng(C.SEED)
def fit(rows, key):
    X = np.array([[r[0], r[1]] for r in rows], float); y = np.array([r[2] for r in rows])
    w = np.linalg.lstsq(X, y, rcond=None)[0]
    return w
def build(sel, first_key='startS'):
    rows = []
    for g, rs in G.items():
        if not sel(rs): continue
        body = rs[:-1]
        nL = sum(r['weight'] == 'laghu' for r in body); nG = sum(r['weight'] == 'guru' for r in body)
        rows.append((nL, nG, rs[-1][first_key]-rs[0][first_key], g))
    return rows
out = {}
for nm, sel, key in (("anushtubh16_MMS", lambda rs: len(rs) == 16 and rs[0]['metre'] == 'anushtubh', 'startS'),
                     ("anushtubh16_MMS_reliableEndpoints", lambda rs: len(rs) == 16 and rs[0]['metre'] == 'anushtubh' and rs[0]['reliable'] and rs[-1]['reliable'], 'startS'),
                     ("all_groups_ge8_MMS", lambda rs: len(rs) >= 8 and rs[0]['kind'] != 'label' and not any(r['extraMetrical'] for r in rs), 'startS'),
                     ("anushtubh16_CTC", lambda rs: len(rs) == 16 and rs[0]['metre'] == 'anushtubh' and rs[0]['ctcStartKind'] == 'own' and rs[-1]['ctcStartKind'] == 'own', 'ctcStartS')):
    rows = build(sel, key); w = fit(rows, key)
    bs = []
    for _ in range(2000):
        i = rng.integers(0, len(rows), len(rows)); ww = fit([rows[k] for k in i], key); bs.append(ww[1]/ww[0])
    out[nm] = {"nGroups": len(rows), "laghu_ms": 1000*w[0], "guru_ms": 1000*w[1], "ratio": w[1]/w[0], "ci": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
               "nG_range": [min(r[1] for r in rows), max(r[1] for r in rows)]}
    # also with intercept
    X = np.array([[r[0], r[1], 1] for r in rows], float); y = np.array([r[2] for r in rows]); w2 = np.linalg.lstsq(X, y, rcond=None)[0]
    out[nm]["with_intercept"] = {"laghu_ms": 1000*w2[0], "guru_ms": 1000*w2[1], "ratio": w2[1]/w2[0], "intercept_ms": 1000*w2[2]}
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_02c_grouplevel_ratio.json", "w"), indent=1)
