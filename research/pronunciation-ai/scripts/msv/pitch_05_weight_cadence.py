"""pitch_05_weight_cadence.py -- (Q4) cadences, (Q5) syllable weight vs pitch, (Q7) movement inside nuclei, for anushtubh padas.

Inputs as pitch_04. Q5: for each parity x position, the akshara pitch split by weight (guru/laghu) and by vowelLength;
compare medians with a bootstrap CI over aksharas; also the share of aksharas that depart from the position's modal level class
and whether departures are more frequent for one weight. Q4: pitch step into / at pada-final position, pause-adjacent
within-syllable movement. Q7: slope/range inside nuclei, validated with Praat-vs-pYIN agreement.
Outputs: ml/msv/analysis/pitch/weight_cadence.json (private aggregate).
Usage: source ml/env.sh; python -I pitch_05_weight_cadence.py
"""
import json, os
from collections import defaultdict, Counter
import numpy as np

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]
P = {r["ri"]: r for r in json.load(open(f"{PD}/akshara_pitch.json"))}
T = json.load(open(f"{PD}/template.json")); rng = np.random.default_rng(20261221)
lev = lambda c: "L" if c < -100 else ("H" if c > 40 else "M")
pat = T["modal_pattern_by_parity"]
padas = defaultdict(list)
for a in A:
    if a["metre"] == "anushtubh" and a["kind"] == "verse": padas[(a["lineInstance"], a["padaIndex"])].append(a)
recs = []
for (li, pi), v in padas.items():
    if len(v) != 8: continue
    half = int(v[0]["lineId"].split(".")[-1]); no = (half - 1) * 2 + pi + 1
    for j, a in enumerate(v):
        p = P[a["ri"]]
        recs.append({"no": no, "par": "odd" if no % 2 else "even", "pos": j + 1, "weight": a["weight"], "vl": a["vowelLength"], "reason": a["weightReason"],
                     "mid": p.get("mid") if p.get("ok") else None, "p": p, "a": a, "rel": a["reliable"], "wfinal": a["isWordFinal"], "wfirst": (j == 0 or v[j - 1]["isWordFinal"])})
R = {}
# ---------- Q5 weight
def bdiff(x, y):
    b = [np.median(rng.choice(y, len(y))) - np.median(rng.choice(x, len(x))) for _ in range(400)]
    return float(np.median(y) - np.median(x)), [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]
w = []
for par in ("odd", "even"):
    for pos in range(1, 9):
        s = [r for r in recs if r["par"] == par and r["pos"] == pos and r["mid"] is not None]
        g = np.array([r["mid"] for r in s if r["weight"] == "guru"]); l = np.array([r["mid"] for r in s if r["weight"] == "laghu"])
        row = {"par": par, "pos": pos, "n_guru": int(len(g)), "n_laghu": int(len(l)), "modal_class": pat[par][pos - 1]}
        if len(g) >= 15 and len(l) >= 15:
            d, ci = bdiff(l, g); row["median_guru_minus_laghu_cents"] = d; row["ci95"] = ci
            row["share_off_modal_guru"] = float(np.mean([lev(v) != pat[par][pos - 1] for v in g])); row["share_off_modal_laghu"] = float(np.mean([lev(v) != pat[par][pos - 1] for v in l]))
        w.append(row)
R["weight_by_position"] = w
# variance explained: position(x parity) template vs position + weight template
y = np.array([r["mid"] for r in recs if r["mid"] is not None]); keys = [(r["par"], r["pos"]) for r in recs if r["mid"] is not None]
keysw = [(r["par"], r["pos"], r["weight"]) for r in recs if r["mid"] is not None]
def r2(keyl):
    d = defaultdict(list)
    for k, v in zip(keyl, y): d[k].append(v)
    mu = {k: np.mean(v) for k, v in d.items()}; pred = np.array([mu[k] for k in keyl])
    return float(1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2))
