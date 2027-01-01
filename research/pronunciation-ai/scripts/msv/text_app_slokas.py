"""
text_app_slokas.py -- run the scansion tool (text_scan.py) over the app's own sloka lines
and note which of them also occur in the Vishnu Sahasranama reference.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).

Reads the Devanagari strings READ-ONLY from src/content/slokas/*.ts (never writes there).
The app text is prototype content; nothing here makes it official, and the metre guess is
a tool output, not an authoritative statement about any sloka.

Usage (after `source ~/SlokaSteps/ml/env.sh`, and after text_build_reference.py):
  python -I text_app_slokas.py \
      [--slokas /Users/bodas/conductor/workspaces/slokasteps/cambridge/src/content/slokas] \
      [--root /Users/bodas/SlokaSteps/ml/msv/text]

Output: <root>/app_slokas_scansion.json  (layout described in its own "schema" field)
"""
from __future__ import annotations

import argparse
import collections
import difflib
import glob
import json
import os
import re
import sys
import time

sys.dont_write_bytecode = True  # run with `python -I`: keep bytecode caches out of the repo
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for p in (HERE, SCRIPTS):
    if p not in sys.path:
        sys.path.insert(0, p)
import common_text as ct  # noqa: E402
import text_build_reference as tb  # noqa: E402
import text_scan as ts  # noqa: E402

DEFAULT_SLOKAS = "/Users/bodas/conductor/workspaces/slokasteps/cambridge/src/content/slokas"
DEFAULT_ROOT = "/Users/bodas/SlokaSteps/ml/msv/text"
SKIP = {"index.ts", "buildActivities.ts"}

_STR = r"""(?:'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|`(?:\\.|[^`\\])*`)"""
_STR_EXPR = re.compile(rf"({_STR}(?:\s*\+\s*{_STR})*)", re.S)
_ONE_STR = re.compile(_STR, re.S)
_ESC = {"n": "\n", "t": "\t", "r": "\r", "'": "'", '"': '"', "`": "`", "\\": "\\"}


def js_string(expr: str) -> str:
    """Evaluate a JS string literal or a '+' concatenation of literals (no interpolation)."""
    out = []
    for lit in _ONE_STR.findall(expr):
        body = lit[1:-1]
        body = re.sub(r"\\u\{?([0-9a-fA-F]{4,6})\}?", lambda m: chr(int(m.group(1), 16)), body)
        body = re.sub(r"\\(.)", lambda m: _ESC.get(m.group(1), m.group(1)), body, flags=re.S)
        out.append(body)
    return "".join(out)


def parse_sloka_file(path: str) -> dict | None:
    src_text = open(path, encoding="utf-8").read()
    m = re.search(r"const\s+id\s*=\s*(" + _STR + ")", src_text)
    if not m:
        return None
    sloka_id = js_string(m.group(1))
    m = re.search(r"const\s+lines\s*:\s*SlokaLine\[\]\s*=\s*\[", src_text)
    if not m:
        return None
    # the array literal ends at the first "]" at bracket depth 0 that is outside a string
    i, depth, end = m.end(), 1, None
    while i < len(src_text):
        ch = src_text[i]
        if ch in "'\"`":
            sm = _ONE_STR.match(src_text, i)
            i = sm.end() if sm else i + 1
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                end = i
                break
        i += 1
    block = src_text[m.end():end]
    lines = []
    for om in re.finditer(r"\{(.*?)\n\s*\},?", block, re.S):
        obj = om.group(1)
        idm = re.search(r"\bid\s*:\s*(" + _STR + ")", obj)
        dm = re.search(r"\bdevanagari\s*:\s*" + _STR_EXPR.pattern, obj, re.S)
        if not idm or not dm:
            continue
        line_id = js_string(idm.group(1)).replace("${id}", sloka_id)
        lines.append({"id": line_id, "devanagari": js_string(dm.group(1))})
    return {"id": sloka_id, "file": os.path.basename(path), "lines": lines}


def load_reference_lines(root: str) -> list[dict]:
    ref = json.load(open(os.path.join(root, "reference.json"), encoding="utf-8"))
    out = []
    for s in ref["sections"]:
        for v in s["verses"]:
            for l in v["lines"]:
                r0, _c1, c2 = tb.three_forms(l["text"])
                out.append({"id": l["id"], "unit": v["id"], "inBase": v["inBase"], "r0": r0, "c2": c2})
    return out


