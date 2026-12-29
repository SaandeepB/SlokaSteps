"""
rhythm_04_pauses.py -- where the pauses fall, how long they are, how many half-verses per voiced stretch.

Terms (as in the alignment stage): a breath group is a voiced stretch between pauses of >= 0.30 s ("majorPauses");
`shortPauses` are 0.12-0.30 s INSIDE groups; `microDips` < 0.12 s (probably consonant closures, inferred by the front end).
"breath" is only the front end's duration class: nothing here detects an inhalation.
Durations: `durationS` (level-based, +-0.03 s) and `alignedGapS` (next group's first akshara start minus this group's voice end).

Run: source ~/SlokaSteps/ml/env.sh && python rhythm_04_pauses.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/pauses.json
"""
from __future__ import annotations

import collections
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, majors, shorts, lines = R.load()
byri = {x["ri"]: x for x in ak}
res = {"definition": __doc__}


def summ(vals, label):
    v = np.asarray(vals, dtype=float)
    if len(v) == 0:
        return {"label": label, "n": 0}
    pt = R.boot_ci([[x] for x in v], np.median, 1000)
    return {"label": label, "n": int(len(v)), "median_s": round(float(np.median(v)), 3), "median_ci95": [round(pt[1], 3), round(pt[2], 3)],
            "mean_s": round(float(v.mean()), 3), **R.pct(v, (10, 25, 75, 90)), "min_s": round(float(v.min()), 3), "max_s": round(float(v.max()), 3)}


# annotate major pauses with the part of the akshara before (or after for the file start)
for p in majors:
    ref = byri.get(p["afterRi"]) if p["afterRi"] is not None else byri.get(p["beforeRi"])
    p["part"] = ref["part"] if ref else None
    p["metreBefore"] = byri[p["afterRi"]]["metre"] if p["afterRi"] is not None else None

# ---- 1 counts and durations by boundary type
bt = collections.defaultdict(list)
btg = collections.defaultdict(list)
for p in majors:
    bt[p["boundaryType"]].append(p["durationS"])
    if p["alignedGapS"] is not None:
        btg[p["boundaryType"]].append(p["alignedGapS"])
res["major_by_boundary_durationS"] = {k: summ(v, k) for k, v in sorted(bt.items(), key=lambda kv: -len(kv[1]))}
res["major_by_boundary_alignedGapS"] = {k: summ(v, k) for k, v in sorted(btg.items(), key=lambda kv: -len(kv[1]))}
res["major_all"] = summ([p["durationS"] for p in majors if p["boundaryType"] != "file-start"], "all major excl file-start")

# ---- 2 by part x boundary
pp = collections.defaultdict(list)
for p in majors:
    if p["part"] and p["boundaryType"] != "file-start":
        pp[(p["part"], p["boundaryType"])].append(p["durationS"])
res["major_by_part_boundary"] = {f"{a}|{b}": summ(v, f"{a}|{b}") for (a, b), v in sorted(pp.items()) if len(v) >= 5}
ppa = collections.defaultdict(list)
for p in majors:
    if p["part"] and p["boundaryType"] != "file-start":
        ppa[p["part"]].append(p["durationS"])
res["major_by_part_any_boundary"] = {k: summ(v, k) for k, v in ppa.items()}

# ---- 3 half-verse-end vs verse-end (nama anushtubh) : unpaired and paired by verse
nh = [p["durationS"] for p in majors if p["boundaryType"] == "half-verse-end" and p["part"] == "nama"]
nv = [p["durationS"] for p in majors if p["boundaryType"] == "verse-end" and p["part"] == "nama"]
u = mannwhitneyu(nv, nh, alternative="two-sided")
res["nama_half_vs_verse_end"] = {"n_half": len(nh), "n_verse": len(nv), "median_half_s": round(float(np.median(nh)), 3), "median_verse_s": round(float(np.median(nv)), 3),
                                 "mann_whitney_p": float(u.pvalue)}