R["variance_explained_in_sample"] = {"n": int(len(y)), "position_x_parity": r2(keys), "position_x_parity_x_weight": r2(keysw)}
# weight alone, ignoring position
wl = np.array([r["weight"] == "guru" for r in recs if r["mid"] is not None])
R["weight_alone_ignoring_position"] = {"median_guru": float(np.median(y[wl])), "median_laghu": float(np.median(y[~wl])), "n_guru": int(wl.sum()), "n_laghu": int((~wl).sum()),
    "r2_weight_alone": float(1 - np.sum((y - np.where(wl, y[wl].mean(), y[~wl].mean())) ** 2) / np.sum((y - y.mean()) ** 2))}
# departures from modal class: by weight, where both weights occur
dep = Counter(); tot = Counter()
for r in recs:
    if r["mid"] is None: continue
    k = (r["par"], r["pos"], r["weight"]); tot[k] += 1; dep[k] += lev(r["mid"]) != pat[r["par"]][r["pos"] - 1]
R["departure_share_by_cell"] = {f"{k[0]}-{k[1]}-{k[2]}": {"n": tot[k], "off_modal": dep[k] / tot[k]} for k in sorted(tot)}
R["overall_departure_share"] = sum(dep.values()) / sum(tot.values()); R["overall_departure_n"] = [int(sum(dep.values())), int(sum(tot.values()))]
# departure rate vs word boundary, vs weight, vs reliable
def depshare(f):
    s = [r for r in recs if r["mid"] is not None and f(r)]; return {"n": len(s), "off": float(np.mean([lev(r["mid"]) != pat[r["par"]][r["pos"] - 1] for r in s]))}
R["departure_by_flag"] = {"reliable": depshare(lambda r: r["rel"]), "unreliable": depshare(lambda r: not r["rel"]), "guru": depshare(lambda r: r["weight"] == "guru"), "laghu": depshare(lambda r: r["weight"] == "laghu"),
                          "pos1": depshare(lambda r: r["pos"] == 1), "pos2_8": depshare(lambda r: r["pos"] > 1)}
# pitch of a position vs the pada form (pathya vs others), odd padas pos 5-7 & even
fm = defaultdict(list)
for r in recs:
    if r["mid"] is not None: fm[(r["a"]["padaForm"])].append(lev(r["mid"]) == pat[r["par"]][r["pos"] - 1])
R["modal_match_by_padaForm"] = {k: {"n_aksharas": len(v), "match": float(np.mean(v))} for k, v in fm.items()}
# ---------- Q4 cadence : pada-final akshara (pos 8) and its approach
cad = {}
for no in (1, 2, 3, 4):
    s = [r for r in recs if r["no"] == no and r["pos"] == 8 and r["mid"] is not None]
    prev = {r["a"]["ri"]: r for r in recs if r["no"] == no and r["pos"] == 7 and r["mid"] is not None}
    steps = [r["mid"] - prev[r["a"]["ri"] - 1]["mid"] for r in s if (r["a"]["ri"] - 1) in prev]
    early = [r["p"]["early"] for r in s if "early" in r["p"] and "late" in r["p"]]; late = [r["p"]["late"] for r in s if "early" in r["p"] and "late" in r["p"]]
    sl = [r["p"]["slope"] for r in s if "slope" in r["p"]]
    glast = [r for r in s if r["a"]["isGroupLast"]]
    cad[str(no)] = {"n_final_with_pitch": len(s), "median_final_cents": float(np.median([r["mid"] for r in s])),
                    "median_step_from_pos7_cents": float(np.median(steps)) if steps else None, "n_step": len(steps),
                    "median_late_minus_early_within_final_nucleus_cents": float(np.median(np.array(late) - np.array(early))) if early else None, "n_le": len(early),
                    "median_slope_cents_per_s": float(np.median(sl)) if sl else None, "n_slope": len(sl),
                    "n_group_last": len(glast),
                    "median_late_minus_early_group_last": float(np.median([r["p"]["late"] - r["p"]["early"] for r in glast if "early" in r["p"] and "late" in r["p"]])) if glast else None}
