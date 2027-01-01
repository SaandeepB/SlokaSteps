"""pitch_04_template.py -- is there a recurring per-position pitch contour in anushtubh padas?

Uses akshara_pitch.json (pitch_03). Pada number 1..4 = (line suffix -1)*2 + padaIndex + 1 within a verse line pair;
parity odd = padas a,c (1st,3rd), even = padas b,d. Only 8-akshara padas of metre anushtubh, kind verse.
Level classes: L < -100 cents, H > +40 cents, M otherwise (cut-offs read off the 3-level histogram of pitch_03).
Consistency (stated before looking at results): for every pada with >= 6 of 8 positions measured, Pearson r between
its measured cents and the LEAVE-ONE-PADA-OUT template (per-position median of the other padas of the same parity);
'consistent' = r > 0.8. Baselines: (a) positions permuted inside each pada (200 permutations);
(b) the opposite-parity template (wrong tune). Also level-class accuracy against the template's modal class.
Outputs: ml/msv/analysis/pitch/template.json (private aggregate), plots/pitch_template.png.
Usage: source ml/env.sh; python -I pitch_04_template.py
"""
import json, os
from collections import defaultdict, Counter
import numpy as np

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]
P = {r["ri"]: r for r in json.load(open(f"{PD}/akshara_pitch.json"))}
rng = np.random.default_rng(20261221)
lev = lambda c: "L" if c < -100 else ("H" if c > 40 else "M")

padas = defaultdict(list)
for a in A:
    if a["metre"] == "anushtubh" and a["kind"] == "verse": padas[(a["lineInstance"], a["padaIndex"])].append(a)
rows = []
for (li, pi), v in padas.items():
    if len(v) != 8: continue
    half = int(v[0]["lineId"].split(".")[-1]); no = (half - 1) * 2 + pi + 1
    c = np.array([P[a["ri"]]["mid"] if P[a["ri"]].get("ok") else np.nan for a in v])
    rows.append({"li": li, "no": no, "par": "odd" if no % 2 else "even", "c": c, "aks": v, "part": v[0]["part"],
                 "t0": v[0]["startS"], "reliable": [a["reliable"] for a in v], "form": v[0]["padaForm"]})
print("8-akshara anushtubh padas", len(rows), "by number", Counter(r["no"] for r in rows))
R = {"n_padas_8aks": len(rows), "by_pada_number": dict(Counter(r["no"] for r in rows))}
M = {par: np.array([r["c"] for r in rows if r["par"] == par]) for par in ("odd", "even")}
idx = {par: [i for i, r in enumerate(rows) if r["par"] == par] for par in ("odd", "even")}
R["positions_measured_share"] = {p: [float(np.mean(~np.isnan(M[p][:, j]))) for j in range(8)] for p in M}
R["padas_with_all8"] = {p: int((~np.isnan(M[p])).all(1).sum()) for p in M}

# per-position template with bootstrap CI over padas, per parity and per pada number
def tmpl(mat):
    out = []
    for j in range(8):
        x = mat[:, j]; x = x[~np.isnan(x)]
        if len(x) < 10: out.append(None); continue
        b = [np.median(rng.choice(x, len(x))) for _ in range(300)]
        cls = Counter(lev(v) for v in x)
        out.append({"n": int(len(x)), "median": float(np.median(x)), "ci95": [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))],
                    "iqr": [float(np.percentile(x, 25)), float(np.percentile(x, 75))],
                    "class_share": {k: float(cls[k] / len(x)) for k in "LMH"}, "modal": cls.most_common(1)[0][0]})
    return out
R["template_by_parity"] = {p: tmpl(M[p]) for p in M}
R["template_by_pada_number"] = {str(n): tmpl(np.array([r["c"] for r in rows if r["no"] == n])) for n in (1, 2, 3, 4)}
R["modal_pattern_by_parity"] = {p: "".join(t["modal"] if t else "?" for t in R["template_by_parity"][p]) for p in M}
R["modal_pattern_by_pada_number"] = {n: "".join(t["modal"] if t else "?" for t in v) for n, v in R["template_by_pada_number"].items()}

def loo_template(mat, i):
    m = np.delete(mat, i, axis=0); return np.array([np.nanmedian(m[:, j]) for j in range(8)])
def pr(x, y):
    g = ~np.isnan(x) & ~np.isnan(y)
    if g.sum() < 6 or np.std(x[g]) == 0 or np.std(y[g]) == 0: return np.nan
    return float(np.corrcoef(x[g], y[g])[0, 1])
def stats(par, perm=False, wrong=False):
    mat = M[par]; other = M["even" if par == "odd" else "odd"]; res = []
    full = {q: np.array([np.nanmedian(M[q][:, j]) for j in range(8)]) for q in M}
    for i in range(len(mat)):
        x = mat[i].copy()
        if np.sum(~np.isnan(x)) < 6: continue
        if perm:
            g = ~np.isnan(x); y = x[g].copy(); rng.shuffle(y); x[g] = y
        tpl = np.array([np.nanmedian(other[:, j]) for j in range(8)]) if wrong else loo_template(mat, i)
        res.append((pr(x, tpl), x, tpl))
    return res
