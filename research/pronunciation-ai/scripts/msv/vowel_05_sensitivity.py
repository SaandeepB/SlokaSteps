"""Stage V sensitivity checks: repeat headline statistics on ALL aksharas (no reliability filter) and dig into the
word-final a 'not present' cases. Run: source ~/SlokaSteps/ml/env.sh && python vowel_05_sensitivity.py"""
import json, numpy as np
from collections import Counter
import vowel_common as C
T = C.Tracks(); A = C.load_align(); R = {}
P = json.load(open(C.MSV + "/align/pauses.json"))
FLOOR = float(np.median([np.median(T.band["b_tot_100_8000"][T.sl(q["startS"] + .05, q["endS"] - .05)]) for q in P["majorPauses"] if T.sl(q["startS"] + .05, q["endS"] - .05).stop > T.sl(q["startS"] + .05, q["endS"] - .05).start]))
thr = FLOOR + 15
def ncls(ri):
    if ri + 1 >= len(A) or A[ri]["isGroupLast"] or A[ri + 1]["isGroupFirst"]: return None
    c = A[ri + 1]["onset"][:1]
    return "k/kh" if c in C.KK else "p/ph" if c in C.PP else "sibilant" if c in C.SIB else "other"
def d(x): return (x["nucleusEndS"] - x["nucleusStartS"]) * 1000
print("=== inline visarga nucleus excess over control, ALL aksharas (no reliability filter)")
for cls in ("k/kh", "p/ph", "sibilant"):
    for rel in (True, False):
        f = lambda x: x["nucleusOk"] and (x["durationReliable"] or not rel)
        vis = [x for x in A if x["mark"] == "visarga" and not x["isGroupLast"] and f(x) and ncls(x["ri"]) == cls and C.VQ.get(x["vowel"]) in ("a", "i", "u") and len(A[x["ri"] + 1]["onset"]) == 1]
        con = [x for x in A if x["mark"] == "" and x["coda"] == "" and not x["isGroupLast"] and f(x) and ncls(x["ri"]) == cls and C.VQ.get(x["vowel"]) in ("a", "i", "u") and x["weightReason"] == "short-open" and len(A[x["ri"] + 1]["onset"]) == 1]
        a_ = np.array([d(x) for x in vis]); b_ = np.array([d(x) for x in con])
        pt, lo, hi = C.boot(lambda v: np.mean(v[0]) - np.mean(v[1]), [(a_, np.array([x["lineInstance"] for x in vis])), (b_, np.array([x["lineInstance"] for x in con]))])
        print(f"  {cls:9s} {'reliable' if rel else 'all     '}: visarga n={len(a_)} mean {a_.mean():.0f} ms, control n={len(b_)} mean {b_.mean():.0f}; diff {pt:.0f} [{lo:.0f},{hi:.0f}]")
        R[f"vis_{cls}_{'rel' if rel else 'all'}"] = dict(n=len(a_), n_ctl=len(b_), diff=pt, lo=lo, hi=hi)
print("\n=== anusvara (after short vowel, before a stop) nucleus difference, reliable vs all")
for rel in (True, False):
    f = lambda x: x["nucleusOk"] and (x["durationReliable"] or not rel)
    stop = lambda c: c in ("k/kh", "p/ph")
    vis = [x for x in A if x["mark"] == "anusvara" and not x["isGroupLast"] and f(x) and x["vowelLength"] == "short" and (ncls(x["ri"]) in ("k/kh", "p/ph") or A[x["ri"] + 1]["onset"][:1] in "".join(C.STOP_PLACE))]
    con = [x for x in A if x["mark"] == "" and x["coda"] == "" and not x["isGroupLast"] and f(x) and x["weightReason"] == "short-open" and (ncls(x["ri"]) in ("k/kh", "p/ph") or (not A[x["ri"]]["isGroupLast"] and x["ri"] + 1 < len(A) and A[x["ri"] + 1]["onset"][:1] in "".join(C.STOP_PLACE)))]
    a_ = np.array([d(x) for x in vis]); b_ = np.array([d(x) for x in con])
    pt, lo, hi = C.boot(lambda v: np.mean(v[0]) - np.mean(v[1]), [(a_, np.array([x["lineInstance"] for x in vis])), (b_, np.array([x["lineInstance"] for x in con]))])
    print(f"  {'reliable' if rel else 'all     '}: anusvara n={len(a_)} mean {a_.mean():.0f}, control n={len(b_)} mean {b_.mean():.0f}; diff {pt:.1f} [{lo:.1f},{hi:.1f}]")
    R[f"anus_stop_{'rel' if rel else 'all'}"] = dict(n=len(a_), n_ctl=len(b_), diff=pt, lo=lo, hi=hi)
print("\n=== word-final a: which part of the 'present' criterion fails?")
for lab, wf in (("word-final a", True), ("medial a", False)):
    rs = [x for x in A if x["vowel"] == "अ" and x["weightReason"] == "short-open" and not x["isGroupLast"] and not x["mark"] and not x["coda"] and x["isWordFinal"] == wf and not x["isPadaFinal"] and x["nucleusOk"] and x["durationReliable"]]
    fails = Counter()
    for x in rs:
        f = C.feat(T, x["nucleusStartS"], x["nucleusEndS"])
        if f.get("nvo", 0) < 3: fails["<3 voiced frames"] += 1
        if f.get("vo_share", 0) < .8: fails["voiced share < 0.8"] += 1
        if f.get("lvl_tot", -99) < thr: fails["level below floor+15 dB"] += 1
    print(f"  {lab}: n={len(rs)} failing-criterion counts {dict(fails)}; nucleus ms of the failing-by-<3-frames cases: {sorted(set(round(d(x)) for x in rs if C.feat(T, x['nucleusStartS'], x['nucleusEndS']).get('nvo',0) < 3))}")
json.dump(R, open(C.OUTDIR + "/res_05.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
