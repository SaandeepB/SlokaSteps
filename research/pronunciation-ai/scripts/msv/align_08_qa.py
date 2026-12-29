"""
align_08_qa.py -- MSV study, ALIGNMENT stage, step 4: quality assurance of alignment.json (2026-12-21).
Every number the report quotes is printed here and saved to MSV_ROOT/align/qa.json.

Contents
  1. decode-vs-reference akshara error rate, overall / per part / per section run (strict and lenient), also with
     the breath groups whose text was fixed by a patch removed (the plan was built from the decode, so the
     error rate is CONDITIONAL on the plan: read it as "how well the decode agrees with the chosen text").
  2. share of aksharas flagged reliable, overall and per part, which criterion failed (R1..R5).
  3. aligner disagreement: starts (A - B), ends, B vs B' (shifted-grid MMS), for own / split starts.
  4. duration sanity of the primary timings.
  5. 20 random spot checks (seed 20261221): time, expected text, Su-srota decode and MMS greedy decode in the window.
  6. time ranges that could not be aligned / reliably aligned.
  7. where the app's own slokas occur (whole-line match and near matches).
Usage: python -I align_08_qa.py
"""
from __future__ import annotations

import difflib
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_common as AC  # noqa: E402
import align_plan as AP  # noqa: E402

SEED = 20261221


def q(x, p):
    return round(float(np.percentile(x, p)), 1) if len(x) else None


def dist_stats(v):
    v = np.asarray(v, dtype=float)
    a = np.abs(v)
    return {"n": int(len(v)), "medianSigned": q(v, 50), "medianAbs": q(a, 50), "p90Abs": q(a, 90), "p95Abs": q(a, 95), "p99Abs": q(a, 99),
            "within20": round(float((a <= 20).mean()), 3), "within60": round(float((a <= 60).mean()), 3)}


def edit_ratio(a: str, b: str) -> float:
    return difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio()


