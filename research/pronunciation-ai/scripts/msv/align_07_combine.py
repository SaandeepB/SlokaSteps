"""
align_07_combine.py -- MSV study, ALIGNMENT stage, step 3: combine the two aligners into the delivered files
(2026-12-21). Inputs: recited_plan.json, as_recited.json, fine.json (align_03 / align_05), the front end's
msv_pauses.json and msv_token_stream.json.

Outputs (MSV_ROOT/align): alignment.json, alignment.csv, pauses.json, decode_differences.json.

DECISIONS WRITTEN DOWN BEFORE ANY DOWNSTREAM STATISTIC WAS COMPUTED
  PRIMARY ALIGNER: aligner B (MMS_FA, 20 ms frames, one start per akshara) is primary, unless the acoustic
  check (align_06_acoustic_check.py, which uses neither model) shows it is worse than A. Result: it was not
  worse (see the report), so startS = mmsStartS and endS = start of the next akshara in the same breath
  group (the last akshara of a group ends where the voice dies away: the front end's extStartS).

  RELIABLE (a TIMING flag, not a claim that the pronunciation is right). An akshara is reliable iff ALL hold
    R1 its breath group's text is supported by BOTH models (support >= calibrated thresholds of align_03),
    R2 |A start - B start| <= 60 ms (1.5 Su-srota frames, 3 MMS frames),
    R3 |B start - B' start| <= 40 ms (B' = MMS emissions recomputed with the window grid shifted by 5 s:
       a stability check of B, not a third aligner),
    R4 primary duration >= 40 ms (shorter means two aksharas collapsed onto neighbouring frames),
    R5 the Su-srota greedy decode contains this akshara: matched exactly or nearly (aspirate / retroflex /
       sibilant / vowel-length / nasal near-miss, align_common.key_distance <= 0.66), i.e. not substituted
       beyond that and not missing.
  The 60/40 ms tolerances were fixed after seeing only the aggregate A-B disagreement printed by align_05
  (p90 80 ms, p95 100 ms) and before any per-akshara flag or any statistic on the chant was computed.

BOUNDARY TYPES (boundaryAfter, the kind of boundary that follows an akshara in the reference structure):
  inside-pada | pada-end | half-verse-end (end of line 1 of a 2-line verse) | verse-end (end of the last line
  of a verse unit) | prose-line-end | unit-end (end of a prose/label unit) | section-end (the last recited
  akshara of a section; overrides the others). Word ends are the separate boolean isWordFinal.

No code is copied from the Su-srota repository.
"""
from __future__ import annotations

import csv
import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_common as AC  # noqa: E402

TOL_AB_MS, TOL_BB_MS, MIN_DUR_S = 60.0, 40.0, 0.040
NEAR_MAX = 0.66


def keys_for_group(aks: list[dict]) -> list[tuple]:
    out, i = [], 0
    while i < len(aks):
        j = i
        while j < len(aks) and aks[j]["inst"] == aks[i]["inst"]:
            j += 1
        out += AC.canonical_keys(aks[i:j])
        i = j
    return out


def match_group(ref_keys: list[tuple], hyp_keys: list[tuple]):
    """Global alignment of the decoded aksharas to the reference aksharas of one breath group
    (substitution price = key_distance, insertion/deletion price 1). Returns pairs [(ref index | None, hyp index | None, distance)]."""
    n, m = len(ref_keys), len(hyp_keys)
    D = np.zeros((n + 1, m + 1))
    D[:, 0] = np.arange(n + 1)
    D[0, :] = np.arange(m + 1)
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            D[i, j] = min(D[i - 1, j - 1] + AC.key_distance(ref_keys[i - 1], hyp_keys[j - 1]), D[i - 1, j] + 1.0, D[i, j - 1] + 1.0)
    i, j, out = n, m, []
    while i > 0 or j > 0:
        if i > 0 and j > 0 and abs(D[i, j] - (D[i - 1, j - 1] + AC.key_distance(ref_keys[i - 1], hyp_keys[j - 1]))) < 1e-9:
            out.append((i - 1, j - 1, AC.key_distance(ref_keys[i - 1], hyp_keys[j - 1])))
            i, j = i - 1, j - 1
        elif i > 0 and abs(D[i, j] - (D[i - 1, j] + 1.0)) < 1e-9:
            out.append((i - 1, None, 1.0))
            i -= 1
        else:
            out.append((None, j - 1, 1.0))
            j -= 1
    return out[::-1]


