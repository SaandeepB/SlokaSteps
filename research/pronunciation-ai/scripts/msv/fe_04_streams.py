"""
fe_04_streams.py -- turn the stitched emission matrix into ONE continuous, time-stamped greedy
token stream and akshara stream, plus a plain-text rendering.

Inputs  (MSV_ROOT/asr): msv_emissions_lp257.f16.npy, msv_sa_mass.f16.npy, msv_vocab.json, msv_emissions_meta.json
Outputs (MSV_ROOT/asr):
  msv_token_stream.json     {"meta": {...}, "tokens": [ {i, piece, col, wordStart, startFrame, endFrame, peakFrame,
                             startS, endS, peakS, maxPosterior, meanPosterior, saMassAtPeak} ]}
  msv_akshara_stream.json   {"meta": {...}, "aksharas": [ {i, akshara, wordIndex, wordStart, tokenIdx:[first,last],
                             startFrame, endFrame, peakFrame, startS, endS, peakS, maxPosterior,
                             sharesTokenWithNeighbour, irregular} ]}
  msv_streams.json          {"meta", "tokens": [...], "aksharas": [...]}  -- the two streams above in one file
  msv_greedy_text_10s.txt   decoded text, one line per 10 s of audio:  "<startS>\t<text>"
  msv_stream_stats.json     counts and distributions printed below

Conventions: frames are 40 ms (640 samples at 16 kHz); frame j is nominally centred at j*0.04 s.
endFrame is EXCLUSIVE. startS = startFrame*0.04, endS = endFrame*0.04, peakS = peakFrame*0.04.
A greedy CTC "run" is where the model's argmax stays on one token; CTC output is spiky, so
endS-startS is NOT the acoustic duration of the token/akshara -- use the forced alignment of the
next stage for durations. For an akshara, maxPosterior is the SMALLEST maxPosterior among the
tokens that contribute a character to it (the weakest link).

Usage:  python fe_04_streams.py
"""
from __future__ import annotations

import json
import os

import numpy as np

import fe_common as C


def pct(x, qs=(1, 5, 10, 25, 50, 75, 90, 95, 99)) -> dict:
    return {f"p{q}": float(np.percentile(x, q)) for q in qs}