unit_pause = {}
for p in majors:
    if p["afterLineId"] and p["part"] == "nama" and p["boundaryType"] in ("half-verse-end", "verse-end"):
        unit, ln = p["afterLineId"].rsplit(".", 1)
        unit_pause.setdefault(unit, {})[p["boundaryType"]] = p["durationS"]
paired = [(d["half-verse-end"], d["verse-end"]) for d in unit_pause.values() if len(d) == 2]
if paired:
    diff = np.array([b - a for a, b in paired])
    pt = R.boot_ci([[x] for x in diff], np.mean, 2000)
    res["nama_paired_verse_minus_half_s"] = {"n_pairs": len(paired), "mean_diff_s": round(float(diff.mean()), 3), "ci95": [round(pt[1], 3), round(pt[2], 3)],
                                             "share_verse_longer": round(float((diff > 0).mean()), 3)}

# ---- 4 short pauses and micro dips (inside groups)
sp = collections.Counter(s["boundaryType"] for s in shorts)
res["short_pauses_0.12_0.30"] = {"n": len(shorts), "by_boundaryType": dict(sp), "followed_by_word_boundary": sum(1 for s in shorts if s["followedByWordBoundary"]),
                                 "duration": summ([s["durationS"] for s in shorts], "short")}
n_inside = sum(1 for s in shorts if s["boundaryType"] == "inside-pada")
res["short_pauses_0.12_0.30"]["inside_pada"] = n_inside
res["short_pauses_0.12_0.30"]["per_1000_aksharas"] = round(1000 * len(shorts) / len(ak), 2)

# ---- 5 breath groups: lines per group, aksharas, duration, matras per group
lines_by = {l["k"]: l for l in lines}
grows = []
for gid, xs in groups.items():
    li = sorted({x["lineInstance"] for x in xs})
    halfverses = sum(1 for x in xs if x["boundaryAfter"] in ("half-verse-end", "verse-end"))
    grows.append({"g": gid, "part": xs[0]["part"], "kind": xs[0]["kind"], "n": len(xs), "lineInstances": len(li), "dur": xs[-1]["voiceEndS"] - xs[0]["startS"],
                  "metre": xs[0]["metre"], "t": xs[0]["startS"], "endsWith": xs[-1]["boundaryAfter"], "nPadaEnds": sum(1 for x in xs if x["isPadaFinal"]),
                  "supported": xs[0]["groupSupportedBy"], "patched": xs[0]["groupPatched"]})
res["groups"] = {"n": len(grows), "lines_per_group_counts": dict(collections.Counter(g["lineInstances"] for g in grows)),
                 "aksharas_per_group_counts_top": dict(collections.Counter(g["n"] for g in grows).most_common(8))}
anu_groups = [g for g in grows if g["metre"] == "anushtubh" and g["part"] == "nama"]
res["groups"]["nama_anushtubh_groups_n"] = len(anu_groups)
res["groups"]["nama_anushtubh_aksharas_per_group"] = dict(collections.Counter(g["n"] for g in anu_groups))
res["groups"]["nama_half_verses_per_group"] = dict(collections.Counter(g["lineInstances"] for g in anu_groups))
res["groups"]["voiced_duration_by_part"] = {}
for part in ("invocation", "purva-pithika", "nyasa", "dhyana", "nama", "uttara-pithika"):
    d = [g["dur"] for g in grows if g["part"] == part]
    res["groups"]["voiced_duration_by_part"][part] = {**summ(d, part), "mean_aksharas": round(float(np.mean([g["n"] for g in grows if g["part"] == part])), 1)}
res["groups"]["longest_voiced_stretches_s"] = sorted([(round(g["dur"], 2), g["n"], g["part"]) for g in grows], reverse=True)[:6]

