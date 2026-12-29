"""
align_03_recited.py -- MSV study, ALIGNMENT stage, step 1b: the as-recited text.

Turns the coarse reconciliation into an explicit PLAN: for every breath group (voiced stretch between
two front-end pauses >= 0.30 s) the reference aksharas recited in it. Layers:

  1. BASE PLAN  read off the Su-srota coarse DP (align_01_coarse.py --stream susrota, jump price 3).
  2. PATCHES    (table below) for the breath groups where the Su-srota decoder was silent or garbled.
                Each patch was formulated by reading the two decodes (Su-srota aksharas, MMS greedy
                characters) and is then TESTED here with the support measure of align_plan.py.
  3. READINGS   at every variant site of kind "reading" on a recited line.
  4. OM         every OM sign on a recited line is tested with and without.

Decision rules (all written before any fine-alignment statistic was computed):

  SUPPORT THRESHOLDS  come from a calibration on breath groups whose text is not in doubt (one verse
      line, Su-srota coarse DP >= 90 % exact): support of the correct text versus support of a WRONG
      text (another group's line), measured on the last half of the line (the smaller, harder sample).
      threshold = midpoint between the largest wrong-text value and the 1st percentile of the correct-
      text values, per model.
  P   A patch is accepted iff the aksharas it ADDS to the base plan reach the support threshold in at
      least one model (at least 3 Su-srota pieces / 6 MMS characters). If it adds fewer targets than
      that, the whole patched text must reach the threshold in at least one model.
  E   Optional element (an OM sign; a witness reading that adds or removes whole aksharas). "Including"
      = the wording that contains the element. For OM each model first picks, among a short list of
      spellings, the one it scores best.
        present   iff  A: the MMS likelihood rises by >= 2 nats when it is included, or
                       B: every Su-srota piece of the element (>= 2 pieces) AND every MMS character of
                          the element is a top non-blank output, or
                       C: every Su-srota piece of the element (>= 2 pieces) is a top non-blank output and
                          the Su-srota likelihood does not fall when it is included;
        absent    iff  not present, and the two models' likelihood gains of leaving it out sum to
                       >= 4 nats, and in neither model are all of the element's targets top non-blank;
        undecided otherwise: the reference's base wording is kept and the aksharas are flagged.
  R   Witness reading with the same number of aksharas: adopted iff the two models' likelihood gains
      sum to >= 4 nats and neither model loses more than 3 nats.

None of this is a transcript by a listener. "Recited" below means "supported by the two ASR models'
emissions under the stated rules". Breath groups for which no text is supported are listed as
unreferenced, with the hypotheses that were tried.

Usage:   python -I align_03_recited.py
Outputs: MSV_ROOT/align/as_recited.json      (public summary: recited lines in order, coarse times, decisions)
         MSV_ROOT/align/recited_plan.json    (internal: full akshara records per breath group, for the aligners)
"""
from __future__ import annotations

import difflib
import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402
import align_plan as AP  # noqa: E402

MIN_SU_TARGETS, MIN_MMS_TARGETS = 3, 6
E_MMS_GAIN, E_ABSENT_SUM = 2.0, 4.0
R_SUM_GAIN, R_MAX_LOSS = 4.0, 3.0