def summarise(res):
    r = np.array([a for a, _, _ in res]); ok = ~np.isnan(r)
    acc = []
    for _, x, tpl in res:
        g = ~np.isnan(x); acc.append(np.mean([lev(x[j]) == lev(tpl[j]) for j in np.where(g)[0]]))
    return {"n_padas": int(len(r)), "share_r_gt_0.8": float((r > 0.8).mean()), "share_r_undefined": float((~ok).mean()),
            "median_r": float(np.nanmedian(r)), "level_class_accuracy_mean": float(np.mean(acc))}
R["consistency"] = {}
for par in ("odd", "even"):
    real = summarise(stats(par)); wrong = summarise(stats(par, wrong=True))
    perm = [summarise(stats(par, perm=True)) for _ in range(40)]
    R["consistency"][par] = {"real": real, "wrong_parity_template": wrong,
        "within_pada_position_shuffle": {"share_r_gt_0.8_mean": float(np.mean([p["share_r_gt_0.8"] for p in perm])), "share_r_gt_0.8_max": float(np.max([p["share_r_gt_0.8"] for p in perm])),
                                         "level_class_accuracy_mean": float(np.mean([p["level_class_accuracy_mean"] for p in perm])), "n_perm": 40}}
# constant baseline: share of aksharas in class M
allc = np.concatenate([M["odd"].ravel(), M["even"].ravel()]); allc = allc[~np.isnan(allc)]
R["constant_M_accuracy_baseline"] = float(np.mean([lev(v) == "M" for v in allc]))
# sensitivity: reliable-only padas (all 8 aksharas reliable)
rel_rows = [r for r in rows if all(r["reliable"])]
R["reliable_padas"] = len(rel_rows)
for par in ("odd", "even"):
    mat = np.array([r["c"] for r in rel_rows if r["par"] == par])
    res = []
    for i in range(len(mat)):
        if np.sum(~np.isnan(mat[i])) < 6: continue
        res.append((pr(mat[i], loo_template(mat, i)), mat[i], loo_template(mat, i)))
    R.setdefault("consistency_reliable_only", {})[par] = summarise(res)
# stability of accuracy across parts and time blocks (class accuracy vs the full-parity modal pattern)
def acc_of(r):
    pat = R["modal_pattern_by_parity"][r["par"]]; g = ~np.isnan(r["c"])
    return [lev(r["c"][j]) == pat[j] for j in np.where(g)[0]]
by_part = defaultdict(list); by_block = defaultdict(list)
for r in rows:
    a = acc_of(r); by_part[r["part"]] += a; by_block[int(r["t0"] // 300) * 300] += a
R["class_accuracy_by_part"] = {k: {"n_aksharas": len(v), "acc": float(np.mean(v))} for k, v in by_part.items()}
R["class_accuracy_by_5min"] = {f"{k}-{k+300}s": {"n_aksharas": len(v), "acc": float(np.mean(v))} for k, v in sorted(by_block.items())}
# pada-level exact modal pattern share
exact = Counter(); tot = Counter()
for r in rows:
    if np.isnan(r["c"]).any(): continue
    tot[r["par"]] += 1; exact[r["par"]] += "".join(lev(v) for v in r["c"]) == R["modal_pattern_by_parity"][r["par"]]
R["exact_modal_pattern_share_full_padas"] = {p: {"n": tot[p], "share": exact[p] / tot[p]} for p in tot}
# line 1 vs line 2 differences (half-verse end vs verse end): per position median diff with bootstrap
cmp = {}
for par, (n1, n2) in (("odd", (1, 3)), ("even", (2, 4))):
    d = []
    for j in range(8):
        x = np.array([r["c"][j] for r in rows if r["no"] == n1]); y = np.array([r["c"][j] for r in rows if r["no"] == n2])
        x, y = x[~np.isnan(x)], y[~np.isnan(y)]
        b = [np.median(rng.choice(y, len(y))) - np.median(rng.choice(x, len(x))) for _ in range(300)]
        d.append({"pos": j + 1, "n": [int(len(x)), int(len(y))], "median_later_minus_earlier_cents": float(np.median(y) - np.median(x)), "ci95": [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]})
    cmp[par] = d
R["line2_minus_line1_by_position"] = cmp
# a/c share the same shape? level-class strings: odd 1 vs 3 and even 2 vs 4
json.dump(R, open(f"{PD}/template.json", "w"), indent=1)
print(json.dumps({k: R[k] for k in ("modal_pattern_by_parity", "modal_pattern_by_pada_number", "consistency", "consistency_reliable_only", "constant_M_accuracy_baseline",
                                     "exact_modal_pattern_share_full_padas", "class_accuracy_by_part", "class_accuracy_by_5min", "padas_with_all8", "reliable_padas")}, indent=1))
for p in ("odd", "even"):
    print(p, [(t["n"], round(t["median"]), [round(v) for v in t["ci95"]]) for t in R["template_by_parity"][p]])
print("line2-line1:", {p: [(d["pos"], round(d["median_later_minus_earlier_cents"], 1), [round(v, 1) for v in d["ci95"]]) for d in cmp[p]] for p in cmp})
