"""
sv_03_controls.py -- what the tune-likeness numbers of report 22 read on signals whose answer is known.

The "tune" measurement (sv_metrics.tune_metrics) is only useful if it separates intoned audio from
spoken audio. This script builds three kinds of control and runs the SAME measurement on them:

  1. tone_3level     : a synthetic harmonic tone (no voice) that steps between three pitch levels, one
                       note per syllable, with a little vibrato and short glides -- "definitely a tune";
  2. tone_glide      : the same tone with a smooth wandering pitch of the same overall spread --
                       "definitely not notes";
  3. requant_<clip>  : a Sarvam clip from this stage, resynthesised with Praat overlap-add so that every
                       akshara sits on one of three levels (and requant1_<clip>: on ONE level = monotone).
                       This shows what the numbers read on a real synthetic voice, consonants and all,
                       when it IS intoned. It is a measuring-stick only, NOT a candidate: building the
                       tune layer is another stage's job, and the level pattern is an arbitrary test
                       pattern, not a chant.

No recording of a person is used anywhere. The level pattern is abstract data (semitone offsets per
metrical position), defined below.

Usage (after `source /Users/bodas/SlokaSteps/ml/env.sh`):
    python -I sv_03_controls.py
Writes OUT_ROOT/controls/*.wav and OUT_ROOT/controls/controls.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sv_common as C  # noqa: E402
import sv_metrics as M  # noqa: E402

SR = 24000
TEST_PATTERN_ST = [0, 0, 2, 0, 0, -2, 0, 0]   # arbitrary 3-level test pattern per 8-syllable pada (semitones)
SOURCE_CLIPS = ["shukla__v3-shubh__kn-IN-knda__p0.85__verse", "shukla__v3-shubh__hi-IN-deva__p0.85__verse",
                "shukla__v4f-ishita_hi_devotional__hi-IN-deva__p0.85__verse"]


def synth_tone(f0: np.ndarray, sr: int = SR, amp_env: np.ndarray | None = None) -> np.ndarray:
    phase = 2 * np.pi * np.cumsum(f0) / sr
    x = sum(np.sin(k * phase) / k for k in range(1, 9))
    if amp_env is not None:
        x = x * amp_env
    return (0.2 * x / np.max(np.abs(x))).astype(np.float32)


def tone_controls(sl: dict) -> dict:
    rng = np.random.default_rng(22)
    base = 130.0
    f0, env = [], []
    for a in sl["aks"]:
        dur = 0.36 if a["weight"] == "guru" else 0.18
        n = int(dur * SR)
        level = TEST_PATTERN_ST[a["idx"] % 8]
        t = np.arange(n) / SR
        f0.append(base * 2 ** ((level + 0.15 * np.sin(2 * np.pi * 5.5 * t)) / 12))
        e = np.ones(n)
        k = int(0.02 * SR)
        e[:k], e[-k:] = np.linspace(0.2, 1, k), np.linspace(1, 0.2, k)
        env.append(e)
    f0, env = np.concatenate(f0), np.concatenate(env)
    k = int(0.03 * SR)                       # 30 ms glides between notes
    f0s = np.convolve(f0, np.ones(k) / k, mode="same")
    out = {"tone_3level": synth_tone(f0s, SR, env)}
    # a wandering pitch with the same spread: low-pass filtered noise scaled to the same SD in semitones
    st = 12 * np.log2(f0s / base)
    w = rng.standard_normal(len(f0s))
    kk = int(0.25 * SR)
    w = np.convolve(w, np.hanning(kk) / np.hanning(kk).sum(), mode="same")
    w = (w - w.mean()) / w.std() * st.std()
    out["tone_glide"] = synth_tone(base * 2 ** (w / 12), SR, env)
    return out


def requantise(clip_id: str, sl: dict, levels: list[int]) -> np.ndarray | None:
    """Praat overlap-add resynthesis of a Sarvam clip with a stepped pitch contour: akshara k gets
    levels[k % len(levels)] semitones relative to the clip's own median F0."""
    import parselmouth
    from parselmouth.praat import call
    mpath = os.path.join(C.MEASURE_DIR, clip_id + ".json")
    if not os.path.exists(mpath):
        return None
    rec = json.load(open(mpath, encoding="utf-8"))
    starts = {r["ak"]: r["startS"] for r in rec["inherentVowel"]["rows"]}
    med = rec["tune"]["f0MedianHz"]
    snd = parselmouth.Sound(rec["wav"])
    dur = snd.get_total_duration()
    pc = rec["tune"]["pitchFloorCeil"]
    manip = call(snd, "To Manipulation", 0.01, pc["floorHz"], pc["ceilingHz"])
    tier = call("Create PitchTier", "steps", 0.0, dur)
    n = sl["nAksharas"]
    bounds = [max(0.0, starts[k] - 0.05) for k in range(n)] + [dur]
    for k in range(n):
        hz = med * 2 ** (levels[k % len(levels)] / 12)
        a, b = bounds[k] + 0.004, max(bounds[k] + 0.008, bounds[k + 1] - 0.004)
        call(tier, "Add point", a, hz)
        call(tier, "Add point", b, hz)
    call([tier, manip], "Replace pitch tier")
    res = call(manip, "Get resynthesis (overlap-add)")
    return res.values[0].astype(np.float32), int(res.sampling_frequency)


def main() -> None:
    import soundfile as sf
    sys.stdout.reconfigure(encoding="utf-8")
    C.ensure_dirs()
    slokas = C.load_slokas()
    sl = slokas["shuklambaradharam"]
    results = {}
    for name, x in tone_controls(sl).items():
        p = os.path.join(C.CONTROLS_DIR, name + ".wav")
        sf.write(p, x, SR, subtype="PCM_16")
        t, f0, _ = M.f0_track(p)
        results[name] = dict(M.tune_metrics(t, f0), wav=p, kind="synthetic tone, no voice")
    for cid in SOURCE_CLIPS:
        for tag, levels in (("requant3", TEST_PATTERN_ST), ("requant1", [0])):
            r = requantise(cid, sl, levels)
            if r is None:
                print("skip (not measured yet):", cid)
                continue
            x, sr = r
            p = os.path.join(C.CONTROLS_DIR, f"{tag}__{cid}.wav")
            sf.write(p, x, sr, subtype="PCM_16")
            t, f0, _ = M.f0_track(p)
            results[f"{tag}__{cid}"] = dict(M.tune_metrics(t, f0), wav=p, source=cid,
                                            kind="Sarvam clip, pitch replaced by a stepped test pattern (Praat overlap-add); measuring-stick only")
    C.dump({"testPatternSemitones": TEST_PATTERN_ST, "note": "arbitrary test pattern, not a chant", "results": results},
           os.path.join(C.CONTROLS_DIR, "controls.json"))
    cols = ("rangeSt_p5_p95", "sdSt", "levelShareK3", "levelNullK3", "levelExcessK3", "levelShareK5", "levelExcessK5",
            "steadyShare150ms", "medianAbsSlopeStPerS")
    print(f"{'control':<78}" + " ".join(f"{c[:12]:>12}" for c in cols))
    for k, v in results.items():
        print(f"{k:<78}" + " ".join(f"{v.get(c)!s:>12}" for c in cols))


if __name__ == "__main__":
    main()
