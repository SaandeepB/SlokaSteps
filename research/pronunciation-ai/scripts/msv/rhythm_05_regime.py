"""
rhythm_05_regime.py -- timing regime: is the time a pada / line takes set by the number of aksharas,
by the number of matras (laghu 1, guru 2), or is it near-constant (beat-like)?

A. Regular anushtubh padas (8 aksharas): D7 = start of the 8th syllable minus start of the 1st (phonetic-syllable
   starts; 7 syllables inside the pada, so no final-lengthening and no ring-out). The akshara count is FIXED, so the
   only question is matras (7..13) vs constant. Models: const; a + b*matras; per-category costs (laghu, guru, long+conjunct...).
   5-fold cross-validation grouped by breath group; also tempo-free within-line difference
   (pada0 - pada1 of the same line vs their matra difference), which cancels line-to-line tempo.
B. Breath groups of all sizes (5..32 aksharas, all parts): D = last akshara's startS - first akshara's startS
   (orthographic starts), n-1 intervals. Models: const; a + b*(n-1); a + b*matras; both.
Headline = aksharas whose START is flagged `reliable` (only the two end points matter); sensitivity = all.
Run: source ~/SlokaSteps/ml/env.sh && python rhythm_05_regime.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/regime.json
"""
from __future__ import annotations

import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, majors, shorts, lines = R.load()
res = {"definition": __doc__}


def cv_rmse(X, y, folds, k=5, seed=R.SEED):
    rng = random.Random(seed)
    ug = sorted(set(folds))
    rng.shuffle(ug)
    fid = {g: i % k for i, g in enumerate(ug)}
    f = np.array([fid[g] for g in folds])
    err = []
    for i in range(k):
        tr, te = f != i, f == i
        if te.sum() == 0:
            continue
        b, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
        err.append((y[te] - X[te] @ b) ** 2)
    return float(np.sqrt(np.concatenate(err).mean()))


