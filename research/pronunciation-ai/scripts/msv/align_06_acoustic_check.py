"""
align_06_acoustic_check.py -- MSV study, ALIGNMENT stage: an acoustic check of the two aligners that does
not use either model's output (2026-12-21).

Question: which aligner's akshara START times sit closer to real acoustic onsets in the recording, and does
either have a systematic lead/lag? Used to decide which aligner is the PRIMARY one (rule written down in
the report before any downstream statistic: the finer aligner, MMS, is primary unless this check shows it
is worse).

Method (all measured here, nothing assumed):
  * onset-strength envelope of the 16 kHz audio: log-mel (64 bands, 150-6000 Hz, 25 ms window, 5 ms hop),
    half-wave-rectified frame-to-frame increase averaged over bands, smoothed over 3 frames. The drone is
    steady so it contributes little; consonant releases and vowel onsets contribute much.
  * for every akshara start time t of an aligner, sample the envelope at t + d for d = -200 ... +200 ms
    in 5 ms steps; average over aksharas -> an "onset profile". A start-time list that sits on real onsets
    has a profile that peaks near d = 0; a bias shows as a peak at d != 0. Control: the same profile for
    start times shifted by a fixed +-0.37 s (not on any akshara boundary) and for uniformly random times
    inside the same breath groups.
  * for each start: distance to the nearest local maximum of the envelope that exceeds the 75th
    percentile of the envelope inside its breath group (peak list), median and percentiles, against the
    same statistic for random times (same count, same groups, seed 20261221).
  * landmark that is independent of both models: for the FIRST akshara of every breath group, the front
    end's pause boundaries (extEndS, the level crossing where voicing resumes) bracket the true voice onset
    from outside; report (start - extEndS) for each aligner.

Usage: python -I align_06_acoustic_check.py       (needs MSV_ROOT/align/fine.json)
Output: MSV_ROOT/align/qa_acoustic.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import align_common as AC  # noqa: E402

SEED = 20261221
HOP = 80                  # 5 ms at 16 kHz
FS = 16000


def envelope() -> np.ndarray:
    import librosa
    import soundfile as sf
    y, sr = sf.read(AC.WAV_16K, dtype="float32")
    assert sr == FS
    S = librosa.feature.melspectrogram(y=y, sr=FS, n_fft=512, win_length=400, hop_length=HOP, n_mels=64, fmin=150, fmax=6000, power=2.0, center=True)
    L = np.log(S + 1e-8)
    d = np.maximum(0.0, np.diff(L, axis=1, prepend=L[:, :1])).mean(axis=0)
    k = np.ones(3) / 3
    return np.convolve(d, k, mode="same")


def sample(env: np.ndarray, t: np.ndarray) -> np.ndarray:
    x = t * FS / HOP
    return np.interp(x, np.arange(len(env)), env)


def main() -> None:
    fine = json.load(open(os.path.join(AC.ALIGN_DIR, "fine.json"), encoding="utf-8"))["aksharas"]
    pauses = {p["i"]: p for p in AC.load_pauses()}
    env = envelope()
    rng = np.random.default_rng(SEED)
    offs = np.arange(-200, 201, 5) / 1000.0
    sets = {
        "A_own": [r["ctcStartS"] for r in fine if r["ctcStartKind"] == "own"],
        "A_split": [r["ctcStartS"] for r in fine if r["ctcStartKind"] == "split"],
        "B_mms": [r["mmsStartS"] for r in fine],
        "B_alt_shift5": [r["mmsAltStartS"] for r in fine],
    }
    out = {"seed": SEED, "envelope": "log-mel flux, 5 ms hop", "profiles": {}, "nearestPeakMs": {}, "firstAkshara": {}}
    base_levels = {}
    for name, ts in sets.items():
        ts = np.array(ts)
        prof = np.array([sample(env, ts + d).mean() for d in offs])
        base = np.mean([sample(env, ts + s).mean() for s in (-0.37, 0.37)])
        base_levels[name] = float(base)
        i = int(np.argmax(prof))
        out["profiles"][name] = {"n": int(len(ts)), "peakOffsetMs": int(round(offs[i] * 1000)), "peakValue": round(float(prof[i]), 4),
                                 "valueAtZero": round(float(prof[len(offs) // 2]), 4), "controlShifted037s": round(float(base), 4),
                                 "peakOverControl": round(float(prof[i] / base), 3), "zeroOverControl": round(float(prof[len(offs) // 2] / base), 3),
                                 "profile": [round(float(v), 4) for v in prof[::4]]}
    # random times inside groups
    gs = {}
    for r in fine:
        gs.setdefault(r["g"], (r["groupStartS"], r["groupEndS"]))
    # peaks per group
    def peaks_in(g0, g1):
        a, b = int(g0 * FS / HOP), int(g1 * FS / HOP)
        e = env[a:b]
        if len(e) < 5:
            return np.array([])
        thr = np.percentile(e, 75)
        idx = np.where((e[1:-1] > e[:-2]) & (e[1:-1] >= e[2:]) & (e[1:-1] > thr))[0] + 1
        return (idx + a) * HOP / FS
    group_peaks = {g: peaks_in(*se) for g, se in gs.items()}

    def nearest(ts, groups):
        d = []
        for t, g in zip(ts, groups):
            pk = group_peaks.get(g)
            if pk is None or not len(pk):
                continue
            d.append(np.min(np.abs(pk - t)) * 1000)
        return np.array(d)

    rec = {"A_own": [r for r in fine if r["ctcStartKind"] == "own"], "A_split": [r for r in fine if r["ctcStartKind"] == "split"], "B_mms": fine, "B_alt_shift5": fine}
    keyf = {"A_own": "ctcStartS", "A_split": "ctcStartS", "B_mms": "mmsStartS", "B_alt_shift5": "mmsAltStartS"}
    rand_all = {}
    for name, rs in rec.items():
        ts = np.array([r[keyf[name]] for r in rs])
        gg = [r["g"] for r in rs]
        d = nearest(ts, gg)
        rt = np.array([rng.uniform(gs[g][0], gs[g][1]) for g in gg])
        dr = nearest(rt, gg)
        rand_all[name] = dr
        out["nearestPeakMs"][name] = {"n": int(len(d)), "median": round(float(np.median(d)), 1), "p75": round(float(np.percentile(d, 75)), 1),
                                      "p90": round(float(np.percentile(d, 90)), 1), "within30ms": round(float((d <= 30).mean()), 3),
                                      "randomTimes": {"median": round(float(np.median(dr)), 1), "p75": round(float(np.percentile(dr, 75)), 1),
                                                      "p90": round(float(np.percentile(dr, 90)), 1), "within30ms": round(float((dr <= 30).mean()), 3)}}
    # first akshara of each breath group vs the front end's voice-resumes crossing
    for name, key in (("A_own", "ctcStartS"), ("B_mms", "mmsStartS")):
        d = []
        for r in fine:
            if not r["isGroupFirst"]:
                continue
            if name == "A_own" and r["ctcStartKind"] != "own":
                continue
            # pause before the group: groupStartS is the pause end (core); find the pause by its endS
            d.append((r[key] - r["groupStartS"]) * 1000)
        d = np.array(d)
        out["firstAkshara"][name] = {"n": int(len(d)), "startMinusPauseEnd_ms": {"median": round(float(np.median(d)), 1), "p10": round(float(np.percentile(d, 10)), 1),
                                                                              "p90": round(float(np.percentile(d, 90)), 1), "meanAbs": round(float(np.mean(np.abs(d))), 1)}}
    # does the lead of the MMS start over the flux peak depend on the first consonant class? (matters for comparing
    # durations of aksharas that begin with different sounds)
    def cls(r):
        syms = AC.cons_symbols(r["onset"])
        if not syms:
            return "vowel-initial"
        c = syms[0]
        if c in ("k", "c", "T", "t", "p"):
            return "voiceless-unaspirated-stop"
        if c in ("kh", "ch", "Th", "th", "ph"):
            return "voiceless-aspirated-stop"
        if c in ("g", "j", "D", "d", "b"):
            return "voiced-unaspirated-stop"
        if c in ("gh", "jh", "Dh", "dh", "bh"):
            return "voiced-aspirated-stop"
        if c in ("ng", "ny", "N", "n", "m"):
            return "nasal"
        if c in ("y", "r", "l", "v", "L"):
            return "semivowel-liquid"
        return "sibilant-h"
    byc = {}
    for r in fine:
        pass
    ref_by_ri = {}
    plan = json.load(open(os.path.join(AC.ALIGN_DIR, "recited_plan.json"), encoding="utf-8"))
    for G in plan["groups"]:
        for a in G["aksharas"]:
            ref_by_ri[a["ri"]] = a
    groups = {}
    for r in fine:
        groups.setdefault(cls(ref_by_ri[r["ri"]]), []).append(r["mmsStartS"])
    out["bProfileByFirstConsonantClass"] = {}
    for c, ts in sorted(groups.items()):
        ts = np.array(ts)
        prof = np.array([sample(env, ts + d).mean() for d in offs])
        base = np.mean([sample(env, ts + s_).mean() for s_ in (-0.37, 0.37)])
        i = int(np.argmax(prof))
        out["bProfileByFirstConsonantClass"][c] = {"n": int(len(ts)), "peakOffsetMs": int(round(offs[i] * 1000)), "peakOverControl": round(float(prof[i] / base), 3)}
    print(json.dumps(out["bProfileByFirstConsonantClass"], indent=1))
    AC.dump(out, os.path.join(AC.ALIGN_DIR, "qa_acoustic.json"))
    print(json.dumps({k: v for k, v in out.items() if k != "profiles"}, indent=1))
    for k, v in out["profiles"].items():
        print(k, {a: b for a, b in v.items() if a != "profile"})


if __name__ == "__main__":
    main()
