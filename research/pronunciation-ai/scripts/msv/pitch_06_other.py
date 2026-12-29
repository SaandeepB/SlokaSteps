"""pitch_06_other.py -- (Q6) long metres and prose vs anushtubh; plus glide-in test, odd-pada pickup, final-fall CI.

Long metres: padas of the same metre and parity compared pairwise (r over positions both measured) against a within-pada
position-shuffle baseline (2000 shuffles each pair). Small n by construction (2-8 padas per metre) -> measured-weak.
Prose: share of the 3 level classes, spread, and how often consecutive prose aksharas change level.
Glide-in: offset of the first third of a nucleus from the akshara's own level (modal level of its class), split by
whether the previous akshara is on a different level.
Outputs: ml/msv/analysis/pitch/other.json (private aggregate).
Usage: source ml/env.sh; python -I pitch_06_other.py
"""
import json, os
from collections import defaultdict, Counter
import numpy as np

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]
P = {r["ri"]: r for r in json.load(open(f"{PD}/akshara_pitch.json"))}
T = json.load(open(f"{PD}/template.json")); rng = np.random.default_rng(20261221)
lev = lambda c: "L" if c < -100 else ("H" if c > 40 else "M")
LV = {"L": -197.0, "M": -3.0, "H": 78.0}
R = {}
def mid(a): p = P[a["ri"]]; return p["mid"] if p.get("ok") else np.nan
# ---- long metres
pad = defaultdict(list)
for a in A:
    if a["kind"] == "verse" and a["metre"] != "anushtubh": pad[(a["lineInstance"], a["padaIndex"])].append(a)
byM = defaultdict(list)
for (li, pi), v in sorted(pad.items()):
    half = int(v[0]["lineId"].split(".")[-1]); no = (half - 1) * 2 + pi + 1
    byM[(v[0]["metre"], len(v))].append({"no": no, "par": "odd" if no % 2 else "even", "c": np.array([mid(a) for a in v]), "id": v[0]["lineId"]})
def r_(x, y):
    g = ~np.isnan(x) & ~np.isnan(y)
    if g.sum() < 6 or np.std(x[g]) == 0 or np.std(y[g]) == 0: return np.nan
    return float(np.corrcoef(x[g], y[g])[0, 1])
def pairs(items):
    out = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            if items[i]["par"] != items[j]["par"]: continue
            x, y = items[i]["c"], items[j]["c"]; r = r_(x, y)
            sh = []
            for _ in range(2000):
                xs = x.copy(); g = ~np.isnan(xs); t = xs[g].copy(); rng.shuffle(t); xs[g] = t; sh.append(r_(xs, y))
            sh = np.array(sh); out.append({"a": items[i]["id"], "b": items[j]["id"], "par": items[i]["par"], "r": r, "p_shuffle_ge": float(np.nanmean(sh >= r)) if not np.isnan(r) else None})
    return out
R["long_metres"] = {}
for (m, n), items in byM.items():
    cls = Counter(lev(v) for it in items for v in it["c"] if not np.isnan(v)); tot = sum(cls.values())
    R["long_metres"][f"{m}:{n}"] = {"n_padas": len(items), "level_share": {k: cls[k] / tot for k in "LMH"}, "n_aksharas": tot, "pairs": pairs(items),
        "pada_strings": {it["id"] + "/p" + str(it["no"]): "".join("?" if np.isnan(v) else lev(v) for v in it["c"]) for it in items}}
# 11-syllable metres pooled (shalini + upajati)
pool = [it for (m, n), items in byM.items() if n == 11 for it in items]
R["pooled_11syll_pairs"] = pairs(pool); 
pr = [p["r"] for p in R["pooled_11syll_pairs"] if p["r"] == p["r"]]
R["pooled_11syll_summary"] = {"n_padas": len(pool), "n_pairs": len(pr), "median_r": float(np.median(pr)), "share_r_gt_0.8": float(np.mean(np.array(pr) > 0.8)), "share_p_lt_0.01": float(np.mean([p["p_shuffle_ge"] < 0.01 for p in R["pooled_11syll_pairs"] if p["r"] == p["r"]]))}
# across-pairs, from the END of the pada (cadence-aligned) for 11-syllable pooled: last 4 positions
# ---- level shares by part/kind
sh = {}
for key in (("prose", None), ("verse", "anushtubh"), ("verse", "long")):
    s = [a for a in A if (a["kind"] == key[0]) and ((key[1] is None) or (key[1] == "anushtubh" and a["metre"] == "anushtubh") or (key[1] == "long" and a["metre"] != "anushtubh"))]
    v = np.array([mid(a) for a in s]); v = v[~np.isnan(v)]
    c = Counter(lev(x) for x in v)
    sh["/".join(str(k) for k in key)] = {"n": int(len(v)), "share_L": c["L"] / len(v), "share_M": c["M"] / len(v), "share_H": c["H"] / len(v), "median": float(np.median(v)), "iqr": [float(np.percentile(v, 25)), float(np.percentile(v, 75))],
                                         "span_p5_p95": [float(np.percentile(v, 5)), float(np.percentile(v, 95))]}