def fit(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ b
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return b, 1 - ss_res / ss_tot, float(np.sqrt(ss_res / len(y)))


def boot_slope(x, y, clusters, n=1000):
    rng = random.Random(R.SEED)
    ug = sorted(set(clusters))
    idx = {g: np.where(np.array(clusters) == g)[0] for g in ug}
    out = []
    for _ in range(n):
        s = np.concatenate([idx[ug[rng.randrange(len(ug))]] for _ in ug])
        out.append(np.polyfit(x[s], y[s], 1)[0])
    return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


# ------------------------------------------------------------------ A. padas
by = {}
for x in ak:
    if x["metre"] == "anushtubh" and x["padaForm"] in ("pathya", "even"):
        by.setdefault((x["lineInstance"], x["padaIndex"]), []).append(x)
rows = []
for (li, pi), xs in by.items():
    xs.sort(key=lambda x: x["posInPada"])
    if len(xs) != 8 or len({x["g"] for x in xs}) != 1 or xs[0]["psylStartS"] is None or xs[7]["psylStartS"] is None:
        continue
    cats = {"laghu": 0, "guru_simple": 0, "guru_combined": 0}
    for x in xs[:7]:
        if x["weight"] == "laghu":
            cats["laghu"] += 1
        elif "+" in x["weightReason"]:
            cats["guru_combined"] += 1
        else:
            cats["guru_simple"] += 1
    rows.append({"li": li, "pi": pi, "g": xs[0]["g"], "D7": xs[7]["psylStartS"] - xs[0]["psylStartS"], "mat": sum(x["matra"] for x in xs[:7]),
                 "cats": cats, "rel": xs[0]["reliable"] and xs[7]["reliable"], "t": xs[0]["startS"]})
res["A_n_padas_all"] = len(rows)
for label, sel in (("reliable ends", [r for r in rows if r["rel"]]), ("all", rows)):
    y = np.array([r["D7"] for r in sel])
    mat = np.array([r["mat"] for r in sel], dtype=float)
    g = [r["g"] for r in sel]
    X0 = np.ones((len(y), 1))
    X1 = np.column_stack([np.ones(len(y)), mat])
    X2 = np.array([[r["cats"]["laghu"], r["cats"]["guru_simple"], r["cats"]["guru_combined"]] for r in sel], dtype=float)
    b1, r2_1, rm1 = fit(X1, y)
    b2, r2_2, rm2 = fit(X2, y)
    X1o = mat.reshape(-1, 1)
    b1o, r2_1o, _ = fit(X1o, y)
    lo, hi = boot_slope(mat, y, g)
    # robust re-check excluding outliers beyond 3 MAD
    med = np.median(y); mad = np.median(np.abs(y - med)) * 1.4826
    keep = np.abs(y - med) < 3 * mad
    res["A_" + label.replace(" ", "_")] = {
        "n": len(y), "D7_mean_s": round(float(y.mean()), 3), "D7_sd_s": round(float(y.std()), 3), "D7_cv": round(float(y.std() / y.mean()), 3),
        "matras_mean": round(float(mat.mean()), 2), "matras_sd": round(float(mat.std()), 2), "matras_min_max": [int(mat.min()), int(mat.max())],
        "const_cv_rmse_s": round(cv_rmse(X0, y, g), 4), "matra_model_cv_rmse_s": round(cv_rmse(X1, y, g), 4), "category_model_cv_rmse_s": round(cv_rmse(X2, y, g), 4),
        "matra_through_origin": {"s_per_matra": round(float(b1o[0]), 4), "cv_rmse_s": round(cv_rmse(X1o, y, g), 4)},
        "matra_model": {"intercept_s": round(float(b1[0]), 3), "slope_s_per_matra": round(float(b1[1]), 4), "slope_ci95": [round(lo, 4), round(hi, 4)], "r2": round(r2_1, 3)},
        "category_costs_s": {"laghu": round(float(b2[0]), 4), "guru_simple": round(float(b2[1]), 4), "guru_combined": round(float(b2[2]), 4), "r2": round(r2_2, 3)},
        "pearson_r_D7_matras": round(float(np.corrcoef(mat, y)[0, 1]), 3),
        "outlier_trim_slope_s_per_matra": round(float(np.polyfit(mat[keep], y[keep], 1)[0]), 4), "n_trim": int(keep.sum())}
    # compensation: a pure matra-proportional regime predicts slope == guru-laghu difference (~0.128 s) ; a beat regime predicts 0
# within-line difference
lines_ = {}
for r in rows:
    lines_.setdefault(r["li"], {})[r["pi"]] = r
pairs = [(d[0], d[1]) for d in lines_.values() if 0 in d and 1 in d]
for label, flt in (("reliable ends", lambda a, b: a["rel"] and b["rel"]), ("all", lambda a, b: True)):
    pp = [(a, b) for a, b in pairs if flt(a, b)]
    dd = np.array([a["D7"] - b["D7"] for a, b in pp]); dm = np.array([a["mat"] - b["mat"] for a, b in pp], dtype=float)
    sl, ic = np.polyfit(dm, dd, 1)
    lo, hi = boot_slope(dm, dd, list(range(len(pp))))
    res["A_within_line_" + label.replace(" ", "_")] = {"n_lines": len(pp), "slope_s_per_matra": round(float(sl), 4), "slope_ci95": [round(lo, 4), round(hi, 4)],
                                                      "r": round(float(np.corrcoef(dm, dd)[0, 1]), 3), "matra_diff_mean": round(float(dm.mean()), 2), "matra_diff_sd": round(float(dm.std()), 2)}

# ------------------------------------------------------------------ B. breath groups of all sizes
grows = []
for gid, xs in groups.items():
    if len(xs) < 6 or xs[0]["groupSupportedBy"] != "both" or xs[0]["groupPatched"]:
        continue
    grows.append({"g": gid, "part": xs[0]["part"], "metre": xs[0]["metre"], "n": len(xs), "D": xs[-1]["startS"] - xs[0]["startS"],
                  "mat": sum(x["matra"] for x in xs[:-1]), "rel": xs[0]["reliable"] and xs[-1]["reliable"]})
for label, sel in (("reliable ends", [r for r in grows if r["rel"]]), ("all", grows)):
    y = np.array([r["D"] for r in sel]); n1 = np.array([r["n"] - 1 for r in sel], dtype=float); mat = np.array([r["mat"] for r in sel], dtype=float)
    g = [r["g"] for r in sel]
    out = {"n_groups": len(sel), "n_distinct_sizes": len(set(r["n"] for r in sel)), "n_min_max": [int(n1.min() + 1), int(n1.max() + 1)]}
    models = {"const": np.ones((len(y), 1)), "akshara_count": np.column_stack([np.ones(len(y)), n1]), "matras": np.column_stack([np.ones(len(y)), mat]),
              "both": np.column_stack([np.ones(len(y)), n1, mat]),
              "akshara_count_through_origin": n1.reshape(-1, 1), "matras_through_origin": mat.reshape(-1, 1)}
    for name, X in models.items():
        b, r2, rm = fit(X, y)
        out[name] = {"coef": [round(float(v), 4) for v in b], "r2": round(r2, 3), "cv_rmse_s": round(cv_rmse(X, y, g), 4)}
    # per-akshara and per-matra interval of one group = D/(n-1) and D/matras: their coefficients of variation
    out["cv_of_s_per_akshara"] = round(float(np.std(y / n1) / np.mean(y / n1)), 3)
    out["cv_of_s_per_matra"] = round(float(np.std(y / mat) / np.mean(y / mat)), 3)
    res["B_" + label.replace(" ", "_")] = out
# B restricted to a fixed size (16 aksharas, anushtubh): does the matra count still matter once n is fixed?
fx = [r for r in grows if r["n"] == 16 and r["metre"] == "anushtubh"]
for label, sel in (("reliable ends", [r for r in fx if r["rel"]]), ("all", fx)):
    y = np.array([r["D"] for r in sel]); mat = np.array([r["mat"] for r in sel], dtype=float)
    sl, ic = np.polyfit(mat, y, 1)
    lo, hi = boot_slope(mat, y, [r["g"] for r in sel])
    res["B_fixed16_" + label.replace(" ", "_")] = {"n": len(sel), "slope_s_per_matra": round(float(sl), 4), "slope_ci95": [round(lo, 4), round(hi, 4)],
                                                    "r": round(float(np.corrcoef(mat, y)[0, 1]), 3), "matras_range": [int(mat.min()), int(mat.max())],
                                                    "D_cv": round(float(y.std() / y.mean()), 3)}

# B2: only non-anushtubh groups (long metres and prose), where the akshara count varies within a metre
for label, flt in (("long metres", lambda r: r["metre"] not in ("anushtubh", "prose")), ("prose", lambda r: r["metre"] == "prose")):
    for rl, sel0 in (("reliable ends", [r for r in grows if r["rel"] and flt(r)]), ("all", [r for r in grows if flt(r)])):
        if len(sel0) < 8:
            res["B2_" + label.replace(" ", "_") + "_" + rl.replace(" ", "_")] = {"n_groups": len(sel0), "note": "too few"}
            continue
        y = np.array([r["D"] for r in sel0]); n1 = np.array([r["n"] - 1 for r in sel0], dtype=float); mat = np.array([r["mat"] for r in sel0], dtype=float)
        g = [r["g"] for r in sel0]
        out = {"n_groups": len(sel0), "n_range": [int(n1.min() + 1), int(n1.max() + 1)]}
        for name, X in {"const": np.ones((len(y), 1)), "akshara_count": np.column_stack([np.ones(len(y)), n1]), "matras": np.column_stack([np.ones(len(y)), mat])}.items():
            b, r2, rm = fit(X, y)
            out[name] = {"coef": [round(float(v), 4) for v in b], "r2": round(r2, 3), "cv_rmse_s": round(cv_rmse(X, y, g), 4)}
        res["B2_" + label.replace(" ", "_") + "_" + rl.replace(" ", "_")] = out
R.dump(res, "regime.json")
for k, v in res.items():
    if k != "definition":
        print("\n##", k, v)