def main() -> None:
    A = C.ASR_DIR
    lp = np.load(os.path.join(A, "msv_emissions_lp257.f16.npy")).astype(np.float32)
    mass = np.load(os.path.join(A, "msv_sa_mass.f16.npy")).astype(np.float32)
    vocab = json.load(open(os.path.join(A, "msv_vocab.json"), encoding="utf-8"))["columns"]
    meta = json.load(open(os.path.join(A, "msv_emissions_meta.json"), encoding="utf-8"))
    ds = meta["frameStrideS"]
    T = lp.shape[0]

    tokens = C.tokens_from_lp(lp, vocab)
    for i, t in enumerate(tokens):
        t["i"] = i
        t["wordStart"] = t["piece"].startswith("▁")
        t["startS"] = round(t["startFrame"] * ds, 3)
        t["endS"] = round(t["endFrame"] * ds, 3)
        t["peakS"] = round(t["peakFrame"] * ds, 3)
        t["maxPosterior"] = round(t["maxPosterior"], 4)
        t["meanPosterior"] = round(t["meanPosterior"], 4)
        t["saMassAtPeak"] = round(float(mass[t["peakFrame"]]), 4)

    aks, st = C.aksharas_from_tokens(tokens)
    for i, a in enumerate(aks):
        a["i"] = i
        a["startS"] = round(a["startFrame"] * ds, 3)
        a["endS"] = round(a["endFrame"] * ds, 3)
        a["peakS"] = round(a["peakFrame"] * ds, 3)
        a["maxPosterior"] = round(a.pop("minTokenMaxPosterior"), 4)

    common_meta = {
        "source": "msv_emissions_lp257.f16.npy (greedy argmax + CTC collapse)",
        "frameStrideS": ds, "nFrames": int(T), "durationS": meta["durationS"],
        "frameTime": "frame j nominally centred at j*frameStrideS; endFrame exclusive; *S = *Frame * frameStrideS",
        "warning": "greedy CTC runs are spikes, not acoustic durations; ASR output, not a verified transcript",
    }
    key_order_t = ["i", "piece", "col", "wordStart", "startFrame", "endFrame", "peakFrame", "startS", "endS", "peakS",
                   "maxPosterior", "meanPosterior", "saMassAtPeak"]
    key_order_a = ["i", "akshara", "wordIndex", "wordStart", "tokenIdx", "startFrame", "endFrame", "peakFrame",
                   "startS", "endS", "peakS", "maxPosterior", "sharesTokenWithNeighbour", "irregular"]
    json.dump({"meta": {**common_meta, "nTokens": len(tokens),
                        "maxPosterior": "max over the run's frames of the posterior of this token (after restriction to blank+Sanskrit columns)"},
               "tokens": [{k: t[k] for k in key_order_t} for t in tokens]},
              open(os.path.join(A, "msv_token_stream.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    json.dump({"meta": {**common_meta, "nAksharas": len(aks),
                        "segmentation": "word-aware orthographic aksharas (regex of scripts/common_text.py applied inside each decoded word)",
                        "maxPosterior": "minimum of maxPosterior over the tokens contributing characters to the akshara",
                        "segmentationStats": st},
               "aksharas": [{k: a[k] for k in key_order_a} for a in aks]},
              open(os.path.join(A, "msv_akshara_stream.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    # both streams in ONE file as well (same content as the two files above)
    json.dump({"meta": {**common_meta, "nTokens": len(tokens), "nAksharas": len(aks),
                        "tokenMaxPosterior": "max over the run's frames of the posterior of this token",
                        "aksharaMaxPosterior": "minimum of maxPosterior over the tokens contributing characters to the akshara",
                        "aksharaSegmentation": "word-aware orthographic aksharas (regex of scripts/common_text.py inside each decoded word)"},
               "tokens": [{k: t[k] for k in key_order_t} for t in tokens],
               "aksharas": [{k: a[k] for k in key_order_a} for a in aks]},
              open(os.path.join(A, "msv_streams.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    # plain text, one line per 10 s (by token peak time)
    lines = []
    for s in range(0, int(np.ceil(meta["durationS"])), 10):
        seg = [t["piece"] for t in tokens if s <= t["peakS"] < s + 10]
        lines.append(f"{s}\t{C.pieces_to_text(seg)}")
    open(os.path.join(A, "msv_greedy_text_10s.txt"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    def text_between(t0: float, t1: float) -> str:
        return C.pieces_to_text([t["piece"] for t in tokens if t0 <= t["peakS"] < t1])

    ids = lp.argmax(1)
    mp = np.array([t["maxPosterior"] for t in tokens])
    run_len = np.array([t["endFrame"] - t["startFrame"] for t in tokens])
    am = np.array([a["maxPosterior"] for a in aks])
    frame_max = np.exp(lp.max(1).astype(np.float64))
    odd = {}
    for t in tokens:
        p = t["piece"].replace("▁", "")
        if p == "<unk>" or any(ch.isdigit() for ch in p) or any(ch in "॒॑ॐऽ॰" for ch in p):
            odd[t["piece"]] = odd.get(t["piece"], 0) + 1
    stats = {
        "nFrames": int(T), "blankFrameFraction": float((ids == 0).mean()),
        "nTokens": len(tokens), "nWordStartTokens": int(sum(t["wordStart"] for t in tokens)),
        "nAksharas": len(aks), "nWords": st["words"], "segmentationStats": st,
        "aksharasPerSecondOverall": len(aks) / meta["durationS"],
        "tokenMaxPosterior": {**pct(mp), "mean": float(mp.mean()),
                              "frac_below_0.5": float((mp < 0.5).mean()), "frac_below_0.7": float((mp < 0.7).mean()),
                              "frac_below_0.9": float((mp < 0.9).mean()), "frac_above_0.99": float((mp > 0.99).mean())},
        "aksharaMaxPosterior": {**pct(am), "mean": float(am.mean()),
                                "frac_below_0.5": float((am < 0.5).mean()), "frac_below_0.7": float((am < 0.7).mean()),
                                "frac_below_0.9": float((am < 0.9).mean())},
        "frameMaxPosteriorAllFrames": pct(frame_max),
        "tokenRunLengthFrames": {"hist_1_2_3_4_5plus": [int((run_len == k).sum()) for k in (1, 2, 3, 4)] + [int((run_len >= 5).sum())],
                                 "mean": float(run_len.mean())},
        "saMassAllFrames": {**pct(mass), "mean": float(mass.mean()), "frac_below_0.9": float((mass < 0.9).mean()),
                            "frac_below_0.5": float((mass < 0.5).mean())},
        "oddPieces_digits_unk_accents_om_avagraha": odd,
        "nIrregularAksharaUnits": int(sum(a["irregular"] for a in aks)),
        "first60sText": text_between(0, 60), "last60sText": text_between(meta["durationS"] - 60, meta["durationS"] + 1),
    }
    json.dump(stats, open(os.path.join(A, "msv_stream_stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(stats, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
