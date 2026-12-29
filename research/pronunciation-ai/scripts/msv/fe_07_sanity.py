"""
fe_07_sanity.py -- honesty checks on the decode: how well does the Su-srota CTC model cope with
this recording, and WHERE does it fail? No reference text is used, so nothing here is an error
rate; these are internal-consistency measurements.

Inputs  (MSV_ROOT/asr): msv_emissions_lp257.f16.npy, msv_sa_mass.f16.npy, msv_token_stream.json,
                        msv_akshara_stream.json, msv_pauses.json, msv_emissions_meta.json
Output  (MSV_ROOT/asr): msv_sanity.json  (+ everything printed)

Measurements
  * blank-frame fraction: all frames, and only frames outside the acoustic breath/long pauses
  * per-token / per-akshara max-posterior distribution (also per 5-minute block)
  * breath groups (voice between two breath/long pauses, tokens assigned at pause midpoints):
    duration, decoded aksharas, aksharas per second, mean token max posterior, longest greedy-blank
    run inside the group
  * A "decode-failure suspects" = breath groups (>= 1 s long) with zero aksharas decoded, or
    aksharas/second < 0.5 x the median rate, or mean token max posterior < 0.75
  * B "decoder silent while voice present" = breath groups containing a greedy-blank run >= 1.5 s
    (a held syllable OR undecoded speech -- not separable without the reference text / a listener)
  * blank runs >= 1 s that contain no acoustic pause; akshara-count regularity of normal-length groups
  * low-confidence stretches: 5 s sliding windows (1 s step) whose mean token max posterior < 0.75
  * frames where the full 5633-way softmax put < 50 % of its mass on blank+Sanskrit columns
  * doubled dependent vowel signs / repeated identical tokens in the greedy text (a re-triggered
    vowel -- candidate artefact of sustained or ornamented vowels; inference, not verified)
  * first / last 60 s of decoded text

Usage:  python fe_07_sanity.py
"""
from __future__ import annotations

import json
import os
import re

import numpy as np

import fe_common as C


def runs_of(mask: np.ndarray) -> list[tuple[int, int]]:
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0].tolist(), np.where(d == -1)[0].tolist()))


