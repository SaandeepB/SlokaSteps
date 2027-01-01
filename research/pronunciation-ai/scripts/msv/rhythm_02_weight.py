"""
rhythm_02_weight.py -- laghu vs guru syllable durations, split by the cause of heaviness.

Population ("body"): aksharas that are not the last of a breath group (their end is the voice end, ring-out included)
and not pada-final (final lengthening / anceps), with a non-null duration of the chosen measure.
Headline = durationReliable aksharas. Sensitivity = all body aksharas. Duration measures:
  psyl = phonetic syllable (closing consonant of an intervocalic cluster belongs to the preceding syllable; rhythm_common.py)
  vv   = vowel onset -> next vowel onset (alignment `vowelIoiS`)
  orth = orthographic akshara duration (`durationS`)
  nuc  = vowel nucleus only (nucleusStartS -> nucleusEndS)
Ratios = mean(category) / mean(laghu); 95% CI by cluster bootstrap over breath groups (2000 resamples, seed fixed).
Also a position-matched laghu/guru ratio (anushtubh positions 0-3, where both weights occur).

Run: source ~/SlokaSteps/ml/env.sh && python rhythm_02_weight.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/weight.json
"""
from __future__ import annotations

import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, majors, shorts, lines = R.load()
CAT = {"short-open": "laghu", "long-vowel": "guru: long vowel", "conjunct-follows": "guru: short vowel + conjunct follows",
       "anusvara": "guru: short vowel + anusvara", "visarga": "guru: short vowel + visarga", "final-consonant": "guru: short vowel + final consonant"}


def cat_of(x):
    return CAT.get(x["weightReason"], "guru: combined causes (" + x["weightReason"] + ")")


def nuc(x):
    return round(x["nucleusEndS"] - x["nucleusStartS"], 4) if x.get("nucleusOk") and x["nucleusEndS"] is not None and x["nucleusStartS"] is not None else None


MEAS = {"psyl": lambda x: x["psylDurS"], "vv": lambda x: x["vvS"], "orth": lambda x: x["origS"], "nuc": nuc}


def body(metre=None, reliable_only=True, measure="psyl", part=None):
    out = []
    for x in ak:
        if x["isGroupLast"] or x["isPadaFinal"]:
            continue
        if metre and x["metre"] != metre:
            continue
        if part and x["part"] != part:
            continue
        if reliable_only and not x["durationReliable"]:
            continue
        v = MEAS[measure](x)
        if v is None:
            continue
        out.append((x, v))
    return out


def by_cat(pop, key=cat_of):
    d = {}
    for x, v in pop:
        d.setdefault(key(x), {}).setdefault(x["g"], []).append(v)
    return d


def ratio_table(pop, label):
    d = by_cat(pop)
    gids = sorted({x["g"] for x, _ in pop})
    lag = [d.get("laghu", {}).get(g, []) for g in gids]
    rows = []
    for c, cd in sorted(d.items(), key=lambda kv: (kv[0] != "laghu", -sum(len(v) for v in kv[1].values()))):
        n = sum(len(v) for v in cd.values())
        vals = [t for v in cd.values() for t in v]
        arr = np.array(vals)
        num = [cd.get(g, []) for g in gids]
        r = R.boot_ratio(num, lag) if c != "laghu" else (1.0, 1.0, 1.0)
        rows.append({"category": c, "n": n, "mean_ms": round(1000 * float(arr.mean()), 1), "median_ms": round(1000 * float(np.median(arr)), 1),
                     "sd_ms": round(1000 * float(arr.std()), 1), "ratio_to_laghu": round(r[0], 3), "ratio_ci95": [round(r[1], 3), round(r[2], 3)]})
    allg = [t for x, t in pop if x["weight"] == "guru"]
    numg = [[t for x, t in pop if x["g"] == g and x["weight"] == "guru"] for g in gids]
    rg = R.boot_ratio(numg, lag)
    rows.append({"category": "ALL guru pooled", "n": len(allg), "mean_ms": round(1000 * float(np.mean(allg)), 1), "median_ms": round(1000 * float(np.median(allg)), 1),
                 "sd_ms": round(1000 * float(np.std(allg)), 1), "ratio_to_laghu": round(rg[0], 3), "ratio_ci95": [round(rg[1], 3), round(rg[2], 3)]})
    return {"label": label, "n_total": len(pop), "rows": rows}


def matched_position(measure, reliable_only, metre="anushtubh", positions=(0, 1, 2, 3)):
    """mean over positions of (guru mean / laghu mean at that position); bootstrap by group."""
    pop = [(x, v) for x, v in body(metre, reliable_only, measure) if x["posInPada"] in positions]
    gids = sorted({x["g"] for x, _ in pop})
    idx = {g: i for i, g in enumerate(gids)}
    cell = {}
    for x, v in pop:
        cell.setdefault((x["posInPada"], x["weight"]), {}).setdefault(idx[x["g"]], []).append(v)
    k = len(gids)

    def stat(sel):
        rs = []
        for p in positions:
            n = [v for i in sel for v in cell.get((p, "guru"), {}).get(i, [])]
            d = [v for i in sel for v in cell.get((p, "laghu"), {}).get(i, [])]
            if n and d:
                rs.append(np.mean(n) / np.mean(d))
        return float(np.mean(rs)) if rs else float("nan"), rs
    pt, per = stat(range(k))
    rng = random.Random(R.SEED)
    vals = [stat([rng.randrange(k) for _ in range(k)])[0] for _ in range(1000)]
    cnt = {p: {w: sum(len(v) for v in cell.get((p, w), {}).values()) for w in ("laghu", "guru")} for p in positions}
    return {"measure": measure, "reliable_only": reliable_only, "positions": list(positions), "per_position_ratio": [round(r, 3) for r in per],
            "counts": cnt, "mean_of_position_ratios": round(pt, 3),
            "ci95": [round(float(np.nanpercentile(vals, 2.5)), 3), round(float(np.nanpercentile(vals, 97.5)), 3)]}