# group start time (s) -> items [lineId, aksStart, aksEnd] (None, None = whole line) and the reason.
PATCHES = [
    (272.94, [["dhyana-l01.1", 2, 4]], "Su-srota: 2 aksharas; MMS greedy 'dyaanam'. Only the second word of the heading."),
    (321.71, [["add-p01.1", None, None]], "Su-srota '...गवदे वसुदेवाय', MMS 'onnamobhag...': the mantra of the addenda, not the start of dhyana-v003."),
    (325.83, [["dhyana-v003.1", 0, 18]], "first pada of dhyana-v003 (whether its OM is sung is settled by rule E)."),
    (986.98, [["nama-v065.1", None, None]], "Su-srota garbled (6 aksharas); MMS greedy 'sriidashiisasiinivaasashriinijhisiivibhaavanaha'."),
    (991.53, [["nama-v065.2", None, None]], "follows from the previous patch."),
    (1365.25, [["nama-v107.2", None, None]], "Su-srota decoded pada 1 only (blank afterwards); MMS decodes both padas inside this group."),
    (1369.38, [["nama-p01.1", None, None]], "MMS greedy 'sarvapraharannaayidhaonnamai': the refrain, not pada 2 of the verse."),
    (1373.82, [["nama-v108.1", None, None]], "first of three recitations of nama-v108; Su-srota decoded pada 1 only."),
    (1378.80, [["nama-v108.2", None, None]], "first recitation, line 2."),
    (1383.76, [["nama-v108.1", None, None]], "second recitation, line 1."),
    (1388.69, [["nama-v108.2", None, None]], "second recitation, line 2."),
    (1393.66, [["nama-v108.1", None, None]], "third recitation, line 1."),
    (1398.47, [["nama-v108.2", None, None]], "third recitation, line 2."),
    (1607.03, [["uttara-v022.2", None, None]], "Su-srota decoded pada 1 only; MMS decodes both padas inside this group."),
    (1611.66, [["uttara-p01.1", None, None]], "the refrain 'na te yanti parabhavam om nama iti' (both decodes)."),
    (1634.33, [["uttara-v024.2", None, None]], "Su-srota decoded pada 1 only; MMS continues with pada 2."),
    (1638.93, [["uttara-p02.1", None, None]], "the refrain (both decodes)."),
    (1642.38, [["uttara-l05.1", None, None]], "speaker label; Su-srota decoded 2 aksharas."),
    (1648.87, [["uttara-v025.2", None, None], ["uttara-p03.1", None, None]], "MMS decodes the verse line and then the refrain inside one breath group; Su-srota is blank for 2.9 s."),
    (1656.74, [["uttara-l06.1", None, None]], "speaker label (both decodes)."),
    (1668.97, [["uttara-l07.1", None, None]], "speaker label; Su-srota decoded 3 aksharas."),
    (1670.99, [["uttara-v027.1", None, None]], "first of three recitations of uttara-v027."),
    (1693.67, [["uttara-v027.2", None, None]], "third recitation, line 2."),
    (1697.97, [["uttara-p04.1", None, None]], "the refrain (MMS 'raamanaamavaraananeunnamaiti')."),
    (1710.44, [["uttara-v028.2", None, None]], "Su-srota decoded pada 3 only; MMS continues with pada 4 inside this group."),
    (1717.10, [["uttara-p05.1", None, None]], "the refrain (both decodes)."),
]

# Hypotheses tried for breath groups that stay without text (voice present, neither model decodes anything).
EMPTY_HYPOTHESES = {
    3.65: [("inv-l02.1", 0, 1, "an opening OM")],
    402.93: [("nama-l02.1", None, None, "the formula the reference prints before the first name verse")],
}


def base_plan(ref, coarse, groups, hyp):
    """Per breath group: ordered reference akshara indices, from the Su-srota coarse DP path.
    Reference aksharas the decoder skipped are attached to the group of their pada mates."""
    aks = ref["aks"]
    pairs = coarse["pairs"]
    n = len(pairs)
    grp = [None] * n
    for i, (h, _r, _c) in enumerate(pairs):
        if h is not None:
            grp[i] = hyp[h]["g"]

    def pada_of(r):
        return (aks[r]["lineIdx"], aks[r]["padaIndex"])

    i = 0
    while i < n:
        if grp[i] is not None:
            i += 1
            continue
        j = i
        while j < n and grp[j] is None:
            j += 1
        gp = grp[i - 1] if i > 0 else None
        gn = grp[j] if j < n else None
        rp = next((pairs[k][1] for k in range(i - 1, -1, -1) if pairs[k][1] is not None), None)
        rn = next((pairs[k][1] for k in range(j, n) if pairs[k][1] is not None), None)
        for k in range(i, j):
            r = pairs[k][1]
            if gp == gn or gn is None:
                grp[k] = gp
            elif gp is None:
                grp[k] = gn
            elif rp is not None and pada_of(r) == pada_of(rp) and r > rp:
                grp[k] = gp
            elif rn is not None and pada_of(r) == pada_of(rn) and r < rn:
                grp[k] = gn
            elif rp is not None and aks[r]["lineIdx"] == aks[rp]["lineIdx"] and r > rp:
                grp[k] = gp
            else:
                grp[k] = gn
        i = j
    per = {g["g"]: {"ref": [], "nHyp": 0, "exact": 0} for g in groups}
    for (h, r, c), g in zip(pairs, grp):
        if g is None:
            continue
        d = per[g]
        if r is not None:
            d["ref"].append(r)
        if h is not None:
            d["nHyp"] += 1
        if h is not None and r is not None and c == 0:
            d["exact"] += 1
    items = {}
    for g, d in per.items():
        its = []
        for r in d["ref"]:
            L, p = aks[r]["lineIdx"], aks[r]["posInLine"]
            if its and its[-1][0] == L and its[-1][2] == p:
                its[-1][2] = p + 1
            else:
                its.append([L, p, p + 1])
        items[g] = its
    return items, per