R["pada_final_cadence_by_pada_number"] = cad
# non-final comparison: same stat on all non-final nuclei
nf = [r for r in recs if r["pos"] < 8 and "early" in r["p"] and "late" in r["p"]]
R["late_minus_early_nonfinal_median"] = {"n": len(nf), "median": float(np.median([r["p"]["late"] - r["p"]["early"] for r in nf]))}
# step sizes between consecutive aksharas inside padas (are note changes abrupt?): |mid(j+1)-mid(j)| by whether template level changes
chg, same = [], []
byk = {(r["no"], r["a"]["lineInstance"], r["pos"]): r for r in recs}
for r in recs:
    n = byk.get((r["no"], r["a"]["lineInstance"], r["pos"] + 1))
    if n and r["mid"] is not None and n["mid"] is not None:
        (chg if pat[r["par"]][r["pos"] - 1] != pat[r["par"]][r["pos"]] else same).append(abs(n["mid"] - r["mid"]))
R["adjacent_step_abs_cents"] = {"template_level_changes": {"n": len(chg), "median": float(np.median(chg))}, "same_level": {"n": len(same), "median": float(np.median(same)), "p90": float(np.percentile(same, 90))}}
# ---------- Q7 within-syllable movement over ALL aksharas with >=8 clean frames
allp = [p for p in P.values() if "slope" in p]
sl = np.array([p["slope"] for p in allp]); rg = np.array([p["rng"] for p in allp]); nd = np.array([p["nucDur"] for p in allp])
R["movement_all"] = {"n": len(allp), "median_nucleus_dur_s": float(np.median(nd)), "median_abs_slope_cents_per_s": float(np.median(np.abs(sl))), "p90_abs_slope": float(np.percentile(np.abs(sl), 90)),
                     "range_p10_90_median": float(np.median(rg)), "range_p90": float(np.percentile(rg, 90)), "share_range_ge_50": float(np.mean(rg >= 50)), "share_range_ge_100": float(np.mean(rg >= 100))}
both = [p for p in allp if "slopePraat" in p and "slopePyin" in p]
sp = np.array([p["slopePraat"] for p in both]); sy = np.array([p["slopePyin"] for p in both]); rp = np.array([p["rngPraat"] for p in both]); ry = np.array([p["rngPyin"] for p in both])
R["movement_tracker_agreement"] = {"n": len(both), "slope_corr_praat_pyin": float(np.corrcoef(sp, sy)[0, 1]), "range_corr": float(np.corrcoef(rp, ry)[0, 1]),
                                   "median_abs_range_diff_cents": float(np.median(np.abs(rp - ry)))}
# known contrast: nuclei of aksharas whose next akshara is on a different template level (should glide at the end) vs steady ones
# use signed slope toward the next level
gl, st = [], []
for r in recs:
    n = byk.get((r["no"], r["a"]["lineInstance"], r["pos"] + 1))
    if n is None or "rng" not in r["p"] or r["mid"] is None or n["mid"] is None: continue
    (gl if pat[r["par"]][r["pos"] - 1] != pat[r["par"]][r["pos"]] else st).append(r["p"]["rng"])
R["movement_known_contrast"] = {"range_before_a_level_change": {"n": len(gl), "median": float(np.median(gl))}, "range_before_same_level": {"n": len(st), "median": float(np.median(st))}}
# range distribution on steady (same-level, mid-pada) nuclei
R["movement_steady_nuclei"] = {"n": len(st), "p50": float(np.percentile(st, 50)), "p75": float(np.percentile(st, 75)), "p90": float(np.percentile(st, 90)), "p95": float(np.percentile(st, 95))}
# first/central/late within-nucleus medians relative to the template level for steady notes: does the note start sharp or scoop?
dev = {"early": [], "mid": [], "late": []}
for r in recs:
    p = r["p"]
    if r["mid"] is None or "early" not in p or "late" not in p: continue
    lvl = {"L": -197.0, "M": -3.0, "H": 78.0}[pat[r["par"]][r["pos"] - 1]]
    if r["pos"] < 8 and pat[r["par"]][r["pos"] - 1] == pat[r["par"]][min(r["pos"], 7)]:
        dev["early"].append(p["early"] - lvl); dev["mid"].append(p["mid"] - lvl); dev["late"].append(p["late"] - lvl)
R["offset_from_note_level_cents_median"] = {k: {"n": len(v), "median": float(np.median(v)), "p25": float(np.percentile(v, 25)), "p75": float(np.percentile(v, 75))} for k, v in dev.items()}
json.dump(R, open(f"{PD}/weight_cadence.json", "w"), indent=1)
print(json.dumps(R, indent=1))