res = {"definition": __doc__, "tables": {}}
for measure in ("psyl", "vv", "orth", "nuc"):
    for rel in (True, False):
        for metre in ("anushtubh", None):
            lab = f"{measure} | {'durationReliable only' if rel else 'all body aksharas'} | {metre or 'all metres + prose'}"
            res["tables"][lab] = ratio_table(body(metre, rel, measure), lab)
res["matched_position"] = [matched_position(m, r) for m in ("psyl", "vv", "orth") for r in (True, False)]

# per metre / prose (psyl, reliable) -- laghu and guru overall, only where counts allow
per_metre = {}
for met in ("anushtubh", "prose", "sragdhara", "upajati", "mandakranta", "vamshastha", "shalini", "jagati-unidentified"):
    pop = body(met, True, "psyl")
    nl = sum(1 for x, _ in pop if x["weight"] == "laghu")
    ng = sum(1 for x, _ in pop if x["weight"] == "guru")
    if nl >= 5 and ng >= 5:
        t = ratio_table(pop, met)
        gr = [r for r in t["rows"] if r["category"] == "ALL guru pooled"][0]
        lr = [r for r in t["rows"] if r["category"] == "laghu"][0]
        per_metre[met] = {"n_laghu": nl, "n_guru": ng, "laghu_mean_ms": lr["mean_ms"], "guru_mean_ms": gr["mean_ms"], "ratio": gr["ratio_to_laghu"], "ci95": gr["ratio_ci95"]}
    else:
        per_metre[met] = {"n_laghu": nl, "n_guru": ng, "note": "too few for a ratio"}
res["per_metre_psyl_reliable"] = per_metre

# per part, anushtubh only
per_part = {}
for part in ("invocation", "purva-pithika", "dhyana", "nama", "uttara-pithika"):
    pop = body("anushtubh", True, "psyl", part)
    nl = sum(1 for x, _ in pop if x["weight"] == "laghu")
    ng = sum(1 for x, _ in pop if x["weight"] == "guru")
    if nl >= 20 and ng >= 20:
        t = ratio_table(pop, part)
        gr = [r for r in t["rows"] if r["category"] == "ALL guru pooled"][0]
        per_part[part] = {"n_laghu": nl, "n_guru": ng, "ratio": gr["ratio_to_laghu"], "ci95": gr["ratio_ci95"]}
    else:
        per_part[part] = {"n_laghu": nl, "n_guru": ng, "note": "too few"}
res["per_part_anushtubh_psyl_reliable"] = per_part

# duration distribution of laghu and guru (psyl, anushtubh, reliable): percentiles, and share of guru shorter than median laghu
pop = body("anushtubh", True, "psyl")
lv = np.array([v for x, v in pop if x["weight"] == "laghu"])
gv = np.array([v for x, v in pop if x["weight"] == "guru"])
res["distribution_anushtubh_psyl_reliable"] = {
    "laghu": {"n": len(lv), **{k: round(1000 * v, 0) for k, v in R.pct(lv, (5, 25, 50, 75, 95)).items()}},
    "guru": {"n": len(gv), **{k: round(1000 * v, 0) for k, v in R.pct(gv, (5, 25, 50, 75, 95)).items()}},
    "share_of_guru_shorter_than_median_laghu": round(float((gv < np.median(lv)).mean()), 3),
    "share_of_laghu_longer_than_median_guru": round(float((lv > np.median(gv)).mean()), 3)}
# is the guru:laghu separation predicted by weight? AUC (probability a random guru is longer than a random laghu)
from scipy.stats import mannwhitneyu  # noqa: E402
u = mannwhitneyu(gv, lv, alternative="greater")
res["distribution_anushtubh_psyl_reliable"]["auc_guru_longer_than_laghu"] = round(float(u.statistic / (len(gv) * len(lv))), 3)

R.dump(res, "weight.json")
for lab, t in res["tables"].items():
    if lab.startswith("psyl") or "anushtubh" in lab and lab.startswith("vv"):
        print("\n##", lab, "n =", t["n_total"])
        for r in t["rows"]:
            print(f"  {r['category'][:62]:<62} n={r['n']:<5} mean={r['mean_ms']:<6} med={r['median_ms']:<6} sd={r['sd_ms']:<6} ratio={r['ratio_to_laghu']} {r['ratio_ci95']}")
print("\n## all-pooled ratios by measure")
for lab, t in res["tables"].items():
    g = [r for r in t["rows"] if r["category"] == "ALL guru pooled"][0]
    l = [r for r in t["rows"] if r["category"] == "laghu"][0]
    print(f"  {lab:<70} laghu {l['mean_ms']:<6} guru {g['mean_ms']:<6} ratio {g['ratio_to_laghu']} {g['ratio_ci95']} (n laghu {l['n']}, guru {g['n']})")
print("\n## matched positions"); [print(" ", m) for m in res["matched_position"]]
print("\n## per metre"); [print(" ", k, v) for k, v in per_metre.items()]
print("\n## per part"); [print(" ", k, v) for k, v in per_part.items()]
print("\n## distribution", res["distribution_anushtubh_psyl_reliable"])