def main() -> None:
    ref = AC.load_reference()
    lines = ref["lines"]
    coarse = json.load(open(os.path.join(AC.ALIGN_DIR, "coarse_susrota.json"), encoding="utf-8"))
    groups, _toks, hyp = AC.asr_aksharas()
    S, M = AP.Susrota(), AP.Mms()
    base_items, per = base_plan(ref, coarse, groups, hyp)
    gindex = {round(g["startS"], 2): g["g"] for g in groups}

    def find_group(t):
        for k, v in gindex.items():
            if abs(k - t) <= 0.03:
                return v
        raise KeyError(t)

    def norm_items(its):
        out = []
        for lid, s, e in its:
            ln = ref["lineById"][lid]
            n = ln["a1"] - ln["a0"]
            out.append([ln["idx"], 0 if s is None else s, n if e is None else e])
        return out

    def instances_of(items_by_group):
        inst, owner, prev = [], {}, None
        for g in groups:
            for n, (L, s, e) in enumerate(items_by_group[g["g"]]):
                if prev is not None and inst[prev]["lineIdx"] == L and inst[prev]["parts"][-1][2] == s and s > 0:
                    inst[prev]["parts"].append((g["g"], s, e))
                else:
                    inst.append({"inst": len(inst), "lineIdx": L, "parts": [(g["g"], s, e)]})
                    prev = len(inst) - 1
                owner[(g["g"], n)] = prev
        return inst, owner

    def group_aks(items_by_group, owner, g, edits):
        out = []
        for n, (L, s, e) in enumerate(items_by_group[g]):
            k = owner[(g, n)]
            for a in AP.apply_readings(ref, lines[L], edits.get(k, [])):
                if s <= a["basePos"] < e:
                    b = dict(a)
                    b["lineKey"] = k
                    out.append(b)
        return out

    def window(g):
        return groups[g]["startS"] - AP.WINDOW_MARGIN_S, groups[g]["endS"] + AP.WINDOW_MARGIN_S

    def both(la, g):
        t0, t1 = window(g)
        return AP.ctc_align(S, la, t0, t1), AP.mms_align(M, la, t0, t1)

    def sc(res, E, g):
        return res["score"] if res is not None else AP.blank_score(E, *window(g))

    # ---- 0. calibration of the support measure -------------------------------------------------
    b_inst, b_owner = instances_of(base_items)
    patched_groups = {find_group(t) for t, _i, _w in PATCHES}
    cal = []
    for G in groups:
        g = G["g"]
        its = base_items[g]
        if g in patched_groups or len(its) != 1:
            continue
        L, s, e = its[0]
        n = lines[L]["a1"] - lines[L]["a0"]
        if lines[L]["kind"] != "verse" or s != 0 or e != n or not (14 <= n <= 17) or per[g]["exact"] < 0.9 * n:
            continue
        cal.append(g)
    good_w, good_h, bad_w, bad_h = [], [], [], []
    for i, g in enumerate(cal):
        la = group_aks(base_items, b_owner, g, {})
        half = set(range(len(la) // 2, len(la)))
        rc, rm = both(la, g)
        good_w.append(AP.support(rc, rm))
        good_h.append(AP.support(rc, rm, half))
        other = cal[(i + 7) % len(cal)]
        lb = group_aks(base_items, b_owner, other, {})
        rc, rm = both(lb, g)
        if rc is not None and rm is not None:
            bad_w.append(AP.support(rc, rm))
            bad_h.append(AP.support(rc, rm, set(range(len(lb) // 2, len(lb)))))

    def dist(rows, key):
        v = np.array([r[key] for r in rows if r[key] is not None])
        return {"n": int(v.size), "min": round(float(v.min()), 3), "p1": round(AC.pct(v, 1), 3), "p5": round(AC.pct(v, 5), 3),
                "median": round(AC.pct(v, 50), 3), "p95": round(AC.pct(v, 95), 3), "p99": round(AC.pct(v, 99), 3), "max": round(float(v.max()), 3)}

    calib = {"sampleGroups": len(cal), "wrongText": "the line of the sample group 7 places later, forced onto this group's frames",
             "wholeLine": {m: {"correct": dist(good_w, m), "wrong": dist(bad_w, m)} for m in ("susrota", "mms")},
             "lastHalf": {m: {"correct": dist(good_h, m), "wrong": dist(bad_h, m)} for m in ("susrota", "mms")}}
    TH = {}
    for m in ("susrota", "mms"):
        c, w = calib["lastHalf"][m]["correct"], calib["lastHalf"][m]["wrong"]
        TH[m] = round((w["max"] + c["p1"]) / 2, 3) if w["max"] < c["p1"] else round((w["p99"] + c["p1"]) / 2, 3)
        calib["lastHalf"][m]["separated"] = bool(w["max"] < c["p1"])
    calib["thresholds"] = TH
    print("calibration:", json.dumps(calib, ensure_ascii=False))

    def passes(sup):
        return bool((sup["susrota"] is not None and sup["susrotaN"] >= MIN_SU_TARGETS and sup["susrota"] >= TH["susrota"])
                    or (sup["mms"] is not None and sup["mmsN"] >= MIN_MMS_TARGETS and sup["mms"] >= TH["mms"]))

    def enough(sup):
        return sup["susrotaN"] >= MIN_SU_TARGETS or sup["mmsN"] >= MIN_MMS_TARGETS

    # ---- 2. patches ---------------------------------------------------------------------------
    final_items = {g: [list(x) for x in its] for g, its in base_items.items()}
    why_of = {}
    for t, its, why in PATCHES:
        g = find_group(t)
        final_items[g] = norm_items(its)
        why_of[g] = why
    f_inst, f_owner = instances_of(final_items)
    patch_report = []
    rejected = []
    for t, its, why in PATCHES:
        g = find_group(t)
        la_b = group_aks(base_items, b_owner, g, {})
        la_f = group_aks(final_items, f_owner, g, {})
        kb = {(a["lineIdx"], a["basePos"]) for a in la_b}
        added = {k for k, a in enumerate(la_f) if (a["lineIdx"], a["basePos"]) not in kb}
        same = [(a["lineIdx"], a["basePos"]) for a in la_b] == [(a["lineIdx"], a["basePos"]) for a in la_f]
        rcb, rmb = both(la_b, g)
        rcf, rmf = both(la_f, g)
        sup_all = AP.support(rcf, rmf)
        sup_add = AP.support(rcf, rmf, added) if added else {"susrota": None, "susrotaN": 0, "mms": None, "mmsN": 0}
        if same:
            ok, basis = True, "same as base plan"
        elif added and enough(sup_add):
            ok, basis = passes(sup_add), "support of the added aksharas"
        else:
            ok, basis = passes(sup_all), "support of the whole patched text (too few added targets)"
        rep = {"groupStartS": groups[g]["startS"], "groupEndS": groups[g]["endS"], "why": why,
               "basePlan": [[lines[L]["id"], s, e] for L, s, e in base_items[g]],
               "patchedPlan": [[lines[L]["id"], s, e] for L, s, e in final_items[g]],
               "aksharasBase": len(la_b), "aksharasPatched": len(la_f), "aksharasAdded": len(added), "sameAsBase": same,
               "supportAdded": sup_add, "supportWholeText": sup_all, "decidedOn": basis,
               "mmsLikelihoodGainNats": None if same else round(sc(rmf, M, g) - sc(rmb, M, g), 2),
               "susrotaLikelihoodGainNats": None if same else round(sc(rcf, S, g) - sc(rcb, S, g), 2),
               "susrotaDecode": groups[g]["decoded"], "mmsGreedy": M.greedy(groups[g]["startS"] - 0.1, groups[g]["endS"] + 0.1),
               "accepted": bool(ok)}
        patch_report.append(rep)
        print(f"patch {groups[g]['startS']:8.2f} n {len(la_b):2d}->{len(la_f):2d} added {len(added):2d} | added Su {sup_add['susrota']} ({sup_add['susrotaN']}) MMS {sup_add['mms']} ({sup_add['mmsN']}) "
              f"| whole Su {sup_all['susrota']} MMS {sup_all['mms']} | lik gain MMS {rep['mmsLikelihoodGainNats']} Su {rep['susrotaLikelihoodGainNats']} | {'ACCEPT' if ok else 'REJECT'} | {' + '.join(x[0] for x in rep['patchedPlan'])}")
        if not ok:
            rejected.append(g)
    for g in rejected:
        final_items[g] = [list(x) for x in base_items[g]]
    f_inst, f_owner = instances_of(final_items)

    # ---- 3 + 4. readings and OM ---------------------------------------------------------------
    def element_test(la_long, la_short, g):
        """Rule E. Returns (decision, record)."""
        sm = difflib.SequenceMatcher(a=[a["text"] for a in la_short], b=[a["text"] for a in la_long], autojunk=False)
        elem = set()
        for tag, _i1, _i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                elem |= set(range(j1, j2))
        rcl, rml = both(la_long, g)
        rcs, rms = both(la_short, g)
        su_gain = sc(rcl, S, g) - sc(rcs, S, g)
        mms_gain = sc(rml, M, g) - sc(rms, M, g)
        sup = AP.support(rcl, rml, elem)
        su_all_top = bool(sup["susrota"] is not None and sup["susrotaN"] >= 2 and sup["susrota"] >= 0.999)
        mms_all_top = bool(sup["mms"] is not None and sup["mmsN"] >= 1 and sup["mms"] >= 0.999)
        if mms_gain >= E_MMS_GAIN:
            dec, basis = "present", "A"
        elif su_all_top and mms_all_top:
            dec, basis = "present", "B"
        elif su_all_top and su_gain >= 0:
            dec, basis = "present", "C"
        elif (-su_gain) + (-mms_gain) >= E_ABSENT_SUM and not (sup["susrota"] is not None and sup["susrota"] >= 0.999) and not mms_all_top:
            dec, basis = "absent", "likelihood"
        else:
            dec, basis = "undecided", None
        return dec, {"basis": basis, "susrotaGainOfIncludingNats": round(su_gain, 2), "mmsGainOfIncludingNats": round(mms_gain, 2),
                     "supportOfElement": sup, "susrotaOmSpelling": rcl["om"] if rcl else None, "mmsOmSpelling": rml["om"] if rml else None}

    edits: dict[int, list] = {}
    reading_report, om_report = [], []
    for it in f_inst:
        ln = lines[it["lineIdx"]]
        base = AP.line_aksharas(ref, ln)

        def part_of(pos):
            for (g, s, e) in it["parts"]:
                if s <= pos < e or (pos == e and e == len(base)):
                    return g
            return None

        sites = [v for v in ln["variants"] if v["kind"] == "reading"]
        sites.sort(key=lambda v: (v["aksStart"], v["aksEnd"]))
        clusters = []
        for v in sites:
            if clusters and v["aksStart"] < clusters[-1]["end"] and v["aksStart"] != v["aksEnd"]:
                clusters[-1]["sites"].append(v)
                clusters[-1]["end"] = max(clusters[-1]["end"], v["aksEnd"])
            else:
                clusters.append({"sites": [v], "end": max(v["aksEnd"], v["aksStart"])})
        chosen = []
        for cl in clusters:
            g = part_of(cl["sites"][0]["aksStart"])
            if g is None:
                continue
            la0 = group_aks(final_items, f_owner, g, {})
            rc0, rm0 = both(la0, g)
            cands = {}
            for v in cl["sites"]:
                for rd in v["readings"]:
                    cands.setdefault((v["aksStart"], v["aksEnd"], rd["text"]), []).append(rd["witness"])
            best = None
            for (s, e, txt), wit in cands.items():
                btxt = "".join(a["text"] for a in base[s:e])
                if btxt == txt or btxt == AC.OM:
                    continue                                      # OM sites are handled by the OM test below
                la1 = group_aks(final_items, f_owner, g, {it["inst"]: [(s, e, txt)]})
                rec = {"lineId": ln["id"], "instance": it["inst"], "groupStartS": groups[g]["startS"], "aksStart": s, "aksEnd": e,
                       "base": btxt, "reading": txt, "witnesses": sorted(set(wit)), "adopted": False}
                if len(la1) != len(la0):
                    longer_is_reading = len(la1) > len(la0)
                    dec, r = element_test(la1 if longer_is_reading else la0, la0 if longer_is_reading else la1, g)
                    rec.update(rule="E", elementIs="reading" if longer_is_reading else "base", decision=dec, **r)
                    want = (dec == "present") if longer_is_reading else (dec == "absent")
                    gain = (r["susrotaGainOfIncludingNats"] + r["mmsGainOfIncludingNats"]) * (1 if longer_is_reading else -1)
                else:
                    rc1, rm1 = both(la1, g)
                    sg, mg = sc(rc1, S, g) - sc(rc0, S, g), sc(rm1, M, g) - sc(rm0, M, g)
                    want = (sg + mg) >= R_SUM_GAIN and min(sg, mg) >= -R_MAX_LOSS
                    rec.update(rule="R", susrotaGainNats=round(sg, 2), mmsGainNats=round(mg, 2), sumGainNats=round(sg + mg, 2))
                    gain = sg + mg
                rec["_gain"] = gain
                reading_report.append(rec)
                if want and (best is None or gain > best["_gain"]):
                    best = rec
            if best is not None:
                best["adopted"] = True
                chosen.append((best["aksStart"], best["aksEnd"], best["reading"]))
        for pos, a in enumerate(base):
            if AC.OM not in a["text"]:
                continue
            g = part_of(pos)
            if g is None or any(s <= pos < e for s, e, _t in chosen):
                continue
            la_with = group_aks(final_items, f_owner, g, {it["inst"]: list(chosen)})
            la_wo = group_aks(final_items, f_owner, g, {it["inst"]: list(chosen) + [(pos, pos + 1, "")]})
            dec, r = element_test(la_with, la_wo, g)
            gs = groups[g]["startS"]
            om_report.append(dict(lineId=ln["id"], instance=it["inst"], groupStartS=gs, pos=pos, decision=dec,
                                  mmsGreedyOfGroup=M.greedy(gs - 0.1, groups[g]["endS"] + 0.1), susrotaDecodeOfGroup=groups[g]["decoded"], **r))
            if dec == "absent":
                chosen.append((pos, pos + 1, ""))
        if chosen:
            edits[it["inst"]] = chosen
    for r in reading_report:
        r.pop("_gain", None)
        if r.get("rule") == "E":
            print("E-reading", r["lineId"], r["base"], "->", r["reading"], r["witnesses"], r["elementIs"], r["decision"], r["basis"],
                  r["susrotaGainOfIncludingNats"], r["mmsGainOfIncludingNats"], r["supportOfElement"], "ADOPTED" if r["adopted"] else "")
        if r["adopted"] and False:
            print("ADOPTED reading", json.dumps({k: v for k, v in r.items() if k not in ("supportOfElement",)}, ensure_ascii=False))
    for r in om_report:
        print(f"OM {r['lineId']:<15} @{r['groupStartS']:8.2f} {r['decision']:<9} {str(r['basis']):<10} Su gain incl {r['susrotaGainOfIncludingNats']:+7.1f} ({r['susrotaOmSpelling']}) "
              f"MMS gain incl {r['mmsGainOfIncludingNats']:+7.1f} ({r['mmsOmSpelling']}) support {r['supportOfElement']}")

    # ---- final akshara lists per group, coarse times, per-group support ------------------------
    om_undecided = {(r["instance"], r["pos"]) for r in om_report if r["decision"] == "undecided"}
    plan_groups, inst_time, ri = [], {}, 0
    n_both = n_one = n_none = 0
    weak = []
    for G in groups:
        g = G["g"]
        la = group_aks(final_items, f_owner, g, edits)
        rec = {"g": g, "startS": G["startS"], "endS": G["endS"], "pauseBefore": G["pauseBefore"], "pauseAfter": G["pauseAfter"],
               "susrotaDecode": G["decoded"], "patched": g in why_of and g not in rejected, "aksharas": []}
        if la:
            rc, rm = both(la, g)
            sup = AP.support(rc, rm)
            ok_s = sup["susrota"] is not None and sup["susrota"] >= TH["susrota"]
            ok_m = sup["mms"] is not None and sup["mms"] >= TH["mms"]
            rec["support"] = sup
            rec["supportedBy"] = "both" if (ok_s and ok_m) else ("susrota" if ok_s else ("mms" if ok_m else "none"))
            n_both += ok_s and ok_m
            n_one += (ok_s != ok_m)
            n_none += (not ok_s and not ok_m)
            if not (ok_s and ok_m):
                weak.append({"startS": G["startS"], "endS": G["endS"], "supportedBy": rec["supportedBy"], "support": sup,
                             "lines": sorted({lines[a["lineIdx"]]["id"] for a in la})})
            first = {}
            for (a, _b, _p), (_ch, k, _role) in zip(rm["spans"], rm["chars"]):
                first.setdefault(k, a * M.stride)
            for k, a in enumerate(la):
                ln = lines[a["lineIdx"]]
                key = a["lineKey"]
                st = first.get(k)
                if st is not None:
                    cur = inst_time.setdefault(key, [st, st])
                    cur[0], cur[1] = min(cur[0], st), max(cur[1], st)
                rec["aksharas"].append({
                    "ri": ri, "inst": key, "gi": a.get("gi"), "lineId": ln["id"], "unitId": ln["unitId"], "sectionId": ln["sectionId"],
                    "part": ln["part"], "kind": ln["kind"], "metre": ln["metre"], "source": ln["source"],
                    "posInLine": a["posInLine"], "basePos": a["basePos"], "padaIndex": a["padaIndex"], "posInPada": a["posInPada"],
                    "padaForm": a.get("padaForm"), "wordIndex": a["wordIndex"], "isWordFinal": a["isWordFinal"],
                    "isPadaFinal": a.get("isPadaFinal", False), "isLineFinal": a.get("isLineFinal", False),
                    "text": a["text"], "baseText": a.get("baseText"), "readingChanged": a.get("readingChanged", False),
                    "onset": a["onset"], "vowel": a["vowel"], "vowelLength": a["vowelLength"], "mark": a["mark"], "coda": a["coda"],
                    "followCons": a.get("followCons"), "weight": a["weight"], "weightReason": a["weightReason"],
                    "extraMetrical": a.get("extraMetrical", False),
                    "omUndecided": bool(AC.OM in a["text"] and (key, a["basePos"]) in om_undecided),
                })
                ri += 1
        plan_groups.append(rec)

    # ---- unreferenced breath groups + hypotheses ------------------------------------------------
    unref = []
    for rec in plan_groups:
        if rec["aksharas"]:
            continue
        g = rec["g"]
        hyps = []
        for t, hs in EMPTY_HYPOTHESES.items():
            if abs(t - rec["startS"]) > 0.03:
                continue
            for lid, s, e, label in hs:
                ln = ref["lineById"][lid]
                la = [dict(a, lineKey=-1) for a in AP.apply_readings(ref, ln, []) if (s is None or s <= a["basePos"] < e)]
                rc, rm = both(la, g)
                sup = AP.support(rc, rm)
                hyps.append({"hypothesis": label, "text": "".join(a["text"] for a in la), "lineId": lid,
                             "support": sup, "enoughTargetsForTheSupportTest": enough(sup),
                             "mmsLikelihoodGainOverSilenceNats": round(sc(rm, M, g) - AP.blank_score(M, *window(g)), 2),
                             "susrotaLikelihoodGainOverSilenceNats": round(sc(rc, S, g) - AP.blank_score(S, *window(g)), 2),
                             "supported": bool(enough(sup) and passes(sup))})
        unref.append({"startS": rec["startS"], "endS": rec["endS"], "durationS": round(rec["endS"] - rec["startS"], 2),
                      "kind": "voice present, no text supported by either model", "susrotaDecode": rec["susrotaDecode"],
                      "mmsGreedy": M.greedy(rec["startS"] - 0.1, rec["endS"] + 0.1), "hypothesesTested": hyps})
        print("UNREFERENCED", json.dumps(unref[-1], ensure_ascii=False))

    # ---- public summary -------------------------------------------------------------------------
    by_inst: dict[int, list] = {}
    for rec in plan_groups:
        for a in rec["aksharas"]:
            by_inst.setdefault(a["inst"], []).append((rec["g"], a))
    order = sorted(by_inst, key=lambda k: by_inst[k][0][1]["ri"])
    seen: dict[str, int] = {}
    rec_lines = []
    for n, k in enumerate(order):
        lst = by_inst[k]
        ln = ref["lineById"][lst[0][1]["lineId"]]
        seen[ln["id"]] = seen.get(ln["id"], 0) + 1
        nbase = ln["a1"] - ln["a0"]
        bp = [a["basePos"] for _g, a in lst]
        words, cur = [], ""
        for _g, a in lst:
            cur += a["text"]
            if a["isWordFinal"]:
                words.append(cur)
                cur = ""
        if cur:
            words.append(cur)
        gs = sorted({g for g, _a in lst})
        start = inst_time.get(k, [groups[gs[0]]["startS"]])[0]
        nxt = by_inst[order[n + 1]] if n + 1 < len(order) else None
        end = inst_time.get(order[n + 1], [groups[gs[-1]]["endS"]])[0] if (nxt is not None and nxt[0][0] == gs[-1]) else groups[gs[-1]]["endS"]
        part_of_line = [p for p in f_inst[k]["parts"]]
        rec_lines.append({
            "k": n, "lineId": ln["id"], "unitId": ln["unitId"], "sectionId": ln["sectionId"], "part": ln["part"], "kind": ln["kind"],
            "metre": ln["metre"], "source": ln["source"], "instance": seen[ln["id"]],
            "aksStart": min(s for _g, s, _e in part_of_line), "aksEnd": max(e for _g, _s, e in part_of_line),
            "partial": not (min(s for _g, s, _e in part_of_line) == 0 and max(e for _g, _s, e in part_of_line) == nbase),
            "nAksharas": len(lst), "riStart": lst[0][1]["ri"], "riEnd": lst[-1][1]["ri"] + 1,
            "text": " ".join(words), "baseText": ln["text"],
            "readings": [r for r in reading_report if r["instance"] == k and r["adopted"]],
            "om": [r for r in om_report if r["instance"] == k],
            "coarseStartS": round(float(start), 2), "coarseEndS": round(float(end), 2), "breathGroups": gs,
            "patched": any(plan_groups[g]["patched"] for g in gs),
        })
    for r in rec_lines:
        r["timesRecited"] = seen[r["lineId"]]

    units_all = []
    for sec in ref["raw"]["sections"]:
        for u in sec["verses"]:
            n_rec = [seen.get(ln["id"], 0) for ln in u["lines"]]
            units_all.append({"unitId": u["id"], "sectionId": sec["id"], "part": sec["part"], "kind": u["kind"], "lines": len(n_rec),
                              "linesRecited": sum(1 for x in n_rec if x), "timesRecited": max(n_rec) if n_rec else 0})
    sec_summary = []
    for sec in ref["raw"]["sections"]:
        us = [u for u in units_all if u["sectionId"] == sec["id"]]
        sec_summary.append({"sectionId": sec["id"], "name": sec["name"], "part": sec["part"], "kind": sec["kind"], "units": len(us),
                            "unitsRecited": sum(1 for u in us if u["linesRecited"]),
                            "unitsNotRecited": [u["unitId"] for u in us if not u["linesRecited"]],
                            "unitsPartlyRecited": [u["unitId"] for u in us if 0 < u["linesRecited"] < u["lines"]],
                            "unitsRepeated": [{"unitId": u["unitId"], "times": u["timesRecited"]} for u in us if u["timesRecited"] > 1]})
    first_idx = [ref["lineById"][r["lineId"]]["idx"] for r in rec_lines if r["instance"] == 1 and r["source"] == "reference"]
    monotonic = all(b > a for a, b in zip(first_idx, first_idx[1:]))
    all_aks = [a for rec in plan_groups for a in rec["aksharas"]]
    summary = {
        "breathGroups": len(groups), "breathGroupsWithText": sum(1 for r in plan_groups if r["aksharas"]),
        "groupsSupportedByBothModels": int(n_both), "groupsSupportedByOneModel": int(n_one), "groupsSupportedByNeither": int(n_none),
        "recitedLineInstances": len(rec_lines),
        "distinctReferenceLines": len({r["lineId"] for r in rec_lines if r["source"] == "reference"}),
        "addendaLines": len({r["lineId"] for r in rec_lines if r["source"] == "addenda"}),
        "partialLineInstances": sum(1 for r in rec_lines if r["partial"]),
        "recitedAksharas": len(all_aks), "aksharasFromAddenda": sum(1 for a in all_aks if a["source"] == "addenda"),
        "aksharasWithChangedReading": sum(1 for a in all_aks if a["readingChanged"]),
        "referenceUnits": len(units_all), "referenceUnitsRecited": sum(1 for u in units_all if u["linesRecited"]),
        "referenceUnitsRepeated": sum(1 for u in units_all if u["timesRecited"] > 1),
        "firstOccurrencesInReferenceOrder": monotonic,
        "patchesTested": len(patch_report), "patchesAccepted": sum(1 for p in patch_report if p["accepted"]),
        "patchesThatChangeTheBasePlan": sum(1 for p in patch_report if not p["sameAsBase"]),
        "readingCandidatesTested": len(reading_report), "readingsAdopted": sum(1 for r in reading_report if r["adopted"]),
        "omSites": len(om_report), "omPresent": sum(1 for r in om_report if r["decision"] == "present"),
        "omAbsent": sum(1 for r in om_report if r["decision"] == "absent"),
        "omUndecided": sum(1 for r in om_report if r["decision"] == "undecided"),
        "unreferencedBreathGroups": len(unref), "unreferencedSeconds": round(sum(u["durationS"] for u in unref), 2),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("groups not supported by both models:")
    for w in weak:
        print("  ", json.dumps(w, ensure_ascii=False))
    meta = {
        "title": "Vishnu Sahasranama recording: the text as recited (reference lines in recited order)",
        "status": "PROTOTYPE. Derived from two ASR models' emissions under stated rules; no listener has checked it. One reciter, one tradition.",
        "generatedBy": "research/pronunciation-ai/scripts/msv/align_03_recited.py", "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "rules": {"P": "patch accepted iff added aksharas reach the support threshold in >= 1 model",
                  "E": {"mmsGainNats": E_MMS_GAIN, "absentSumNats": E_ABSENT_SUM}, "R": {"sumGainNats": R_SUM_GAIN, "maxLossNats": R_MAX_LOSS},
                  "minTargets": {"susrota": MIN_SU_TARGETS, "mms": MIN_MMS_TARGETS}},
        "supportCalibration": calib, "coarseDp": coarse["summary"], "summary": summary,
    }
    AC.dump({"meta": meta, "lines": rec_lines, "sections": sec_summary, "unreferenced": unref, "patches": patch_report,
             "groupsNotSupportedByBothModels": weak, "readingTests": reading_report, "omTests": om_report},
            os.path.join(AC.ALIGN_DIR, "as_recited.json"))
    AC.dump({"meta": meta, "groups": plan_groups}, os.path.join(AC.ALIGN_DIR, "recited_plan.json"), indent=None)
    print("wrote as_recited.json, recited_plan.json")


if __name__ == "__main__":
    main()