# 32-akshara anushtubh groups (two half-verses with no >= 0.30 s pause between): what is at the line junction? short pause?
j = [g for g in grows if g["lineInstances"] == 2]
res["two_halfverse_groups"] = {"n": len(j), "by_part": dict(collections.Counter(g["part"] for g in j))}
# the short pauses sitting at half-verse ends inside such groups
res["two_halfverse_groups"]["short_pause_at_junction"] = sum(1 for s in shorts if s["boundaryType"] in ("half-verse-end", "verse-end"))

# ---- 6 time budget: share of the span that is pauses, per part
spans = {}
for part in ("invocation", "purva-pithika", "nyasa", "dhyana", "nama", "uttara-pithika"):
    xs = [x for x in ak if x["part"] == part]
    t0, t1 = xs[0]["startS"], xs[-1]["voiceEndS"]
    pz = sum(p["durationS"] for p in majors if p["startS"] >= t0 and p["endS"] <= t1)
    spans[part] = {"span_s": round(t1 - t0, 1), "major_pause_s": round(pz, 1), "pause_share": round(pz / (t1 - t0), 3)}
res["pause_share_by_part"] = spans

# ---- 7 pause drift across the recording (nama), correlation with the preceding group's duration
nama_p = [(p["startS"], p["durationS"], p["afterRi"]) for p in majors if p["part"] == "nama" and p["boundaryType"] in ("half-verse-end", "verse-end")]
t = np.array([a for a, _, _ in nama_p]); d = np.array([b for _, b, _ in nama_p])
res["nama_pause_vs_time"] = {"n": len(t), "pearson_r": round(float(np.corrcoef(t, d)[0, 1]), 3)}
prev_dur = []
for s, dd, ri in nama_p:
    gx = groups[byri[ri]["g"]]
    prev_dur.append(gx[-1]["voiceEndS"] - gx[0]["startS"])
res["nama_pause_vs_preceding_group_duration"] = {"pearson_r": round(float(np.corrcoef(prev_dur, d)[0, 1]), 3)}


# ---- 8 what follows each structural boundary: major pause / short pause / nothing >= 0.12 s
maj_after = {p["afterRi"] for p in majors if p["afterRi"] is not None}
sh_after = {p["afterRi"] for p in shorts}
fol = {}
for x in ak:
    b = x["boundaryAfter"]
    if b == "inside-pada" or x["ri"] == len(ak) - 1:
        continue
    d = fol.setdefault(b, {"n": 0, "major_pause_ge_0.30": 0, "short_pause_0.12_0.30": 0, "no_pause_ge_0.12": 0})
    d["n"] += 1
    if x["ri"] in maj_after:
        d["major_pause_ge_0.30"] += 1
    elif x["ri"] in sh_after:
        d["short_pause_0.12_0.30"] += 1
    else:
        d["no_pause_ge_0.12"] += 1
res["what_follows_each_boundary"] = fol
wb = {"n_word_boundaries_inside_pada": 0, "major": 0, "short": 0}
for x in ak:
    if x["boundaryAfter"] == "inside-pada" and x["isWordFinal"]:
        wb["n_word_boundaries_inside_pada"] += 1
        wb["major"] += x["ri"] in maj_after
        wb["short"] += x["ri"] in sh_after
res["word_boundaries_inside_pada"] = wb
R.dump(res, "pauses.json")
for k in ("major_by_boundary_durationS", "major_by_boundary_alignedGapS", "major_by_part_boundary", "major_by_part_any_boundary"):
    print("\n##", k)
    for kk, v in res[k].items():
        print(" ", kk, {a: b for a, b in v.items() if a != "label"})
for k in ("nama_half_vs_verse_end", "nama_paired_verse_minus_half_s", "short_pauses_0.12_0.30", "groups", "two_halfverse_groups", "pause_share_by_part", "nama_pause_vs_time", "what_follows_each_boundary", "word_boundaries_inside_pada", "nama_pause_vs_preceding_group_duration"):
    print("\n##", k, res.get(k))
