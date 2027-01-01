"""
rhythm_06_shukla_template.py -- (7) how the one verse that is also in the app (Shuklambaradharam, inv-v001, 6.94-15.65 s)
was timed, and (8) a descriptive timing template for an anushtubh half-verse, validated against the recording's own lines.

Template = per-syllable-class durations (psyl), a pada-end term, a line-final term and a pause range, all taken from
anushtubh aksharas of this recording. Validation: 5-fold cross-validation (grouped by breath group) of the predicted
duration of a 16-akshara anushtubh line, first-syllable start to the start of the 16th syllable (15 syllables, so no ring-out),
against three baselines (constant, aksharas x constant, matras x constant). The per-akshara table of the Shukla verse stays under
~/SlokaSteps/ml/msv/analysis/rhythm/ and is not printed in full here (only aggregates and the line-level numbers).

Run: source ~/SlokaSteps/ml/env.sh && python rhythm_06_shukla_template.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/shukla_template.json  (+ shukla_table.json, private)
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

# ----------------------------------------------------------------------------- Shukla
sh = [x for x in ak if x["lineId"].startswith("inv-v001")]
tab = [{"i": i, "pada": x["padaIndex"], "pos": x["posInPada"], "text": x["text"], "weight": x["weight"], "reason": x["weightReason"], "start": x["startS"],
        "psyl_ms": None if x["psylDurS"] is None else round(1000 * x["psylDurS"]), "orth_ms": None if x["origS"] is None else round(1000 * x["origS"]),
        "reliable": x["reliable"], "durationReliable": x["durationReliable"], "span_to_voice_end_ms": None if x["groupLastSpanS"] is None else round(1000 * x["groupLastSpanS"])}
       for i, x in enumerate(sh)]
import json  # noqa: E402
json.dump(tab, open(os.path.join(R.OUT, "shukla_table.json"), "w"), ensure_ascii=False, indent=1)

cls = {"laghu": lambda x: x["weight"] == "laghu", "guru": lambda x: x["weight"] == "guru"}
ref = {}
for c, f in cls.items():
    v = [x["psylDurS"] for x in ak if x["metre"] == "anushtubh" and x["durationReliable"] and not x["isPadaFinal"] and not x["isGroupLast"] and f(x) and x["psylDurS"] is not None]
    ref[c] = (float(np.mean(v)), float(np.std(v)))
res["shukla"] = {"n": len(sh), "note": "single instance: no confidence interval is possible; compared with the distribution over 310 anushtubh breath groups"}
for ln in ("inv-v001.1", "inv-v001.2"):
    xs = [x for x in sh if x["lineId"] == ln]
    body = [x for x in xs if not x["isPadaFinal"] and not x["isGroupLast"] and x["psylDurS"] is not None]
    res["shukla"][ln] = {
        "start_s": xs[0]["startS"], "voice_end_s": xs[0]["voiceEndS"], "ak_per_s": round(len(xs) / (xs[0]["voiceEndS"] - xs[0]["startS"]), 3),
        "laghu_mean_ms": round(1000 * float(np.mean([x["psylDurS"] for x in body if x["weight"] == "laghu"])), 0),
        "n_laghu_body": sum(1 for x in body if x["weight"] == "laghu"),
        "guru_mean_ms": round(1000 * float(np.mean([x["psylDurS"] for x in body if x["weight"] == "guru"])), 0),
        "n_guru_body": sum(1 for x in body if x["weight"] == "guru"),
        "pada_end_mid_line": [{"text": x["text"], "weight": x["weight"], "psyl_ms": round(1000 * x["psylDurS"])} for x in xs if x["isPadaFinal"] and not x["isGroupLast"]],
        "last_akshara_start_to_voice_end_ms": round(1000 * xs[-1]["groupLastSpanS"]),
        "all_reliable": all(x["reliable"] for x in xs), "n_unreliable": sum(1 for x in xs if not x["reliable"])}
res["shukla"]["pause_between_lines_s"] = {"majorPause_durationS": [p["durationS"] for p in majors if p["afterLineId"] == "inv-v001.1"],
                                          "alignedGapS": [p["alignedGapS"] for p in majors if p["afterLineId"] == "inv-v001.1"]}
# where Shukla sits in the recording's distribution (anushtubh 16-akshara breath groups)
g16 = [(gid, xs) for gid, xs in groups.items() if len(xs) == 16 and xs[0]["metre"] == "anushtubh"]
tempi = np.array([16 / (xs[-1]["voiceEndS"] - xs[0]["startS"]) for _, xs in g16])
res["shukla"]["percentile_of_line_tempo_among_310_anushtubh_lines"] = {
    ln: round(float((tempi < res["shukla"][ln]["ak_per_s"]).mean() * 100), 1) for ln in ("inv-v001.1", "inv-v001.2")}
lastspan = np.array([xs[-1]["groupLastSpanS"] for _, xs in g16])
res["shukla"]["percentile_of_last_akshara_span_among_anushtubh_lines"] = {
    ln: round(float((lastspan < res["shukla"][ln]["last_akshara_start_to_voice_end_ms"] / 1000).mean() * 100), 1) for ln in ("inv-v001.1", "inv-v001.2")}
hp = np.array([p["durationS"] for p in majors if p["boundaryType"] == "half-verse-end"])
res["shukla"]["percentile_of_pause_among_168_half_verse_end_pauses"] = round(float((hp < 0.46).mean() * 100), 1)
# Shukla's four padas: D7 vs the recording's matra regression is in rhythm_05; here just D7 and matras
pad = []
for pi in (0, 1):
    for ln in ("inv-v001.1", "inv-v001.2"):
        xs = sorted([x for x in sh if x["lineId"] == ln and x["padaIndex"] == pi], key=lambda x: x["posInPada"])
        pad.append({"line": ln, "pada": pi, "matras_pos0_6": sum(x["matra"] for x in xs[:7]), "D7_s": round(xs[7]["psylStartS"] - xs[0]["psylStartS"], 3)})
res["shukla"]["padas"] = pad

# ----------------------------------------------------------------------------- template (CV validated)
def cls_of(x, padafinal=False):
    if padafinal:
        return "padaend_" + x["weight"]
    if x["weight"] == "laghu":
        return "laghu"
    return "guru_combined" if "+" in x["weightReason"] else "guru_simple"


lines_ = []
for gid, xs in g16:
    xs = sorted(xs, key=lambda x: x["posInLine"])
    if any(x["psylDurS"] is None for x in xs[:15]) or not (xs[0]["reliable"] and xs[15]["reliable"]) or xs[0]["groupSupportedBy"] != "both" or xs[0]["groupPatched"]:
        continue
    cnt = {}
    for x in xs[:15]:
        c = cls_of(x, x["isPadaFinal"])
        cnt[c] = cnt.get(c, 0) + 1
    D = sum(x["psylDurS"] for x in xs[:15])
    lines_.append({"g": gid, "D": D, "cnt": cnt, "mat": sum(x["matra"] for x in xs[:15]), "part": xs[0]["part"],
                   "final_span": xs[15]["groupLastSpanS"], "final_weight": xs[15]["weight"], "t": xs[0]["startS"]})
CL = ["laghu", "guru_simple", "guru_combined", "padaend_laghu", "padaend_guru"]
Xall = np.array([[r["cnt"].get(c, 0) for c in CL] for r in lines_], dtype=float)
y = np.array([r["D"] for r in lines_])
mat = np.array([r["mat"] for r in lines_], dtype=float)
gs = [r["g"] for r in lines_]
rng = random.Random(R.SEED)
ug = sorted(set(gs)); rng.shuffle(ug)
fid = {g: i % 5 for i, g in enumerate(ug)}
f = np.array([fid[g] for g in gs])
preds = {k: np.zeros(len(y)) for k in ("class template", "constant", "15 x constant", "matras x constant")}
for k in range(5):
    tr, te = f != k, f == k
    b, *_ = np.linalg.lstsq(Xall[tr], y[tr], rcond=None)
    preds["class template"][te] = Xall[te] @ b
    preds["constant"][te] = y[tr].mean()
    preds["15 x constant"][te] = y[tr].mean()
    c = float((y[tr] / mat[tr]).mean())
    preds["matras x constant"][te] = c * mat[te]
val = {}
for k, p in preds.items():
    e = (p - y) / y
    val[k] = {"median_abs_pct_error": round(float(np.median(np.abs(e)) * 100), 2), "p90_abs_pct_error": round(float(np.percentile(np.abs(e), 90)) * 100, 2),
              "share_within_5pct": round(float((np.abs(e) <= 0.05).mean()), 3), "share_within_10pct": round(float((np.abs(e) <= 0.10).mean()), 3)}
b_full, *_ = np.linalg.lstsq(Xall, y, rcond=None)
res["template_validation_16ak_lines"] = {"n_lines": len(y), "line_duration_mean_s": round(float(y.mean()), 3), "line_duration_cv": round(float(y.std() / y.mean()), 3), "models": val,
                                          "note": "'15 x constant' equals 'constant' because the akshara count is fixed at 15 intervals; kept for the reader"}
res["template_class_costs_ms"] = {c: round(1000 * float(v), 0) for c, v in zip(CL, b_full)}

# ----------------------------------------------------------------------------- template ranges (percentiles of single syllables / pauses / lines)
def ranges(sel, getter):
    v = np.array([getter(x) for x in sel if getter(x) is not None])
    return {"n": int(len(v)), **{k: round(1000 * val_, 0) for k, val_ in R.pct(v, (10, 50, 90)).items()}} if len(v) else {"n": 0}


rel_body = [x for x in ak if x["metre"] == "anushtubh" and x["durationReliable"] and not x["isPadaFinal"] and not x["isGroupLast"]]
res["template_ranges_ms"] = {
    "laghu_body": ranges([x for x in rel_body if x["weight"] == "laghu"], lambda x: x["psylDurS"]),
    "guru_simple_body": ranges([x for x in rel_body if x["weight"] == "guru" and "+" not in x["weightReason"]], lambda x: x["psylDurS"]),
    "guru_combined_body (long vowel + conjunct etc.)": ranges([x for x in rel_body if x["weight"] == "guru" and "+" in x["weightReason"]], lambda x: x["psylDurS"]),
    "pada_end_mid_line_guru": ranges([x for x in ak if x["metre"] == "anushtubh" and x["isPadaFinal"] and not x["isGroupLast"] and x["weight"] == "guru" and x["durationReliable"]], lambda x: x["psylDurS"]),
    "line_final_last_akshara_start_to_voice_end": ranges([xs[-1] for _, xs in g16 if xs[-1]["reliable"]], lambda x: x["groupLastSpanS"]),
    "line_duration_pos0_to_pos15_start (16 syllables, no ring-out) ": ranges([{"D": r["D"]} for r in lines_], lambda r: r["D"]),
}
res["template_ranges_ms"]["note"] = "p10/p50/p90 across single syllables or lines of this recording; these are spreads of a human recitation, not tolerances"

R.dump(res, "shukla_template.json")
for k, v in res.items():
    if k != "definition":
        print("\n##", k); print(json.dumps(v, indent=1, ensure_ascii=False)[:3500])