R["level_share_by_kind"] = sh
# prose: how often consecutive aksharas change level, and its lines
prose = defaultdict(list)
for a in A:
    if a["kind"] == "prose": prose[a["lineInstance"]].append(a)
chg = tot = 0; lens = []
for v in prose.values():
    c = [mid(a) for a in v]
    for x, y in zip(c, c[1:]):
        if not np.isnan(x) and not np.isnan(y): tot += 1; chg += lev(x) != lev(y)
R["prose_level_change_rate"] = {"n_pairs": tot, "share_changing": chg / tot, "n_lines": len(prose)}
chg = tot = 0
for a, b in zip(A, A[1:]):
    if a["kind"] == "verse" and a["metre"] == "anushtubh" and b["lineInstance"] == a["lineInstance"] and a["padaIndex"] == b["padaIndex"]:
        x, y = mid(a), mid(b)
        if not np.isnan(x) and not np.isnan(y): tot += 1; chg += lev(x) != lev(y)
R["anushtubh_level_change_rate"] = {"n_pairs": tot, "share_changing": chg / tot}
by_part = {}
for part in sorted({a["part"] for a in A}):
    v = np.array([mid(a) for a in A if a["part"] == part]); v = v[~np.isnan(v)]
    if len(v) < 40: continue
    c = Counter(lev(x) for x in v); by_part[part] = {"n": int(len(v)), "L": c["L"] / len(v), "M": c["M"] / len(v), "H": c["H"] / len(v)}
R["level_share_by_part"] = by_part
# prose parts of the reciting level: do prose stretches share the M level used by anushtubh? (median of M-class)
# ---- glide-in
padA = defaultdict(list)
for a in A:
    if a["kind"] == "verse" and a["metre"] == "anushtubh": padA[(a["lineInstance"], a["padaIndex"])].append(a)
patm = T["modal_pattern_by_parity"]; gin = {"after_level_change": {"early": [], "mid": []}, "same_level": {"early": [], "mid": []}}; d_prev = {"up": [], "down": []}
for (li, pi), v in padA.items():
    if len(v) != 8: continue
    no = (int(v[0]["lineId"].split(".")[-1]) - 1) * 2 + pi + 1; par = "odd" if no % 2 else "even"
    for j in range(1, 8):
        p = P[v[j]["ri"]]; q = P[v[j - 1]["ri"]]
        if not (p.get("ok") and "early" in p and q.get("ok")): continue
        own = LV[patm[par][j]]; prev = LV[patm[par][j - 1]]
        k = "after_level_change" if own != prev else "same_level"
        sgn = 1 if prev > own else (-1 if prev < own else 0)   # +1: coming from above
        if k == "same_level": gin[k]["early"].append(p["early"] - own); gin[k]["mid"].append(p["mid"] - own)
        else: gin[k]["early"].append((p["early"] - own) * sgn); gin[k]["mid"].append((p["mid"] - own) * sgn)  # positive = displaced toward the previous note
R["glide_in_offset_cents_median_(positive_means_displaced_toward_previous_note)"] = {k: {n: {"n": len(x), "median": float(np.median(x)), "p25": float(np.percentile(x, 25)), "p75": float(np.percentile(x, 75))} for n, x in d.items()} for k, d in gin.items()}
# ---- odd pada pickup (position 1)
c = Counter()
for (li, pi), v in padA.items():
    if len(v) != 8 or pi != 0: continue
    p = P[v[0]["ri"]]
    if p.get("ok"): c[(v[0]["weight"], lev(p["mid"]))] += 1
R["odd_pada_pos1_by_weight_and_level"] = {f"{k[0]}-{k[1]}": n for k, n in sorted(c.items())}
# ---- final-fall CI: pooled pada-final late-minus-early vs non-final, bootstrap
fin, nonf = [], []
for (li, pi), v in padA.items():
    if len(v) != 8: continue
    for j, a in enumerate(v):
        p = P[a["ri"]]
        if "early" in p and "late" in p and p.get("ok"): (fin if j == 7 else nonf).append(p["late"] - p["early"])
fin, nonf = np.array(fin), np.array(nonf)
b = [np.median(rng.choice(fin, len(fin))) - np.median(rng.choice(nonf, len(nonf))) for _ in range(500)]
R["final_fall"] = {"n_final": len(fin), "n_nonfinal": len(nonf), "median_final": float(np.median(fin)), "median_nonfinal": float(np.median(nonf)), "diff_ci95": [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]}
json.dump(R, open(f"{PD}/other.json", "w"), indent=1)
print(json.dumps({k: v for k, v in R.items() if k != "long_metres"}, indent=1))
for k, v in R["long_metres"].items():
    print(k, v["n_padas"], {a: round(b, 2) for a, b in v["level_share"].items()}, [(p["par"], round(p["r"], 2) if p["r"] == p["r"] else None, p["p_shuffle_ge"]) for p in v["pairs"]])
