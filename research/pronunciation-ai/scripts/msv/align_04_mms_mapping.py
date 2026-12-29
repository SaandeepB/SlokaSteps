"""
align_04_mms_mapping.py -- MSV study, ALIGNMENT stage: choose the Devanagari -> roman spelling for MMS_FA
by measurement.

For every spelling decision listed in align_roman.ALTERNATIVES the script asks the MMS_FA model itself:
under which spelling is the forced-alignment likelihood of confidently reconciled lines higher?
Sample = breath groups that hold exactly one reference line which the Su-srota coarse reconciliation
matched with coverage >= 0.9 (align_01_coarse.py --stream susrota), so the text of the span is not in
doubt. Score = sum over the sample of the best-path log-likelihood (torchaudio.functional.forced_align
on the saved MMS emissions). Coordinate ascent from align_roman.BASE_PROFILE; passes repeat until nothing
changes. Adoption rule (fixed before looking at any alignment result): an alternative is adopted only
when the model clearly prefers it -- total gain >= MIN_TOTAL nats AND mean gain per affected akshara
>= MIN_PER_AKSHARA nats. Otherwise the more explicit starting spelling is kept, so that each sound keeps
its own character wherever the model does not object.

This selects a SPELLING FOR AN ALIGNER. It is not evidence about pronunciation: a CTC model's preferred
spelling reflects the romanisation of its training text.

Usage:  python -I align_04_mms_mapping.py
Output: MSV_ROOT/align/mms_roman_profile.json  {profile, baseProfile, sample, trials[], adopted[]}
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402
import align_roman as AR  # noqa: E402

MARGIN_S = 0.30
MIN_TOTAL = 20.0
MIN_PER_AKSHARA = 0.2


def main() -> None:
    ref = AC.load_reference()
    lines, aks = ref["lines"], ref["aks"]
    coarse = json.load(open(os.path.join(AC.ALIGN_DIR, "coarse_susrota.json"), encoding="utf-8"))
    groups, _toks, hyp = AC.asr_aksharas()
    lp, labels = AC.load_mms_emissions()
    col = {c: i for i, c in enumerate(labels)}

    by_group: dict[int, list[dict]] = {}
    for it in coarse["instances"]:
        if it["hypRange"] is None:
            continue
        gs = {hyp[h]["g"] for h in range(it["hypRange"][0], it["hypRange"][1])}
        for g in gs:
            by_group.setdefault(g, []).append(it)
    sample = []
    for g in groups:
        its = by_group.get(g["g"], [])
        if len(its) != 1:
            continue
        it = its[0]
        ln = lines[it["lineIdx"]]
        if it["coverage"] < 0.9 or it["ins"] > 0 or ln["kind"] != "verse":
            continue
        if any(a["text"].startswith(AC.OM) for a in aks[ln["a0"]: ln["a1"]]):
            continue
        sample.append((g, ln))
    print(f"sample: {len(sample)} breath groups (one confidently reconciled verse line each), "
          f"{sum(ln['a1'] - ln['a0'] for _g, ln in sample)} aksharas")

    cache: dict[tuple[int, str], float] = {}

    def total(prof: dict) -> tuple[float, int]:
        tot, nchar = 0.0, 0
        for g, ln in sample:
            f0 = max(0, int((g["startS"] - MARGIN_S) / AC.MMS_STRIDE_S))
            f1 = min(lp.shape[0], int((g["endS"] + MARGIN_S) / AC.MMS_STRIDE_S))
            s = AR.roman_string(aks[ln["a0"]: ln["a1"]], prof)
            if (g["g"], s) not in cache:
                cache[(g["g"], s)] = AC.forced_align(lp[f0:f1], [col[c] for c in s])[1]
            tot += cache[(g["g"], s)]
            nchar += len(s)
        return tot, nchar

    def affected(p1: dict, p2: dict) -> int:
        n = 0
        for _g, ln in sample:
            la = aks[ln["a0"]: ln["a1"]]
            r1, r2 = AR.romanise_line(la, p1), AR.romanise_line(la, p2)
            for k in range(len(la)):
                if [c for c, kk, _ in r1 if kk == k] != [c for c, kk, _ in r2 if kk == k]:
                    n += 1
        return n

    prof = dict(AR.BASE_PROFILE)
    best, nchar = total(prof)
    print(f"base profile: total log-likelihood {best:.1f} over {nchar} characters")
    trials, adopted = [], []
    for pas in range(1, 4):
        changed = False
        for name, change in AR.ALTERNATIVES:
            if all(prof.get(k) == v for k, v in change.items()):
                continue
            cand = dict(prof)
            cand.update(change)
            sc, nc = total(cand)
            na = affected(prof, cand)
            per = (sc - best) / max(na, 1)
            ok = (sc - best) >= MIN_TOTAL and per >= MIN_PER_AKSHARA
            trials.append({"pass": pas, "alternative": name, "change": change, "totalLogLik": round(sc, 2),
                           "deltaVsCurrent": round(sc - best, 2), "aksharasAffected": na, "deltaPerAffectedAkshara": round(per, 3),
                           "characters": nc, "adopted": bool(ok)})
            print(f"pass {pas}  {name:<48} delta {sc - best:+10.1f}  affected {na:5d}  per akshara {per:+7.3f}  {'ADOPTED' if ok else ''}")
            if ok:
                prof, best = cand, sc
                adopted.append(name)
                changed = True
        if not changed:
            break
    print("final total", round(best, 1))
    print("final profile", json.dumps(prof, ensure_ascii=False))
    AC.dump({"profile": prof, "baseProfile": AR.BASE_PROFILE,
             "sample": {"breathGroups": len(sample), "aksharas": int(sum(ln["a1"] - ln["a0"] for _g, ln in sample)),
                        "rule": "one verse line per breath group, Su-srota coarse coverage >= 0.9, no insertions, no OM"},
             "adoptionRule": {"minTotalGainNats": MIN_TOTAL, "minGainPerAffectedAksharaNats": MIN_PER_AKSHARA},
             "finalTotalLogLik": round(best, 2), "trials": trials, "adopted": adopted,
             "note": "spelling for an aligner chosen by the aligner's own likelihood; not evidence about pronunciation"},
            AR.PROFILE_PATH)


if __name__ == "__main__":
    main()
