"""
sv_02_measure.py -- run the four measurements of report 22 on every clip in the manifest.

Usage (after `source /Users/bodas/SlokaSteps/ml/env.sh`):
    python -I sv_02_measure.py [--force] [--only SUBSTRING]

Reads   OUT_ROOT/manifest.json and the WAVs it lists (generated speech only).
Writes  OUT_ROOT/measure/<clipId>.json   full per-clip record (per-vowel rows, pauses, transcripts)
        OUT_ROOT/measure/<clipId>.f0.npy [2, N] times (s) and F0 (Hz, 0 = unvoiced)
        OUT_ROOT/measure/summary.json / summary.tsv   one flat row per clip

Everything runs on CPU. See sv_metrics.py for what each number is. Nothing here is a pronunciation
score; the ASR round trip is asr-only evidence.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sv_common as C  # noqa: E402
import sv_metrics as M  # noqa: E402


def classify_pauses(tim: dict, sl: dict, vowel_start: dict) -> list[dict]:
    aks = sl["aks"]
    out = []
    for p in tim["pauses"]:
        mid = 0.5 * (p["startS"] + p["endS"])
        before = [a["idx"] for a in aks if vowel_start.get(a["idx"], 1e9) < mid]
        if not before or len(before) == len(aks):
            kind, after = "edge", (before[-1] if before else -1)
        else:
            after = before[-1]
            a, nxt = aks[after], aks[after + 1]
            if a["isLineFinal"]:
                kind = "line"
            elif a["isPadaFinal"]:
                kind = "pada"
            elif nxt["firstOfWord"]:
                kind = "word"
            else:
                kind = "inside-word"
        out.append(dict(p, afterAkshara=after, afterText=aks[after]["text"] if after >= 0 else "", kind=kind))
    return out


def measure_clip(entry: dict, sl: dict, mms: M.MMS, sus: M.Susrota) -> dict:
    x, sr = M.load_audio(entry["wav"])
    tim = M.timing(x, sr)
    segs = M.speech_segments(tim)
    em, ftime = mms.emission(x, sr, segs)
    iv = M.inherent_vowel_table(mms, em, ftime, sl["aks"], tim)
    hyp, lp = sus.by_segment(x, sr, segs)
    hyp_whole = sus.greedy(sus.logprobs(x, sr))
    ref = C.verse_text(sl)
    aer = C.akshara_error(ref, hyp)
    site2 = M.susrota_site_test(sus, lp, sl)
    for r in iv["rows"]:
        if r["ak"] in site2["dLLvirama"]:
            r["susDLL"] = site2["dLLvirama"][r["ak"]]
    times, f0, pinfo = M.f0_track(entry["wav"])
    tune = M.tune_metrics(times, f0)
    pauses = classify_pauses(tim, sl, iv["vowelStartS"])
    n = sl["nAksharas"]
    span = tim["speechEndS"] - tim["speechStartS"]
    pause_total = sum(p["durS"] for p in pauses if p["kind"] != "edge")
    n_bound = len(sl["padaSizes"]) - 1
    at_bound = [p for p in pauses if p["kind"] in ("pada", "line")]
    rec = {
        "clipId": entry["clipId"], "wav": entry["wav"], "sampleRate": sr,
        "settings": {k: entry[k] for k in ("slokaId", "model", "speaker", "languageCode", "script", "pace", "temperature",
                                             "pitch", "layout", "rep", "imported", "note")},
        "timing": {"fileDurationS": tim["fileDurationS"], "speechStartS": tim["speechStartS"], "speechEndS": tim["speechEndS"],
                   "speechSpanS": round(span, 3), "nAksharas": n, "syllPerS": round(n / span, 2),
                   "articulationSyllPerS": round(n / max(1e-6, span - pause_total), 2),
                   "pauseTotalS": round(pause_total, 3), "pauses": pauses, "padaBoundaries": n_bound,
                   "padaBoundariesWithPause": len({p["afterAkshara"] for p in at_bound}),
                   "pausesNotAtPadaBoundary": len([p for p in pauses if p["kind"] in ("word", "inside-word")])},
        "inherentVowel": {"aligner": "torchaudio MMS_FA", "roman": iv["roman"], "llPerChar": iv["llPerChar"], "mmsGreedy": iv["greedy"],
                          "rows": iv["rows"], "summary": M.summarise_sites(iv["rows"])},
        "segments": [[round(a, 3), round(b, 3)] for a, b in segs],
        "asr": {"model": "Su-srota v13b CTC greedy, decoded per speech stretch (asr-only evidence)", "hyp": hyp, **aer,
                "wholeClipHyp": hyp_whole, "wholeClipAer": C.akshara_error(ref, hyp_whole)["aer"]},
        "susrotaSites": {},
        "tune": dict(tune, pitchFloorCeil=pinfo),
    }
    for site in ("WF", "WF1", "MC", "MP"):
        vals = [r["susDLL"] for r in iv["rows"] if r["site"] == site and "susDLL" in r]
        if vals:
            rec["susrotaSites"][site] = {"n": len(vals), "nAFitsBetter": int(sum(v > 0 for v in vals)),
                                         "share": round(sum(v > 0 for v in vals) / len(vals), 3),
                                         "medianDLL": round(float(np.median(vals)), 2)}
    np.save(os.path.join(C.MEASURE_DIR, entry["clipId"] + ".f0.npy"), np.vstack([times, f0]).astype(np.float32))
    return rec


def flat(rec: dict) -> dict:
    s, t, iv, a, tu = rec["settings"], rec["timing"], rec["inherentVowel"]["summary"], rec["asr"], rec["tune"]
    ss = rec["susrotaSites"]
    row = {"clipId": rec["clipId"], "sloka": s["slokaId"], "model": s["model"], "speaker": s["speaker"], "lang": s["languageCode"],
           "script": s["script"], "pace": s["pace"], "temperature": s["temperature"], "pitch": s["pitch"], "layout": s["layout"],
           "fileS": t["fileDurationS"], "speechS": t["speechSpanS"], "syllPerS": t["syllPerS"], "articSyllPerS": t["articulationSyllPerS"],
           "padaPauses": f"{t['padaBoundariesWithPause']}/{t['padaBoundaries']}", "otherPauses": t["pausesNotAtPadaBoundary"],
           "pauseTotalS": t["pauseTotalS"], "aer": round(a["aer"], 3), "cer": round(a["cer"], 3),
           "aerWholeClip": round(a["wholeClipAer"], 3), "nSegments": len(rec["segments"]),
           "mmsLLperChar": rec["inherentVowel"]["llPerChar"]}
    for site in ("WF", "MC", "MP"):
        d = iv.get(site, {"n": 0})
        row[f"{site}_n"] = d["n"]
        row[f"{site}_kept"] = d.get("nRetained")
        row[f"{site}_weak"] = d.get("nWeak")
        row[f"{site}_absent"] = d.get("nAbsent")
        row[f"{site}_share"] = d.get("share")
        row[f"{site}_slotVsIU"] = d.get("slotVsShortIU")
        row[f"{site}_slotVsProtA"] = d.get("slotVsProtectedA")
        row[f"{site}_susShare"] = ss.get(site, {}).get("share")
    for k in ("f0MedianHz", "rangeSt_p5_p95", "sdSt", "levelShareK3", "levelNullK3", "levelExcessK3", "levelShareK5",
              "levelNullK5", "levelExcessK5", "steadyShare150ms", "medianAbsSlopeStPerS", "voicedFrames"):
        row[k] = tu.get(k)
    row["hyp"] = a["hyp"]
    return row


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    C.ensure_dirs()
    man = C.load_manifest()
    slokas = C.load_slokas()
    todo = []
    for cid, e in sorted(man["clips"].items()):
        if a.only and a.only not in cid:
            continue
        out = os.path.join(C.MEASURE_DIR, cid + ".json")
        if (not a.force) and os.path.exists(out) and os.path.getmtime(out) >= os.path.getmtime(e["wav"]):
            continue
        todo.append(e)
    print(f"clips in manifest: {len(man['clips'])}; to measure now: {len(todo)}", flush=True)
    if todo:
        t0 = time.time()
        mms, sus = M.MMS(), M.Susrota()
        print(f"models loaded in {time.time() - t0:.1f} s (CPU)", flush=True)
        for e in todo:
            t1 = time.time()
            rec = measure_clip(e, slokas[e["slokaId"]], mms, sus)
            C.dump(rec, os.path.join(C.MEASURE_DIR, e["clipId"] + ".json"))
            f = flat(rec)
            print(f"  {e['clipId']:<62} {f['speechS']:>5.2f}s {f['syllPerS']:>4.2f}syl/s AER {f['aer']:.3f} "
                  f"WF {f['WF_kept']}c+{f['WF_weak']}w/{f['WF_n']} MC {f['MC_kept']}c+{f['MC_weak']}w/{f['MC_n']} MP {f['MP_kept']}c+{f['MP_weak']}w/{f['MP_n']} range {f['rangeSt_p5_p95']} st "
                  f"K3 {f['levelShareK3']} (null {f['levelNullK3']}) steady {f['steadyShare150ms']}  [{time.time() - t1:.1f}s]", flush=True)
    rows = []
    for cid in sorted(man["clips"]):
        p = os.path.join(C.MEASURE_DIR, cid + ".json")
        if os.path.exists(p):
            rows.append(flat(json.load(open(p, encoding="utf-8"))))
    C.dump(rows, os.path.join(C.MEASURE_DIR, "summary.json"))
    if rows:
        cols = list(rows[0].keys())
        with open(os.path.join(C.MEASURE_DIR, "summary.tsv"), "w", encoding="utf-8") as f:
            f.write("\t".join(cols) + "\n")
            for r in rows:
                f.write("\t".join("" if r[c] is None else str(r[c]) for c in cols) + "\n")
    print(f"summary rows: {len(rows)} -> {os.path.join(C.MEASURE_DIR, 'summary.tsv')}")


if __name__ == "__main__":
    main()