def main() -> None:
    AL = json.load(open(os.path.join(AC.ALIGN_DIR, "alignment.json"), encoding="utf-8"))
    R = AL["aksharas"]
    rec = json.load(open(os.path.join(AC.ALIGN_DIR, "as_recited.json"), encoding="utf-8"))
    DD = json.load(open(os.path.join(AC.ALIGN_DIR, "decode_differences.json"), encoding="utf-8"))
    out: dict = {"seed": SEED}
    N = len(R)
    # ---------------- 1. decode error rate
    groups_asr, toks, hyp = AC.asr_aksharas()
    nhyp_g = {}
    for h in hyp:
        nhyp_g[h["g"]] = nhyp_g.get(h["g"], 0) + 1
    by_g: dict[int, list[dict]] = {}
    for r in R:
        by_g.setdefault(r["g"], []).append(r)

    def rates(rows, with_ins=True):
        n = len(rows)
        c = {k: sum(r["decodeMatch"] == k for r in rows) for k in ("exact", "near", "sub", "del")}
        gs = {r["g"] for r in rows}
        ins = 0
        for g in gs:
            rg = by_g[g]
            matched = sum(r["decodeMatch"] != "del" for r in rg)
            ins += max(0, nhyp_g.get(g, 0) - matched) if with_ins and all(rr in rows for rr in []) else 0
        return n, c

    def block(rows):
        n = len(rows)
        gs = sorted({r["g"] for r in rows})
        ins = 0
        for g in gs:
            rg = by_g[g]
            matched = sum(r["decodeMatch"] != "del" for r in rg)
            ins += max(0, nhyp_g.get(g, 0) - matched)
        c = {k: sum(r["decodeMatch"] == k for r in rows) for k in ("exact", "near", "sub", "del")}
        strict = (c["near"] + c["sub"] + c["del"] + ins) / n * 100
        lenient = (c["sub"] + c["del"] + ins) / n * 100
        return {"n": n, **c, "inserted": ins, "strictErrorPct": round(strict, 2), "lenientErrorPct": round(lenient, 2)}
    out["decodeError"] = {"overall": block(R), "excludingPatchedGroups": block([r for r in R if not r["groupPatched"]]),
                          "patchedGroupsOnly": block([r for r in R if r["groupPatched"]])}
    parts = sorted({r["part"] for r in R}, key=lambda p: min(r["ri"] for r in R if r["part"] == p))
    out["decodeError"]["perPart"] = {p: block([r for r in R if r["part"] == p]) for p in parts}
    secs = sorted({r["sectionId"] for r in R}, key=lambda p: min(r["ri"] for r in R if r["sectionId"] == p))
    out["decodeError"]["perSection"] = {s: block([r for r in R if r["sectionId"] == s]) for s in secs}
    out["decodeError"]["byPositionInChant"] = {}
    for name, lo, hi in (("0-300 s", 0, 300), ("300-900 s", 300, 900), ("900-1500 s", 900, 1500), ("1500-1786 s", 1500, 1790)):
        rows = [r for r in R if lo <= r["startS"] < hi]
        out["decodeError"]["byPositionInChant"][name] = block(rows)
    # ---------------- 2. reliability
    rel = [r for r in R if r["reliable"]]
    out["reliable"] = {"overall": {"n": N, "reliable": len(rel), "pct": round(len(rel) / N * 100, 2)},
                       "perPart": {p: {"n": sum(r["part"] == p for r in R), "reliable": sum(r["part"] == p and r["reliable"] for r in R)} for p in parts},
                       "perSection": {s: {"n": sum(r["sectionId"] == s for r in R), "reliable": sum(r["sectionId"] == s and r["reliable"] for r in R)} for s in secs}}
    for d in list(out["reliable"]["perPart"].values()) + list(out["reliable"]["perSection"].values()):
        d["pct"] = round(d["reliable"] / d["n"] * 100, 1)
    crit = {}
    for c in ("R1-group-support", "R2-aligner-disagreement", "R3-mms-unstable", "R4-too-short", "R5-asr-sub", "R5-asr-del"):
        crit[c] = {"fails": sum(c in r["unreliableBecause"] for r in R), "onlyThisOne": sum(r["unreliableBecause"] == [c] for r in R)}
    out["reliable"]["criteria"] = crit
    out["reliable"]["byStartKind"] = {k: {"n": sum(r["ctcStartKind"] == k for r in R), "reliable": sum(r["ctcStartKind"] == k and r["reliable"] for r in R)} for k in ("own", "split")}
    # reliable runs: share of breath groups with all aksharas reliable
    full = sum(all(r["reliable"] for r in rg) for rg in by_g.values())
    out["reliable"]["breathGroupsAllReliable"] = {"groups": len(by_g), "allReliable": full}
    # ---------------- 3. disagreement
    own = [r for r in R if r["ctcStartKind"] == "own"]
    spl = [r for r in R if r["ctcStartKind"] == "split"]
    out["disagreement"] = {
        "startAminusB_all_ms": dist_stats([r["startDisagreementMs"] for r in R]),
        "startAminusB_own_ms": dist_stats([r["startDisagreementMs"] for r in own]),
        "startAminusB_split_ms": dist_stats([r["startDisagreementMs"] for r in spl]),
        "endAminusB_nonLast_ms": dist_stats([r["endDisagreementMs"] for r in R if r["endDisagreementMs"] is not None]),
        "startBprimeMinusB_ms": dist_stats([r["mmsShiftDisagreementMs"] for r in R]),
        "startAminusB_reliable_ms": dist_stats([r["startDisagreementMs"] for r in rel]),
        "note": "A = Su-srota CTC (40 ms grid), B = MMS_FA (20 ms grid), B' = MMS_FA with window grid shifted by 5 s. 'medianSigned' is the median of A - B.",
    }
    # ---------------- 4. duration sanity
    d = np.array([r["durationS"] for r in R])
    dl = np.array([r["durationS"] for r in R if not r["isGroupLast"]])
    out["durations"] = {"allMs": {p: round(float(np.percentile(d, p) * 1000)) for p in (1, 5, 25, 50, 75, 95, 99)},
                        "nonGroupLastMs": {p: round(float(np.percentile(dl, p) * 1000)) for p in (1, 5, 25, 50, 75, 95, 99)},
                        "shareUnder40ms": round(float((d < 0.04).mean()), 4), "shareUnder60ms": round(float((d < 0.06).mean()), 4),
                        "nucleusOkShare": round(float(np.mean([r["nucleusOk"] for r in R])), 4),
                        "mmsPosteriorMedian": round(float(np.median([r["mmsPosterior"] for r in R])), 3),
                        "mmsPosteriorP10": round(float(np.percentile([r["mmsPosterior"] for r in R], 10)), 3),
                        "ctcPosteriorMedian": round(float(np.median([r["ctcPosterior"] for r in R if r["ctcPosterior"] is not None])), 3),
                        "meanAksharaPerSecondInGroups": round(float(np.mean([len(rg) / (rg[-1]["voiceEndS"] - rg[0]["startS"]) for rg in by_g.values() if len(rg) >= 12])), 3)}
    # duration-reliable share and an internal validity check of the onset/nucleus split
    out["durationReliable"] = {"n": sum(r["durationReliable"] for r in R), "pct": round(sum(r["durationReliable"] for r in R) / N * 100, 2)}
    spans = {}
    for r in R:
        if r["durationReliable"] and r["nucleusOk"] and not r["isGroupLast"]:
            n_on = len(AC.cons_symbols(r["onset"]))
            spans.setdefault(min(n_on, 3), []).append(r["nucleusStartS"] - r["startS"])
    out["onsetSpanByOnsetConsonants_ms"] = {str(k): {"n": len(v), "median": round(float(np.median(v)) * 1000), "p25": round(float(np.percentile(v, 25)) * 1000), "p75": round(float(np.percentile(v, 75)) * 1000)} for k, v in sorted(spans.items())}
    print("durationReliable", out["durationReliable"], "onset span by n onset consonants", out["onsetSpanByOnsetConsonants_ms"])
    # ---------------- 5. spot checks
    rng = np.random.default_rng(SEED)
    M = AP.Mms()
    allt = np.array([r["startS"] for r in R])
    gids = sorted(by_g)
    spots = []
    picks = rng.choice(len(R), size=20, replace=False)
    # hyp aksharas per time
    hyp_t = np.array([h["startS"] for h in hyp])
    for pi in sorted(picks):
        r = R[int(pi)]
        t = r["startS"] + rng.uniform(-0.3, 0.3)
        w0, w1 = t - 0.8, t + 0.8
        exp = [x for x in R if w0 <= x["startS"] < w1]
        hs = [hyp[i] for i in np.where((hyp_t >= w0) & (hyp_t < w1))[0]]
        mg = M.greedy(w0, w1)
        exp_text = " ".join(x["text"] for x in exp)
        asr_text = " ".join(h["text"] for h in hs)
        exp_rom = "".join(x["roman"] for x in exp)
        # fraction of expected aksharas whose text appears in the decoded aksharas of the window
        asr_set = [h["text"] for h in hs]
        hit = sum(x["text"] in asr_set for x in exp) / max(len(exp), 1)
        spots.append({"centreS": round(float(t), 2), "windowS": [round(float(w0), 2), round(float(w1), 2)], "lineId": r["lineId"],
                      "expectedAksharas": exp_text, "susrotaDecodeInWindow": asr_text, "mmsGreedyInWindow": mg, "expectedMmsRoman": exp_rom,
                      "expectedAksharaTextFoundInSusrotaWindow": round(hit, 2), "mmsGreedyVsExpectedRomanRatio": round(edit_ratio(mg, exp_rom), 2),
                      "reliableShareInWindow": round(float(np.mean([x["reliable"] for x in exp])), 2) if exp else None})
    out["spotChecks"] = {"n": len(spots), "meanExpectedFoundInSusrota": round(float(np.mean([s["expectedAksharaTextFoundInSusrotaWindow"] for s in spots])), 3),
                         "meanMmsRatio": round(float(np.mean([s["mmsGreedyVsExpectedRomanRatio"] for s in spots])), 3), "items": spots}
    # ---------------- 6. ranges not aligned / not reliably aligned
    out["unreferenced"] = rec["unreferenced"]
    out["groupsNotSupportedByBoth"] = rec["groupsNotSupportedByBothModels"]
    runs, cur = [], None
    for r in R:
        if not r["reliable"]:
            if cur and r["ri"] == cur["riEnd"] + 1 and r["g"] == cur["g"]:
                cur["riEnd"], cur["endS"], cur["n"] = r["ri"], r["endS"], cur["n"] + 1
            else:
                if cur:
                    runs.append(cur)
                cur = {"g": r["g"], "riStart": r["ri"], "riEnd": r["ri"], "startS": r["startS"], "endS": r["endS"], "n": 1, "lineId": r["lineId"]}
        elif cur:
            runs.append(cur)
            cur = None
    if cur:
        runs.append(cur)
    long_runs = [x for x in runs if x["n"] >= 4]
    out["unreliableRuns"] = {"runsAll": len(runs), "runsOf4OrMore": len(long_runs), "aksharasInRunsOf4OrMore": sum(x["n"] for x in long_runs),
                             "secondsInRunsOf4OrMore": round(sum(x["endS"] - x["startS"] for x in long_runs), 1), "list": long_runs}
    voiced = sum(rg[-1]["voiceEndS"] - rg[0]["startS"] for rg in by_g.values())
    rel_s = sum(r["durationS"] for r in rel)
    out["coverage"] = {"recordingS": AC.DURATION_S, "alignedBreathGroupsS": round(voiced, 1), "alignedShareOfRecording": round(voiced / AC.DURATION_S, 4),
                       "reliableAksharaSeconds": round(rel_s, 1), "reliableShareOfAlignedSeconds": round(rel_s / sum(r["durationS"] for r in R), 4)}
    # ---------------- 7. app slokas
    app = json.load(open(os.path.join(AC.TEXT_DIR, "app_slokas_scansion.json"), encoding="utf-8"))
    norm = lambda s: "".join(ch for ch in s if ch not in " ।॥|।\u200c\u200d")
    lines_by_inst: dict[int, list[dict]] = {}
    for r in R:
        lines_by_inst.setdefault(r["lineInstance"], []).append(r)
    rec_lines = []
    for k, rs in sorted(lines_by_inst.items()):
        rec_lines.append({"k": k, "lineId": rs[0]["lineId"], "text": "".join(x["text"] for x in rs), "startS": rs[0]["startS"], "endS": rs[-1]["endS"], "n": len(rs)})
    matches = []
    for s in app["slokas"]:
        for ln in s["lines"]:
            for dl_ in ln["dandaLines"]:
                a = norm(dl_["text"])
                best = max(((edit_ratio(a, norm(l["text"])), l) for l in rec_lines), key=lambda x: x[0])
                matches.append({"slokaId": s["id"], "appLineId": ln["id"], "appText": dl_["text"], "bestRatio": round(best[0], 3), "recitedLineId": best[1]["lineId"],
                                "recitedText": best[1]["text"], "startS": best[1]["startS"], "endS": best[1]["endS"], "decodeMatchExactShare": None})
    for m in matches:
        rs = [r for r in R if r["lineId"] == m["recitedLineId"]]
        m["decodeMatchExactShare"] = round(float(np.mean([r["decodeMatch"] == "exact" for r in rs])), 3) if rs else None
        m["reliableShare"] = round(float(np.mean([r["reliable"] for r in rs])), 3) if rs else None
    out["appSlokaMatches"] = sorted(matches, key=lambda m: -m["bestRatio"])[:12]
    AC.dump(out, os.path.join(AC.ALIGN_DIR, "qa.json"))
    # print
    dd = {k: v for k, v in out["decodeError"].items() if k not in ("perSection",)}
    print(json.dumps(dd, indent=1))
    print(json.dumps(out["reliable"], indent=1))
    print(json.dumps(out["disagreement"], indent=1))
    print(json.dumps(out["durations"], indent=1))
    print(json.dumps(out["coverage"], indent=1))
    print(json.dumps({k: v for k, v in out["unreliableRuns"].items() if k != "list"}, indent=1))
    for s in spots:
        print(s["centreS"], s["lineId"], "|", s["expectedAksharas"], "|", s["susrotaDecodeInWindow"], "|", s["mmsGreedyInWindow"], "|", s["expectedAksharaTextFoundInSusrotaWindow"], s["mmsGreedyVsExpectedRomanRatio"])
    print({k: out["spotChecks"][k] for k in ("n", "meanExpectedFoundInSusrota", "meanMmsRatio")})
    for m in out["appSlokaMatches"][:6]:
        print(m)


if __name__ == "__main__":
    main()