def comp_diff(rk: tuple, hk: tuple) -> list[tuple[str, str, str]]:
    """Component differences between a reference key and a decoded key: [(component, ref, hyp)]."""
    (ro, rv, rp), (ho, hv, hp) = rk, hk
    out = []
    if ro != ho:
        if len(ro) == len(ho):
            for a, b in zip(ro, ho):
                if a != b:
                    out.append(("onset", a, b))
        else:
            out.append(("onset-cluster", "".join(ro) or "-", "".join(ho) or "-"))
    if rv != hv:
        out.append(("vowel", rv, hv))
    if rp != hp:
        out.append(("post", "".join(rp) or "-", "".join(hp) or "-"))
    return out


def main() -> None:
    t_start = time.time()
    plan = json.load(open(os.path.join(AC.ALIGN_DIR, "recited_plan.json"), encoding="utf-8"))
    rec = json.load(open(os.path.join(AC.ALIGN_DIR, "as_recited.json"), encoding="utf-8"))
    fine = json.load(open(os.path.join(AC.ALIGN_DIR, "fine.json"), encoding="utf-8"))
    fine_by_ri = {r["ri"]: r for r in fine["aksharas"]}
    ref = AC.load_reference()
    th = rec["meta"]["supportCalibration"]["thresholds"]
    pauses = {p["i"]: p for p in AC.load_pauses()}
    PZ = json.load(open(os.path.join(AC.ASR_DIR, "msv_pauses.json"), encoding="utf-8"))
    groups_asr, toks, hyp = AC.asr_aksharas()
    hyp_by_g: dict[int, list[dict]] = {}
    for h in hyp:
        hyp_by_g.setdefault(h["g"], []).append(h)
    inst_info = {l["k"]: l for l in rec["lines"]}
    # section end: last recited line instance of each run of one section
    last_k_of_section_run = set()
    for a, b in zip(rec["lines"], rec["lines"][1:] + [None]):
        if b is None or b["sectionId"] != a["sectionId"]:
            last_k_of_section_run.add(a["k"])

    records: list[dict] = []
    diff_pairs: list[dict] = []
    group_meta = {}
    ins_total = 0
    for G in plan["groups"]:
        A = G["aksharas"]
        if not A:
            continue
        rk = keys_for_group(A)
        hs = hyp_by_g.get(G["g"], [])
        pairs = match_group(rk, [h["key"] for h in hs])
        cls = ["del"] * len(A)
        hyp_of = [None] * len(A)
        dist = [1.0] * len(A)
        n_ins = 0
        for i, j, d in pairs:
            if i is None:
                n_ins += 1
                continue
            if j is None:
                continue
            cls[i] = "exact" if d == 0 else ("near" if d <= NEAR_MAX else "sub")
            hyp_of[i] = hs[j]
            dist[i] = d
            if d > 0:
                diff_pairs.append({"ri": A[i]["ri"], "ref": rk[i], "hyp": hs[j]["key"], "d": d, "refText": A[i]["text"], "hypText": hs[j]["text"],
                                   "g": G["g"], "t": hs[j]["startS"], "lineId": A[i]["lineId"], "wordFinal": bool(A[i]["isWordFinal"]),
                                   "patched": bool(G["patched"])})
        ins_total += n_ins
        group_meta[G["g"]] = {"nIns": n_ins, "nHyp": len(hs), "nRef": len(A)}
        sup = G.get("supportedBy", "none")
        for k, a in enumerate(A):
            f = fine_by_ri[a["ri"]]
            lm = inst_info[a["inst"]]
            ref_line = ref["lineById"][a["lineId"]]
            # boundary type after this akshara
            if a["isLineFinal"]:
                if ref_line["kind"] == "verse":
                    bt = "verse-end" if ref_line["lineNoInUnit"] >= ref_line["nLinesInUnit"] else "half-verse-end"
                else:
                    bt = "unit-end" if ref_line["lineNoInUnit"] >= ref_line["nLinesInUnit"] else "prose-line-end"
            elif a["isPadaFinal"]:
                bt = "pada-end"
            else:
                bt = "inside-pada"
            if a["isLineFinal"] and a["inst"] in last_k_of_section_run and lm["aksEnd"] == a["posInLine"] + 1:
                bt = "section-end"
            # primary timing: aligner B
            bs, be = f["mmsStartS"], f["mmsEndS"]
            dur = be - bs
            vs, ne = f["mmsVowelStartS"], f["mmsNucleusEndS"]
            nuc_ok = vs is not None and bs <= vs <= ne <= be + 1e-6 and ne > vs
            d_ab = None if f["ctcStartS"] is None else (f["ctcStartS"] - bs) * 1000
            d_ab_end = None if f["ctcEndS"] is None else (f["ctcEndS"] - be) * 1000
            d_bb = (f["mmsAltStartS"] - bs) * 1000
            why = []
            if sup != "both":
                why.append("R1-group-support")
            if d_ab is None or abs(d_ab) > TOL_AB_MS + 1e-6:
                why.append("R2-aligner-disagreement")
            if abs(d_bb) > TOL_BB_MS + 1e-6:
                why.append("R3-mms-unstable")
            if dur < MIN_DUR_S:
                why.append("R4-too-short")
            if cls[k] not in ("exact", "near"):
                why.append("R5-asr-" + cls[k])
            records.append({
                "ri": a["ri"], "g": G["g"], "posInGroup": k, "isGroupFirst": k == 0, "isGroupLast": k == len(A) - 1,
                "lineId": a["lineId"], "unitId": a["unitId"], "sectionId": a["sectionId"], "part": a["part"], "kind": a["kind"], "metre": a["metre"],
                "source": a["source"], "lineInstance": a["inst"], "lineRepeat": lm["instance"], "posInLine": a["posInLine"],
                "padaIndex": a["padaIndex"], "posInPada": a["posInPada"], "padaForm": a["padaForm"], "wordIndex": a["wordIndex"],
                "isWordFinal": a["isWordFinal"], "isPadaFinal": a["isPadaFinal"], "isLineFinal": a["isLineFinal"], "boundaryAfter": bt,
                "text": a["text"], "onset": a["onset"], "vowel": a["vowel"], "vowelLength": a["vowelLength"], "mark": a["mark"], "coda": a["coda"],
                "followCons": a["followCons"], "weight": a["weight"], "weightReason": a["weightReason"], "extraMetrical": a["extraMetrical"],
                "readingChanged": a["readingChanged"], "baseText": a["baseText"],
                "startS": round(bs, 3), "endS": round(be, 3), "durationS": round(dur, 3),
                "onsetEndS": None if not nuc_ok else round(vs, 3), "nucleusStartS": None if not nuc_ok else round(vs, 3),
                "nucleusEndS": None if not nuc_ok else round(ne, 3), "nucleusOk": bool(nuc_ok),
                "ctcStartS": f["ctcStartS"], "ctcEndS": f["ctcEndS"], "ctcStartKind": f["ctcStartKind"],
                "ctcPosterior": f["ctcPosterior"], "mmsPosterior": f["mmsPosterior"], "mmsMeanPosterior": f["mmsMeanPosterior"],
                "mmsAltStartS": f["mmsAltStartS"], "roman": f["roman"], "chars": f["mmsChars"],
                "startDisagreementMs": None if d_ab is None else round(d_ab, 1), "endDisagreementMs": None if (d_ab_end is None or k == len(A) - 1) else round(d_ab_end, 1),
                "mmsShiftDisagreementMs": round(d_bb, 1),
                "decodeMatch": cls[k], "asrText": hyp_of[k]["text"] if hyp_of[k] else "", "asrDistance": round(dist[k], 3),
                "groupStartS": G["startS"], "groupEndS": G["endS"], "voiceEndS": f["voiceEndS"], "groupSupportedBy": sup,
                "groupPatched": bool(G["patched"]),
                "reliable": not why, "unreliableBecause": why,
            })
    records.sort(key=lambda r: r["ri"])
    # durationReliable: the primary duration is the difference of two starts, so BOTH must be reliable
    # (the last akshara of a breath group ends at the front end's voice end, not at an aligned start: it needs only itself).
    # vowelIoiS: vowel onset to the next akshara's vowel onset inside the group (None for a group's last akshara or when a
    # nucleus is missing); it does not depend on how an onset cluster or a closing consonant is assigned to a syllable.
    for i, r in enumerate(records):
        nxt = records[i + 1] if i + 1 < len(records) and records[i + 1]["g"] == r["g"] else None
        r["durationReliable"] = bool(r["reliable"] and (nxt is None or nxt["reliable"]))
        r["vowelIoiS"] = None
        if nxt is not None and r["nucleusStartS"] is not None and nxt["nucleusStartS"] is not None:
            r["vowelIoiS"] = round(nxt["nucleusStartS"] - r["nucleusStartS"], 3)
    # ---- write alignment.json / csv
    meta = {
        "title": "Vishnu Sahasranama recording: per-akshara alignment (PROTOTYPE, private study, one reciter, one tradition)",
        "generatedBy": "research/pronunciation-ai/scripts/msv/align_03/05/07 (+ align_06 acoustic check)", "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "aksharas": len(records), "breathGroups": len(group_meta), "primaryAligner": "B = torchaudio MMS_FA (CC-BY-NC 4.0, local research only)",
        "secondAligner": "A = Su-srota CTC emissions (no licence, local only)", "reliabilityRule": {
            "R1": "group text supported by both models", "R2": f"|A start - B start| <= {TOL_AB_MS} ms", "R3": f"|B start - B' start| <= {TOL_BB_MS} ms (B' = MMS emissions with the window grid shifted 5 s)",
            "R4": f"primary duration >= {MIN_DUR_S*1000:.0f} ms", "R5": "Su-srota greedy decode matches the akshara exactly or nearly (key distance <= 0.66)"},
        "timeConvention": "seconds from file start; startS = onset spike time of the akshara's first written sound (MMS frame start, 20 ms grid); endS = next akshara's startS, or for a breath group's last akshara the end of the voice (front end extStartS)",
        "licences": fine["meta"]["licences"],
    }
    AC.dump({"meta": meta, "aksharas": records}, os.path.join(AC.ALIGN_DIR, "alignment.json"), indent=None)
    cols = ["ri", "g", "lineId", "lineRepeat", "posInLine", "padaIndex", "posInPada", "wordIndex", "isWordFinal", "isPadaFinal", "boundaryAfter", "text", "onset", "vowel",
            "vowelLength", "mark", "coda", "weight", "weightReason", "startS", "endS", "durationS", "nucleusStartS", "nucleusEndS", "ctcStartS", "ctcStartKind",
            "startDisagreementMs", "mmsShiftDisagreementMs", "decodeMatch", "asrText", "isGroupLast", "reliable", "durationReliable", "vowelIoiS", "unreliableBecause"]
    with open(os.path.join(AC.ALIGN_DIR, "alignment.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for r in records:
            w.writerow([("|".join(r[c]) if c == "unreliableBecause" else r[c]) for c in cols])

    # ---- pauses.json
    by_g: dict[int, list[dict]] = {}
    for r in records:
        by_g.setdefault(r["g"], []).append(r)
    plan_groups = plan["groups"]
    out_p = []
    for gi, G in enumerate(plan_groups):
        pb = G.get("pauseBefore")
        if pb is None:
            continue
        p = pauses[pb]
        prev = plan_groups[gi - 1] if gi > 0 else None
        # nearest previous / next group with aksharas
        pg = next((plan_groups[j] for j in range(gi - 1, -1, -1) if plan_groups[j]["aksharas"]), None)
        ng = next((plan_groups[j] for j in range(gi, len(plan_groups)) if plan_groups[j]["aksharas"]), None)
        a_prev = by_g[pg["g"]][-1] if pg and pg["g"] in by_g else None
        a_next = by_g[ng["g"]][0] if ng and ng["g"] in by_g else None
        unref = (prev is not None and not prev["aksharas"]) or not G["aksharas"]
        gap = None
        if a_prev and a_next:
            gap = round(a_next["startS"] - a_prev["voiceEndS"], 3)
        out_p.append({"frontEndPauseId": pb, "source": "front-end major pause (breath/long) between breath groups", "class": p["class"], "startS": p["startS"], "endS": p["endS"], "durationS": p["durationS"],
                      "extStartS": p["evidence"]["extStartS"], "extEndS": p["evidence"]["extEndS"],
                      "afterRi": a_prev["ri"] if a_prev else None, "beforeRi": a_next["ri"] if a_next else None,
                      "afterLineId": a_prev["lineId"] if a_prev else None, "beforeLineId": a_next["lineId"] if a_next else None,
                      "boundaryType": a_prev["boundaryAfter"] if a_prev else "file-start", "adjacentUnreferenced": bool(unref),
                      "alignedGapS": gap, "alignedGapNote": "first akshara startS minus the previous group's voiceEndS (both ext crossings of the drone level); null when a neighbour group is unreferenced or absent"})
    # short pauses and micro dips inside breath groups
    starts_by_g = {g: np.array([r["startS"] for r in rs]) for g, rs in by_g.items()}
    gspan = {G["g"]: (G["startS"], G["endS"]) for G in plan_groups if G["aksharas"]}

    def locate(t):
        for g, (s, e) in gspan.items():
            if s - 1e-6 <= t <= e + 1e-6:
                st = starts_by_g[g]
                k = int(np.searchsorted(st, t, side="right") - 1)
                return g, max(k, 0)
        return None, None
    short, dips = [], []
    for p in PZ["pauses"]:
        if p["class"] != "short":
            continue
        g, k = locate(0.5 * (p["startS"] + p["endS"]))
        if g is None:
            short.append({"frontEndPauseId": p["i"], "class": "short", "startS": p["startS"], "endS": p["endS"], "durationS": p["durationS"], "group": None})
            continue
        r = by_g[g][k]
        short.append({"frontEndPauseId": p["i"], "class": "short", "startS": p["startS"], "endS": p["endS"], "durationS": p["durationS"], "group": g,
                      "afterRi": r["ri"], "afterLineId": r["lineId"], "boundaryType": r["boundaryAfter"], "fracOfAksharaSpan": round((p["startS"] - r["startS"]) / max(r["durationS"], 1e-3), 2),
                      "aksharaText": r["text"], "followedByWordBoundary": bool(r["isWordFinal"])})
    for d in PZ["microDips"]:
        g, k = locate(0.5 * (d["startS"] + d["endS"]))
        if g is None:
            continue
        r = by_g[g][k]
        dips.append({"startS": d["startS"], "endS": d["endS"], "durationS": d["durationS"], "minLevelDb": d["minLevelDb"], "group": g, "inRi": r["ri"],
                     "fracOfAksharaSpan": round((d["startS"] - r["startS"]) / max(r["durationS"], 1e-3), 2), "aksharaText": r["text"]})
    AC.dump({"meta": {"title": "Pauses between aksharas of the aligned recitation (front-end level detector + aligned gaps)",
                      "note": "All pauses are voice-absent stretches (level back at the drone floor). 'breath' is a duration class, not evidence of a breath. majorPauses = the pauses (>=0.30 s) that delimit the breath groups; shortPauses (0.12-0.30 s) and microDips (<0.12 s) lie inside breath groups and are located by akshara.",
                      "boundaryType": "boundaryAfter of the akshara before the pause (alignment.json); file-start when no akshara precedes",
                      "counts": {"major": len(out_p), "short": len(short), "microDips": len(dips)}},
             "majorPauses": out_p, "shortPauses": short, "microDips": dips}, os.path.join(AC.ALIGN_DIR, "pauses.json"))

    # ---- decode_differences.json
    comp: dict[tuple, dict] = {}
    for dp in diff_pairs:
        for c, a, b in comp_diff(dp["ref"], dp["hyp"]):
            e = comp.setdefault((c, a, b), {"n": 0, "examples": [], "nWordFinal": 0, "nInPatchedGroups": 0})
            e["n"] += 1
            e["nWordFinal"] += int(dp["wordFinal"])
            e["nInPatchedGroups"] += int(dp["patched"])
            if len(e["examples"]) < 5:
                e["examples"].append({"timeS": round(dp["t"], 2), "lineId": dp["lineId"], "ref": dp["refText"], "asr": dp["hypText"]})
    # opportunities: how often each reference component value occurs among matched (exact/near/sub) aksharas
    opp_on, opp_v, opp_post, tot_match = {}, {}, {}, 0
    for G in plan["groups"]:
        A = G["aksharas"]
        if not A:
            continue
        for a, k in zip(A, keys_for_group(A)):
            for s in k[0]:
                opp_on[s] = opp_on.get(s, 0) + 1
            opp_v[k[1]] = opp_v.get(k[1], 0) + 1
            pk = "".join(k[2]) or "-"
            opp_post[pk] = opp_post.get(pk, 0) + 1
    rows = []
    for (c, a, b), e in comp.items():
        if c == "onset":
            opp = opp_on.get(a, 0)
        elif c == "vowel":
            opp = opp_v.get(a, 0)
        elif c == "post":
            opp = opp_post.get(a, 0)
        else:
            opp = None
        rows.append({"component": c, "ref": a, "asr": b, "count": e["n"], "referenceOpportunities": opp,
                     "rateOfReferenceValue": None if not opp else round(e["n"] / opp, 4), "nWordFinalAksharas": e["nWordFinal"], "nInPatchedGroups": e["nInPatchedGroups"], "examples": e["examples"]})
    rows.sort(key=lambda x: -x["count"])
    dels = {}
    for r in records:
        if r["decodeMatch"] == "del":
            dels.setdefault(r["boundaryAfter"], 0)
            dels[r["boundaryAfter"]] += 1
    dd = {"meta": {"title": "Systematic differences between the Su-srota greedy decode and the as-recited reference text (HINTS ONLY)",
                   "warning": "The ASR emits learned orthography and can output the standard spelling regardless of the sound; its decode is unstable (shifting the window grid by 1 s changed 4.2% of aksharas in the front end's measurement). Differences here are candidate places to look, not evidence of how anything was pronounced. Counts exclude nothing; nInPatchedGroups counts differences inside breath groups whose text was fixed by a patch because the decoder was silent or garbled there.",
                   "method": "per breath group, global alignment of decoded aksharas to reference aksharas (spelling-neutral keys, align_common.canonical_keys; price = key_distance); every non-identical pair is split into onset-consonant / vowel / post (anusvara, visarga, coda) component differences",
                   "classes": {"exact": "identical key", "near": "key distance <= 0.66 (same cluster up to aspirate/retroflex/sibilant class, or same vowel quality with another length)", "sub": "larger difference"},
                   "totals": {"referenceAksharas": len(records), "exact": sum(r["decodeMatch"] == "exact" for r in records), "near": sum(r["decodeMatch"] == "near" for r in records),
                              "sub": sum(r["decodeMatch"] == "sub" for r in records), "deleted": sum(r["decodeMatch"] == "del" for r in records), "insertedDecodedAksharas": ins_total}},
          "componentConfusions": rows,
          "deletedByBoundary": dels,
          "pairs": [{"ri": d["ri"], "timeS": round(d["t"], 2), "lineId": d["lineId"], "ref": d["refText"], "asr": d["hypText"], "distance": round(d["d"], 3), "patchedGroup": d["patched"]} for d in diff_pairs]}
    AC.dump(dd, os.path.join(AC.ALIGN_DIR, "decode_differences.json"), indent=None)
    tot = dd["meta"]["totals"]
    print(json.dumps(tot), "reliable:", sum(r["reliable"] for r in records), "of", len(records), "seconds", round(time.time() - t_start, 1))
    print("top confusions:")
    for r in rows[:25]:
        print(" ", r["component"], r["ref"], "->", r["asr"], r["count"], "of", r["referenceOpportunities"], r["rateOfReferenceValue"])


if __name__ == "__main__":
    main()
