"""
rhythm_03_position.py -- position effects inside the anushtubh line (half-verse = 2 padas of 8) and the timing template.

Population: anushtubh aksharas whose padaForm is 'pathya' (odd pada) or 'even' (the regular forms; the vipula
variants are left out of the template and counted separately). Duration = phonetic-syllable duration (psyl).
Headline = durationReliable aksharas; sensitivity = all.

Outputs:
  * per padaIndex x posInPada x weight: n, mean, sd, CI (bootstrap by breath group), also in 'laghu units' (/ global laghu mean)
  * weight-adjusted position effect: residual = psyl - mean of the same weightReason category (body population), mean by position
  * lengthening at pada end (mid-line), half-verse end and verse end:
      - pada-end inside the line: psyl of the pada-final akshara (measurable: the next akshara starts it ends)
      - line-final in a 32-akshara breath group (no pause at the half-verse end): psyl
      - line-final that is the last akshara of a breath group: only 'start -> voice end' (ring-out included) is available
  * odd vs even pada comparison
Run: source ~/SlokaSteps/ml/env.sh && python rhythm_03_position.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/position.json
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, majors, shorts, lines = R.load()
anu = [x for x in ak if x["metre"] == "anushtubh" and x["padaForm"] in ("pathya", "even")]
vip = [x for x in ak if x["metre"] == "anushtubh" and x["padaForm"] not in ("pathya", "even", None)]


def okdur(x, rel):
    if x["isGroupLast"]:
        return None
    if rel and not x["durationReliable"]:
        return None
    return x["psylDurS"]


# reference means by weightReason category from the body (not pada-final) reliable anushtubh aksharas
body_ref = {}
for x in anu:
    v = okdur(x, True)
    if v is not None and not x["isPadaFinal"]:
        body_ref.setdefault(x["weightReason"], []).append(v)
cat_mean = {k: float(np.mean(v)) for k, v in body_ref.items() if len(v) >= 5}
laghu_mean = cat_mean["short-open"]
guru_mean = float(np.mean([v for k, vs in body_ref.items() if k != "short-open" for v in vs]))

res = {"definition": __doc__, "laghu_mean_ms": round(1000 * laghu_mean, 1), "guru_mean_ms": round(1000 * guru_mean, 1),
       "n_regular_anushtubh_aksharas": len(anu), "n_vipula_aksharas": len(vip)}


def cell_stats(vals_by_group):
    cl = [v for v in vals_by_group.values() if v]
    allv = [t for v in cl for t in v]
    if not allv:
        return None
    pt = R.boot_ci(cl, np.mean, 1000)
    return {"n": len(allv), "mean_ms": round(1000 * pt[0], 1), "ci95_ms": [round(1000 * pt[1], 1), round(1000 * pt[2], 1)],
            "sd_ms": round(1000 * float(np.std(allv)), 1), "mean_laghu_units": round(pt[0] / laghu_mean, 3)}


for rel in (True, False):
    tab = {}
    for pi in (0, 1):
        for pos in range(8):
            for w in ("laghu", "guru"):
                d = {}
                for x in anu:
                    if x["padaIndex"] == pi and x["posInPada"] == pos and x["weight"] == w:
                        v = okdur(x, rel)
                        if v is not None:
                            d.setdefault(x["g"], []).append(v)
                s = cell_stats(d)
                if s and s["n"] >= 5:
                    tab[f"padaIndex{pi}|pos{pos}|{w}"] = s
    res["position_table_" + ("reliable" if rel else "all")] = tab

# weight-adjusted residual by position (body only, pos 0-6) -- reliable
resid = {}
for x in anu:
    v = okdur(x, True)
    if v is None or x["isPadaFinal"] or x["weightReason"] not in cat_mean:
        continue
    resid.setdefault((x["padaIndex"], x["posInPada"]), {}).setdefault(x["g"], []).append(v - cat_mean[x["weightReason"]])
res["weight_adjusted_residual_ms"] = {}
for (pi, pos), d in sorted(resid.items()):
    cl = list(d.values())
    pt = R.boot_ci(cl, np.mean, 1000)
    res["weight_adjusted_residual_ms"][f"padaIndex{pi}|pos{pos}"] = {"n": sum(len(c) for c in cl), "mean_ms": round(1000 * pt[0], 1), "ci95_ms": [round(1000 * pt[1], 1), round(1000 * pt[2], 1)]}

# lengthening at ends
def ends(label, sel, getter, rel=True):
    d = {}
    for x in sel:
        if rel and not x["reliable"]:
            continue
        v = getter(x)
        if v is not None:
            d.setdefault(x["g"], []).append(v)
    return {"label": label, **(cell_stats(d) or {"n": 0})}


mid_pada_end = [x for x in anu if x["isPadaFinal"] and x["padaIndex"] == 0 and not x["isGroupLast"]]
line_final_mid = [x for x in anu if x["isLineFinal"] and not x["isGroupLast"]]
line_final_last = [x for x in anu if x["isLineFinal"] and x["isGroupLast"]]
res["ends"] = {}
for w in ("laghu", "guru"):
    res["ends"][f"body (not pada-final), weight {w}"] = ends(f"body {w}", [x for x in anu if not x["isPadaFinal"] and x["weight"] == w], lambda x: okdur(x, False), rel=False)
    res["ends"][f"pada end inside line, weight {w}"] = ends("pada end mid-line", [x for x in mid_pada_end if x["weight"] == w], lambda x: x["psylDurS"])
    res["ends"][f"line end inside a 32-akshara breath group, weight {w}"] = ends("line end, no pause", [x for x in line_final_mid if x["weight"] == w], lambda x: x["psylDurS"])
    res["ends"][f"line end = last akshara of breath group, START->VOICE END, weight {w}"] = ends("group-last start->voice end", [x for x in line_final_last if x["weight"] == w], lambda x: x["groupLastSpanS"])
# split line-final group-last by boundary type
for bt in ("half-verse-end", "verse-end"):
    res["ends"][f"group-last start->voice end, boundaryAfter {bt}"] = ends(bt, [x for x in line_final_last if x["boundaryAfter"] == bt], lambda x: x["groupLastSpanS"])
res["ends"]["group-last nucleus onset -> voice end (all weights)"] = ends("nuc->voice end", line_final_last, lambda x: round(x["voiceEndS"] - x["nucleusStartS"], 4) if x["nucleusStartS"] is not None else None)
# how much of the last akshara's span is ring-out: share of weight classes
w_last = [x["weight"] for x in line_final_last]
res["ends"]["share_guru_among_line_final_group_last"] = round(w_last.count("guru") / len(w_last), 3)

# odd vs even pada: total duration of positions 0-6 (psyl sum), same matras compared
def pada_rows():
    rows = []
    by = {}
    for x in anu:
        by.setdefault((x["lineInstance"], x["padaIndex"]), []).append(x)
    for (li, pi), xs in by.items():
        xs.sort(key=lambda x: x["posInPada"])
        if len(xs) != 8 or any(x["g"] != xs[0]["g"] for x in xs):
            continue
        # D7 = start of pos7 psyl - start of pos0 psyl: needs psylStart of both
        if xs[0]["psylStartS"] is None or xs[7]["psylStartS"] is None:
            continue
        rows.append({"li": li, "pi": pi, "g": xs[0]["g"], "form": xs[0]["padaForm"], "D7": xs[7]["psylStartS"] - xs[0]["psylStartS"],
                     "matras7": sum(x["matra"] for x in xs[:7]), "nGuru7": sum(1 for x in xs[:7] if x["weight"] == "guru"),
                     "relAll": all(x["durationReliable"] for x in xs[:7]), "t": xs[0]["startS"]})
    return rows


prow = pada_rows()
res["pada_D7"] = {"n_padas": len(prow)}
for pi in (0, 1):
    sel = [r for r in prow if r["pi"] == pi and r["relAll"]]
    arr = np.array([r["D7"] for r in sel])
    res["pada_D7"][f"padaIndex{pi}_reliable"] = {"n": len(sel), "mean_s": round(float(arr.mean()), 3), "pctiles_s": R.pct(arr, (10, 50, 90)),
                                                 "mean_matras_pos0to6": round(float(np.mean([r["matras7"] for r in sel])), 2)}

# odd (padaIndex 0) vs even (padaIndex 1): same position and weight, cells with n>=30 in both (reliable)
import random  # noqa: E402
odd_even = []
for pos in range(8):
    for w in ("laghu", "guru"):
        c = {}
        for pi in (0, 1):
            d = {}
            for x in anu:
                if x["padaIndex"] == pi and x["posInPada"] == pos and x["weight"] == w and not (pos == 7 and pi == 1):
                    v = okdur(x, True)
                    if v is not None:
                        d.setdefault(x["g"], []).append(v)
            c[pi] = d
        n0, n1 = sum(len(v) for v in c[0].values()), sum(len(v) for v in c[1].values())
        if n0 >= 30 and n1 >= 30:
            gids = sorted(set(c[0]) | set(c[1]))
            rng = random.Random(R.SEED)
            def diff(sel):
                a = [t for g in sel for t in c[0].get(g, [])]
                b = [t for g in sel for t in c[1].get(g, [])]
                return (np.mean(a) - np.mean(b)) if a and b else float("nan")
            pt = diff(gids)
            bs = [diff([gids[rng.randrange(len(gids))] for _ in gids]) for _ in range(1000)]
            odd_even.append({"pos": pos, "weight": w, "n_odd": n0, "n_even": n1, "odd_minus_even_ms": round(1000 * pt, 1),
                             "ci95_ms": [round(1000 * float(np.nanpercentile(bs, 2.5)), 1), round(1000 * float(np.nanpercentile(bs, 97.5)), 1)]})
res["odd_minus_even_same_cell"] = odd_even
R_all = prow

R.dump(res, "position.json")
print("laghu mean ms", res["laghu_mean_ms"], "guru mean ms", res["guru_mean_ms"], "n regular", len(anu), "vipula", len(vip))
print("\n## position table (reliable)")
for k, v in res["position_table_reliable"].items():
    print(f"  {k:<28} n={v['n']:<4} mean={v['mean_ms']:<6} ci={v['ci95_ms']} sd={v['sd_ms']} laghu-units={v['mean_laghu_units']}")
print("\n## weight-adjusted residuals (ms)")
for k, v in res["weight_adjusted_residual_ms"].items():
    print(f"  {k:<22} {v}")
print("\n## ends")
for k, v in res["ends"].items():
    print(f"  {k:<85} {v}")
print("\n## pada D7", res["pada_D7"])
print("\n## odd minus even"); [print(" ", r) for r in odd_even]
