"""
text_report.py -- re-derive, from the files on disk, every number quoted in
/Users/bodas/SlokaSteps/ml/msv/notes/01-text.md, and check the reference's invariants.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).

Usage (after `source ~/SlokaSteps/ml/env.sh`, and after text_fetch.py, text_scan.py --selftest,
text_build_reference.py and text_app_slokas.py):
  python -I text_report.py [--root /Users/bodas/SlokaSteps/ml/msv/text]

Output: prints a JSON report and writes <root>/text_report.json (private folder).
Exit status 1 if an invariant fails.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

sys.dont_write_bytecode = True  # run with `python -I`: keep bytecode caches out of the repo
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (HERE, SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)
import common_text as ct  # noqa: E402
import text_build_reference as tb  # noqa: E402
import text_scan as ts  # noqa: E402
import text_sources as src  # noqa: E402

DEFAULT_ROOT = "/Users/bodas/SlokaSteps/ml/msv/text"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    R = a.root
    ref = json.load(open(os.path.join(R, "reference.json"), encoding="utf-8"))
    var = json.load(open(os.path.join(R, "variants.json"), encoding="utf-8"))
    st = json.load(open(os.path.join(R, "scan_selftest.json"), encoding="utf-8"))
    app = json.load(open(os.path.join(R, "app_slokas_scansion.json"), encoding="utf-8"))
    man = json.load(open(os.path.join(R, "sources.json"), encoding="utf-8"))

    rep: dict = {}
    fails: list[str] = []

    # ---------------- invariants
    gi = 0
    n_lines = 0
    ct_diff = collections.Counter()
    ct_diff_examples = []
    sec_kinds = collections.Counter()
    sec_parts = collections.OrderedDict()
    units = collections.Counter()
    part_tbl = collections.OrderedDict()
    om = 0
    pada_final = 0
    for s in ref["sections"]:
        sec_kinds[s["kind"]] += 1
        sec_parts.setdefault(s["part"], 0)
        sec_parts[s["part"]] += 1
        for v in s["verses"]:
            if v["kind"] != s["kind"]:
                fails.append(f"unit {v['id']} kind differs from its section {s['id']}")
            units[("base" if v["inBase"] else "witnessOnly", v["kind"])] += 1
            if v["id"].startswith("nama-v") and v.get("sourceNumber") != int(v["id"][-3:]):
                fails.append(f"{v['id']} printed number {v.get('sourceNumber')}")
            row = part_tbl.setdefault(s["part"], collections.Counter())
            if v["inBase"]:
                row[v["kind"]] += 1
                for w in v["attestedIn"]:
                    row["units_in_" + w] += 1
            for l in v["lines"]:
                n_lines += 1
                flat = [x for p in l["padas"] for x in p["aksharas"]]
                if v["inBase"]:
                    row["aksharas"] += len(flat)
                for x in flat:
                    if x["gi"] != gi:
                        fails.append(f"gi not contiguous at {l['id']}")
                    gi += 1
                    om += x["text"] == ts.OM
                    pada_final += x["isPadaFinal"]
                if "".join(x["text"] for x in flat) != ts.clean_line(l["text"]).replace(" ", ""):
                    fails.append(f"akshara texts do not rebuild line {l['id']}")
                if len(flat) != l["aksharaCount"]:
                    fails.append(f"aksharaCount wrong at {l['id']}")
                theirs = ct.segment_aksharas(l["text"])
                if [x["text"] for x in flat] != theirs:
                    why = "line contains OM (common_text drops it)" if ts.OM in l["text"] else (
                        "halanta consonant before a vowel-initial word" if len(theirs) > len(flat) else "other")
                    ct_diff[why] += 1
                    if why != "line contains OM (common_text drops it)" and len(ct_diff_examples) < 6:
                        ct_diff_examples.append({"line": l["id"], "text_scan": len(flat), "common_text": len(theirs)})
    rep["invariants"] = {"failures": fails, "linesChecked": n_lines, "aksharasChecked": gi}
    rep["counts"] = {
        "sections": len(ref["sections"]), "sectionsByKind": dict(sec_kinds), "sectionsByPart": dict(sec_parts),
        "units": {f"{a_}-{b_}": n for (a_, b_), n in sorted(units.items())},
        "lines": n_lines, "aksharasInFile": gi, "aksharasInBase": ref["meta"]["counts"]["aksharasInBase"],
        "omAksharas": om, "padaFinalAksharas": pada_final,
        "perPartBase": {k: dict(v) for k, v in part_tbl.items()},
    }
    only_a = collections.Counter()
    only_a_aks = 0
    n_wit = collections.Counter()
    for s in ref["sections"]:
        for v in s["verses"]:
            if not v["inBase"]:
                continue
            n_wit[(v["kind"], len(v["attestedIn"]))] += 1
            if v["attestedIn"] == ["A"]:
                only_a[(s["part"], v["kind"])] += 1
                only_a_aks += sum(l["aksharaCount"] for l in v["lines"])
    rep["baseUnitsFoundOnlyInWitnessA"] = {
        "units": sum(only_a.values()), "aksharas": only_a_aks,
        "byPartAndKind": {f"{p_}:{k_}": n for (p_, k_), n in sorted(only_a.items())},
        "verses": sum(n for (p_, k_), n in only_a.items() if k_ == "verse"),
    }
    rep["baseUnitsByNumberOfWitnesses"] = {f"{k_}:{n_}": c for (k_, n_), c in sorted(n_wit.items())}
    rep["segmentationVsCommonText"] = {"linesDiffering": sum(ct_diff.values()), "of": n_lines,
                                       "byCause": dict(ct_diff), "examples": ct_diff_examples}

    # ---------------- base fidelity: witness A re-tokenised must equal the reference base stream
    a_lines = src.load_A(R)
    a_tok = tb.witness_tokens(a_lines)["r0"]
    base_stream = []
    for s in ref["sections"]:
        for v in s["verses"]:
            if v["inBase"]:
                for l in v["lines"]:
                    base_stream += tb.three_forms(l["text"])[0]
    import difflib
    sm = difflib.SequenceMatcher(None, a_tok, base_stream, autojunk=False)
    diffs = [(t, "".join(a_tok[i1:i2]), "".join(base_stream[j1:j2])) for t, i1, i2, j1, j2 in sm.get_opcodes()
             if t != "equal"]
    rep["baseFidelity"] = {"witnessAAksharas": len(a_tok), "referenceBaseAksharas": len(base_stream),
                           "differences": diffs}

    # ---------------- build report numbers
    S = var["summary"]
    for k in ("alignment", "metresBaseVerses", "anushtubhPadaForms", "weightsBase", "weightReasonsBase", "namaVerses",
              "namaVersesWith32Syllables", "namaVersesNot32", "variantRecordsByWitnessAndKind", "variantSitesByKind",
              "witnessOnlyPassages", "transposedPassages", "baseUnitsAttestedIn", "baseVersesAttestedIn",
              "versesWithMetreNotes", "linesInBase"):
        rep[k] = S[k]
    rep["irregularVerses"] = var["irregularVerses"]
    rep["witnessOnly"] = [{k: x[k] for k in ("id", "witness", "afterUnit", "aksharas")} for x in var["witnessOnly"]]
    rep["transposed"] = [{k: x[k] for k in ("witness", "units", "standsAfterUnit")} for x in var["transposed"]]

    # ---------------- variant sites
    sites = collections.Counter()
    by_part = collections.Counter()
    alone = []
    reading_sites = []
    lines_with_reading = set()
    for s in ref["sections"]:
        for v in s["verses"]:
            for l in v["lines"]:
                for x in l["variants"]:
                    sites[x["kind"]] += 1
                    by_part[(s["part"], x["kind"])] += 1
                    if x["kind"] != "reading":
                        continue
                    lines_with_reading.add(l["id"])
                    ws = sorted({q["witness"] for q in x["readings"] if q["witness"] in "BCD"})
                    rec = {"line": l["id"], "aks": [x["aksStart"], x["aksEnd"]], "base": x["base"],
                           "readings": {q["witness"]: q["text"] for q in x["readings"]},
                           "agreeWithBase": x["agreeWithBase"], "passageAbsentIn": x["passageAbsentIn"]}
                    reading_sites.append(rec)
                    if len(ws) >= 2 and not x["agreeWithBase"]:
                        rec2 = dict(rec)
                        rec2["witnessesGiveOneReading"] = len({q["text"] for q in x["readings"]
                                                               if q["witness"] in "BCD"}) == 1
                        alone.append(rec2)
    only = collections.Counter()
    for r_ in reading_sites:
        ws = sorted(w for w in r_["readings"] if w in "BCD")
        only["+".join(ws) if ws else "inline-note-only"] += 1
    rep["variantSites"] = {
        "total": sum(sites.values()), "byKind": dict(sites),
        "byPartAndKind": {f"{p}:{k}": n for (p, k), n in sorted(by_part.items())},
        "readingSitesByDisagreeingWitnesses": dict(only),
        "linesWithAtLeastOneReadingSite": len(lines_with_reading),
        "baseStandsAloneAgainstTwoOrMore": alone,
        "readingSitesBandD": [r_ for r_ in reading_sites if set(r_["readings"]) & {"B", "D", "A-inline", "B-inline"}],
    }

    # ---------------- self test + app + sources
    rep["scanSelftest"] = {**st["summary"], "failed": [t for t in st["tests"] if not t["pass"]],
                           "byGroup": {g: {"pass": sum(1 for t in st["tests"] if t["group"] == g and t["pass"]),
                                           "total": sum(1 for t in st["tests"] if t["group"] == g)}
                                       for g in sorted({t["group"] for t in st["tests"]})}}
    rep["appSlokas"] = app["summary"]
    rep["sources"] = [{"id": s["id"], "page": s["page"], "files": len(s["files"]),
                       "bytes": sum(f["bytes"] for f in s["files"]),
                       "revisions": [f.get("wikiRevId") for f in s["files"] if f.get("wikiRevId")]}
                      for s in man["sources"]]

    out = os.path.join(R, "text_report.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(rep, fh, ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    print("wrote", out)
    print("INVARIANT FAILURES:", len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