def find_in_reference(text: str, ref_lines: list[dict]) -> list[dict]:
    r0, _c1, c2 = tb.three_forms(text)
    if not c2:
        return []
    hits = []
    for rl in ref_lines:
        if not rl["c2"]:
            continue
        if rl["c2"] == c2:
            hits.append({"refLineId": rl["id"], "match": "identical" if rl["r0"] == r0 else "same-after-spelling-normalisation",
                         "aksharaSimilarity": 1.0})
        elif abs(len(rl["c2"]) - len(c2)) <= 3:
            ratio = difflib.SequenceMatcher(None, rl["c2"], c2, autojunk=False).ratio()
            if ratio >= 0.8:
                hits.append({"refLineId": rl["id"], "match": "near", "aksharaSimilarity": round(ratio, 3)})
    return hits


def akshara_out(a: dict) -> dict:
    keys = ("text", "onset", "vowel", "vowelLength", "mark", "coda", "followCons", "weight", "weightReason",
            "isPadaFinal", "isLineFinal", "wordIndex", "isWordFinal")
    rec = {k: a[k] for k in keys}
    if a.get("extraMetrical"):
        rec["extraMetrical"] = True
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slokas", default=DEFAULT_SLOKAS)
    ap.add_argument("--root", default=DEFAULT_ROOT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    ref_lines = load_reference_lines(a.root)

    slokas_out = []
    totals = collections.Counter()
    metre_count = collections.Counter()
    unclean = []
    for path in sorted(glob.glob(os.path.join(a.slokas, "*.ts"))):
        if os.path.basename(path) in SKIP:
            continue
        parsed = parse_sloka_file(path)
        if parsed is None or not parsed["lines"]:
            unclean.append({"file": os.path.basename(path), "issue": "no `const id` / `const lines: SlokaLine[]` found"})
            continue
        totals["slokas"] += 1
        # --- verse groups: an app line that holds a whole verse is its own group; otherwise
        #     consecutive lines up to a double danda form one verse. A line that begins with OM
        #     (a closing "om shantih ..." formula) is kept out of the metre analysis.
        entries = []
        for ln in parsed["lines"]:
            dls = ts.split_danda_lines(ln["devanagari"])
            first_word = (ts.clean_line(ln["devanagari"]).split() or [""])[0]
            entries.append({**ln, "dls": dls, "nonMetrical": first_word in (ts.OM, "ओं", "ओम्"),
                            "closes": ts.DDANDA in ln["devanagari"]})
        groups, cur = [], []
        for e in entries:
            if e["nonMetrical"]:
                continue
            if len(e["dls"]) >= 2 and e["closes"] and not cur:
                groups.append([e])
                continue
            cur.append(e)
            if e["closes"]:
                groups.append(cur)
                cur = []
        if cur:
            groups.append(cur)

        line_scan = {}
        groups_out = []
        for g in groups:
            flat_lines = [d for e in g for d in e["dls"]]
            res = ts.scan_verse(flat_lines)
            k = 0
            for e in g:
                line_scan[e["id"]] = res["lines"][k:k + len(e["dls"])]
                k += len(e["dls"])
            groups_out.append({"lineIds": [e["id"] for e in g], "metre": res["metre"], "metreClass": res["metreClass"],
                               "metreNotes": res["metreNotes"], "syllablesPerDandaLine": res["syllablesPerLine"],
                               "syllableCount": res["syllableCount"]})
            metre_count[res["metre"]] += 1
            totals["verseGroups"] += 1
        for e in entries:
            if e["nonMetrical"]:
                line_scan[e["id"]] = ts.scan_verse(e["dls"], prose=True)["lines"]

        lines_out = []
        for e in entries:
            totals["appLines"] += 1
            grp = next((g for g in groups_out if e["id"] in g["lineIds"]), None)
            issues = []
            dl_out = []
            n_aks = 0
            for d, sl in zip(e["dls"], line_scan[e["id"]]):
                flat = [x for p in sl["padas"] for x in p["aksharas"]]
                n_aks += len(flat)
                totals["dandaLines"] += 1
                if "".join(x["text"] for x in flat) != sl["clean"].replace(" ", ""):
                    issues.append("akshara texts do not concatenate back to the cleaned line")
                theirs = ct.segment_aksharas(d)
                if [x["text"] for x in flat] != theirs:
                    issues.append(f"segmentation differs from common_text.segment_aksharas "
                                  f"({len(flat)} vs {len(theirs)} aksharas)")
                    totals["dandaLinesDifferingFromCommonText"] += 1
                dl_out.append({"text": d, "norm": ct.normalise_devanagari(d), "words": sl["words"],
                               "pattern": sl["pattern"], "aksharaCount": len(flat),
                               "aksharaCountCommonText": len(theirs),
                               "padas": [{"pattern": p["pattern"], "form": p.get("form"),
                                          "aksharas": [akshara_out(x) for x in p["aksharas"]]} for p in sl["padas"]],
                               "inVishnuSahasranamaReference": find_in_reference(d, ref_lines)})
            totals["aksharas"] += n_aks
            stray = sorted(set(re.findall(r"[^\u0900-\u097F\s]", e["devanagari"])))
            if stray:
                issues.append("non-Devanagari characters ignored: " + " ".join(repr(c) for c in stray))
            if e["nonMetrical"]:
                metre = "non-metrical (line begins with OM; scanned as prose)"
            else:
                metre = grp["metre"]
                if grp["metre"] == "unknown" or grp["metre"].endswith(("unidentified", "mixed")):
                    issues.append("no supported metre fits: " + "; ".join(grp["metreNotes"]))
                elif [n for n in grp["metreNotes"] if "OM" not in n]:
                    issues.append("metre irregularities: " + "; ".join(grp["metreNotes"]))
            clean = not issues
            if not clean:
                unclean.append({"slokaId": parsed["id"], "lineId": e["id"], "issues": issues})
                totals["appLinesNotClean"] += 1
            if any(h for d in dl_out for h in d["inVishnuSahasranamaReference"]):
                totals["appLinesFoundInReference"] += 1
            lines_out.append({"id": e["id"], "devanagari": e["devanagari"], "metre": metre, "cleanScan": clean,
                              "issues": issues, "aksharaCount": n_aks, "dandaLines": dl_out})
        in_ref = sorted({h["refLineId"].rsplit(".", 1)[0] for l in lines_out for d in l["dandaLines"]
                         for h in d["inVishnuSahasranamaReference"]})
        slokas_out.append({"id": parsed["id"], "file": parsed["file"], "verseGroups": groups_out,
                           "occursInVishnuSahasranamaReferenceUnits": in_ref, "lines": lines_out})

    summary = {**dict(totals), "metreGuessPerVerseGroup": dict(metre_count.most_common()),
               "slokasFoundInReference": [s["id"] for s in slokas_out if s["occursInVishnuSahasranamaReferenceUnits"]],
               "notClean": unclean}
    out = {
        "generatedBy": "research/pronunciation-ai/scripts/msv/text_app_slokas.py",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "status": "Tool output over PROTOTYPE app content. The metre is a guess from syllable counts and "
                  "laghu/guru patterns, not an authoritative statement; nothing here is a pronunciation score.",
        "schema": "slokas[] {id, file, verseGroups[] {lineIds, metre, metreClass, metreNotes, syllablesPerDandaLine, "
                  "syllableCount}, occursInVishnuSahasranamaReferenceUnits[], lines[] {id, devanagari, metre, "
                  "cleanScan, issues[], aksharaCount, dandaLines[] {text, norm, words[], pattern (G/L string), "
                  "aksharaCount, aksharaCountCommonText, padas[] {pattern, form, aksharas[] {text, onset, vowel, "
                  "vowelLength short|long, mark ''|anusvara|visarga, coda, followCons, weight laghu|guru, "
                  "weightReason, isPadaFinal, isLineFinal, wordIndex, isWordFinal}}, "
                  "inVishnuSahasranamaReference[] {refLineId, match, aksharaSimilarity}}}}. An app line may hold "
                  "one pada, one half-verse or a whole verse; dandaLines are its danda-delimited parts. The pada "
                  "split and metre come from scanning the whole verse group (verseGroups), not the line alone.",
        "summary": summary,
        "slokas": slokas_out,
    }
    path = os.path.join(a.root, "app_slokas_scansion.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for s in slokas_out:
        for g in s["verseGroups"]:
            print(f"{s['id']:34s} {len(g['lineIds'])} line(s)  {g['metre']:16s} syllables {g['syllablesPerDandaLine']}"
                  + (f"  notes: {g['metreNotes']}" if g["metreNotes"] else ""))
    print("wrote", path)


if __name__ == "__main__":
    main()