def main() -> None:
    A = C.ASR_DIR
    lp = np.load(os.path.join(A, "msv_emissions_lp257.f16.npy")).astype(np.float32)
    mass = np.load(os.path.join(A, "msv_sa_mass.f16.npy")).astype(np.float32)
    meta = json.load(open(os.path.join(A, "msv_emissions_meta.json"), encoding="utf-8"))
    toks = json.load(open(os.path.join(A, "msv_token_stream.json"), encoding="utf-8"))["tokens"]
    aks = json.load(open(os.path.join(A, "msv_akshara_stream.json"), encoding="utf-8"))["aksharas"]
    P = json.load(open(os.path.join(A, "msv_pauses.json"), encoding="utf-8"))
    ds, dur = meta["frameStrideS"], meta["durationS"]
    ids = lp.argmax(1)
    T = len(ids)
    ft = np.arange(T) * ds
    major = [p for p in P["pauses"] if p["class"] in ("breath", "long")]
    in_pause = np.zeros(T, dtype=bool)
    for p in major:
        in_pause[(ft >= p["startS"]) & (ft <= p["endS"])] = True
    tp = np.array([t["peakS"] for t in toks])
    tpost = np.array([t["maxPosterior"] for t in toks])
    ap = np.array([a["peakS"] for a in aks])
    apost = np.array([a["maxPosterior"] for a in aks])

    out: dict = {
        "blankFrameFraction_allFrames": float((ids == 0).mean()),
        "blankFrameFraction_outsideBreathLongPauses": float((ids[~in_pause] == 0).mean()),
        "fractionOfFramesInsideBreathLongPauses": float(in_pause.mean()),
        "nTokens": len(toks), "nAksharas": len(aks),
        "aksharasPerSecond_overall": len(aks) / dur,
        "aksharasPerSecond_voicedTimeOnly": len(aks) / (dur - sum(p["durationS"] for p in major)),
        "tokenMaxPosterior": {"mean": float(tpost.mean()), **{f"p{q}": float(np.percentile(tpost, q)) for q in (1, 5, 10, 25, 50, 75, 90)},
                              "fracBelow0.5": float((tpost < 0.5).mean()), "fracBelow0.7": float((tpost < 0.7).mean()), "fracBelow0.9": float((tpost < 0.9).mean())},
        "aksharaMaxPosterior": {"mean": float(apost.mean()), **{f"p{q}": float(np.percentile(apost, q)) for q in (1, 5, 10, 25, 50, 75, 90)},
                                "fracBelow0.5": float((apost < 0.5).mean()), "fracBelow0.7": float((apost < 0.7).mean()), "fracBelow0.9": float((apost < 0.9).mean())},
    }

    # per 5-minute block
    blocks = {}
    for b in range(0, int(dur // 300) + 1):
        t0, t1 = b * 300.0, min(dur, (b + 1) * 300.0)
        if t1 - t0 < 1:
            continue
        m = (tp >= t0) & (tp < t1)
        fm = (ft >= t0) & (ft < t1)
        blocks[f"{b * 5}-{b * 5 + 5}min"] = {
            "aksharasPerSecond": round(float(((ap >= t0) & (ap < t1)).sum() / (t1 - t0)), 3),
            "meanTokenMaxPosterior": round(float(tpost[m].mean()), 4), "fracTokensBelow0.7": round(float((tpost[m] < 0.7).mean()), 4),
            "blankFrameFraction": round(float((ids[fm] == 0).mean()), 4), "meanSaMass": round(float(mass[fm].mean()), 4)}
    out["fiveMinuteBlocks"] = blocks

    # breath groups
    groups = []
    prev_mid, prev_end = 0.0, 0.0
    bounds = [(0.5 * (p["startS"] + p["endS"]), p["startS"], p["endS"]) for p in major] + [(dur, dur, dur)]
    for mid, ps, pe in bounds:
        if ps - prev_end > 0.05:
            m = (tp >= prev_mid) & (tp < mid)
            f0, f1 = int(np.ceil(prev_end / ds)), int(np.floor(ps / ds)) + 1
            br = [(b - a) * ds for a, b in runs_of(ids[f0:f1] == 0)]
            groups.append({"startS": round(prev_end, 2), "endS": round(ps, 2), "durationS": round(ps - prev_end, 2),
                           "nAksharas": int(((ap >= prev_mid) & (ap < mid)).sum()), "nTokens": int(m.sum()),
                           "meanTokenMaxPosterior": (round(float(tpost[m].mean()), 3) if m.any() else None),
                           "longestBlankRunS": round(max(br) if br else 0.0, 2),
                           "text": C.pieces_to_text([t["piece"] for t, k in zip(toks, m) if k])})
        prev_mid, prev_end = mid, pe
    for g in groups:
        g["aksharasPerSecond"] = round(g["nAksharas"] / g["durationS"], 2)
    rates = np.array([g["aksharasPerSecond"] for g in groups if g["durationS"] >= 1.0])
    med_rate = float(np.median(rates))
    out["breathGroups"] = {"n": len(groups), "medianDurationS": float(np.median([g["durationS"] for g in groups])),
                           "medianAksharasPerSecond": med_rate,
                           "aksharasPerSecond_p5_p25_p75_p95": [float(v) for v in np.percentile(rates, [5, 25, 75, 95])]}
    # A. decode-failure suspects (little or nothing decoded, or low confidence)
    # B. the decoder is silent (greedy blank) for >= 1.5 s although the voice is present. This is EITHER a held /
    #    slowly sung syllable (not an error) OR undecoded speech; the two cannot be told apart without the
    #    reference text or a listener, so B is reported separately and is not counted as failure by itself.
    susp_a, susp_b = [], []
    keys = ("startS", "endS", "durationS", "nAksharas", "aksharasPerSecond", "meanTokenMaxPosterior", "longestBlankRunS")
    for g in groups:
        if g["durationS"] < 1.0:
            continue
        why = []
        if g["nAksharas"] == 0:
            why.append("nothing decoded")
        elif g["aksharasPerSecond"] < 0.5 * med_rate:
            why.append(f"rate {g['aksharasPerSecond']}/s < half the median {med_rate:.2f}/s")
        if g["meanTokenMaxPosterior"] is not None and g["meanTokenMaxPosterior"] < 0.75:
            why.append(f"mean token posterior {g['meanTokenMaxPosterior']}")
        if why:
            susp_a.append({**{k: g[k] for k in keys}, "why": why, "decoded": g["text"]})
        if g["longestBlankRunS"] >= 1.5:
            susp_b.append({**{k: g[k] for k in keys}, "alsoInA": bool(why), "decoded": g["text"]})
    voiced_total = sum(g["durationS"] for g in groups)

    def summ(lst: list) -> dict:
        tot = sum(x["durationS"] for x in lst)
        return {"n": len(lst), "totalS": round(tot, 1), "shareOfVoicedTime": round(tot / voiced_total, 4), "list": lst}

    union = {(x["startS"], x["endS"]): x["durationS"] for x in susp_a + susp_b}
    out["voicedTotalS"] = round(voiced_total, 1)
    out["decodeFailureSuspects_A"] = summ(susp_a)
    out["decoderSilentWhileVoicePresent_B"] = summ(susp_b)
    out["unionAorB"] = {"n": len(union), "totalS": round(sum(union.values()), 1), "shareOfVoicedTime": round(sum(union.values()) / voiced_total, 4)}
    # blank runs >= 1.0 s lying entirely in voiced audio (finer than the per-group view)
    brs = []
    for a_, b_ in runs_of(ids == 0):
        if (b_ - a_) * ds >= 1.0 and not in_pause[a_:b_].any():
            brs.append({"startS": round(a_ * ds, 2), "endS": round(b_ * ds, 2), "durationS": round((b_ - a_) * ds, 2)})
    out["blankRunsAtLeast1sWithNoPauseInside"] = {"n": len(brs), "totalS": round(sum(x["durationS"] for x in brs), 1), "list": brs}
    # line-length regularity as a text-free proxy (see notes for the assumption behind it)
    reg = [g["nAksharas"] for g in groups if 3.3 <= g["durationS"] <= 5.2]
    out["regularGroups_3.3to5.2s"] = {"n": len(reg), "share16": round(float(np.mean(np.array(reg) == 16)), 4),
                                      "share15": round(float(np.mean(np.array(reg) == 15)), 4), "share17": round(float(np.mean(np.array(reg) == 17)), 4),
                                      "shareBelow15": round(float(np.mean(np.array(reg) < 15)), 4), "shareAbove17": round(float(np.mean(np.array(reg) > 17)), 4)}

    # low-confidence 5 s windows
    low = []
    for s in np.arange(0.0, dur - 5.0, 1.0):
        m = (tp >= s) & (tp < s + 5.0)
        if m.sum() >= 5 and tpost[m].mean() < 0.75:
            low.append((float(s), float(s + 5.0)))
    merged = []
    for s, e in low:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = e
        else:
            merged.append([s, e])
    out["lowConfidenceStretches_mean5sTokenPosteriorBelow0.75"] = {
        "n": len(merged), "totalS": float(sum(e - s for s, e in merged)),
        "ranges": [{"startS": s, "endS": e, "meanTokenMaxPosterior": round(float(tpost[(tp >= s) & (tp < e)].mean()), 3),
                    "decoded": C.pieces_to_text([t["piece"] for t in toks if s <= t["peakS"] < e])} for s, e in merged]}

    # low Sanskrit-mass frames
    lm = runs_of(mass < 0.5)
    out["framesWithSanskritMassBelow0.5"] = {"nFrames": int((mass < 0.5).sum()), "fraction": float((mass < 0.5).mean()), "nRuns": len(lm),
                                             "longestRunS": float(max([(b - a) * ds for a, b in lm], default=0.0)),
                                             "runsAtLeast0.2s": [{"startS": round(a * ds, 2), "endS": round(b * ds, 2)} for a, b in lm if (b - a) * ds >= 0.2]}

    # doubled vowel signs / repeated tokens
    full = C.pieces_to_text([t["piece"] for t in toks])
    dbl = re.findall("([ा-ौंः])\\1", full)
    rep = sum(1 for a, b in zip(toks, toks[1:]) if a["col"] == b["col"])
    out["greedyTextArtefacts"] = {"doubledDependentSigns": len(dbl), "byCharacter": {c: dbl.count(c) for c in sorted(set(dbl))},
                                  "consecutiveIdenticalTokens": int(rep), "totalCharacters": len(full.replace(" ", ""))}

    out["first60sText"] = C.pieces_to_text([t["piece"] for t in toks if t["peakS"] < 60.0])
    out["last60sText"] = C.pieces_to_text([t["piece"] for t in toks if t["peakS"] >= dur - 60.0])
    json.dump(out, open(os.path.join(A, "msv_sanity.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
