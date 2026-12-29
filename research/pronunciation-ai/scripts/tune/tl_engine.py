"""
tl_engine.py -- THE TUNE LAYER: speech WAV + Devanagari text + tune spec -> chant-like WAV + JSON log.

What it does (re-runnable, every parameter on the command line and written to the log):
  1. aligns the speech to the expected aksharas (tl_align.py: MMS_FA + acoustic nucleus search),
  2. reads per-akshara targets from the tune spec and the scansion (tl_spec.py): a note in cents
     relative to a tonic and a slot length in matras, plus pauses,
  3. builds ONE time map (how much every millisecond of the source is stretched) and ONE target
     pitch contour (a flat note per akshara, short glides that end at the next vowel onset),
  4. resynthesises with either
        psola : Praat overlap-add through parselmouth (Manipulation: pitch tier + duration tier), or
        world : the WORLD vocoder (pyworld from the private venv ml/tune/layer/.venv),
  5. optionally mixes a very quiet drone made by additive synthesis in this script (never a sample),
  6. writes a mono WAV at the source sample rate and a JSON log of everything it did.

Rhythm model. The beat of an akshara is its VOWEL ONSET. A slot runs from one vowel onset to the next,
so it holds the vowel nucleus and the consonants up to the next vowel. Consonants keep (about) their
spoken length; the vowel nucleus takes up the rest of the slot, stretched mostly in its middle
(Tukey-shaped weighting, so the transitions into and out of the vowel stay at natural speed).
A SHORT vowel in a syllable that is heavy only by position / anusvara / visarga is not allowed to grow
past `--closed-short-max-matras`; the voiced consonants and the silent closures after it are lengthened
instead (up to `--cons-stretch-max`), and only if that is still not enough does the vowel take the rest.
Voiceless frication and bursts are never stretched.

Two things found while building this, both now handled:
  * Praat's overlap-add fills VOICELESS stretches with randomly placed grains, so two runs differed and
    single bursts sometimes overshot full scale. The Praat random generator is therefore seeded
    (`--praat-seed`), and `restore_unvoiced` (on by default) copies every voiceless stretch whose length
    is unchanged straight from the source over the resynthesis (4 ms cross-fades), for both back ends.
  * The WORLD output has a higher peak-to-RMS ratio than the PSOLA output, so every result is brought
    to one active RMS (`--target-active-rms`) instead of being peak-normalised; otherwise the two back
    ends would differ in loudness and could not be compared fairly by ear.

Honest limits. This is prosody modification of a synthetic SPEAKING voice, not a singer. Flat notes and
stretched vowels are audible as processing. Whether the result is musically acceptable can only be
judged by ear; this script cannot hear. Nothing here is "the" way to chant a verse.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I tl_engine.py --wav <speech.wav> --sloka shuklambaradharam --spec three-note --out <out.wav>
  python -I tl_engine.py --wav <speech.wav> --text "<devanagari verse with dandas>" --spec level --backend world --out <out.wav>
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_align as A  # noqa: E402
import tl_common as C  # noqa: E402
import tl_spec as S  # noqa: E402

GRID = 0.001  # s, resolution of the time map

DEFAULTS = dict(
    backend="psola",
    tonic_hz=None,            # None = median F0 of the clip's nuclei
    matra_s=None,             # None = the spec's matraSeconds
    guru_ratio=None,          # None = the spec's guruMatras
    cons_scale=1.0,           # stretch of consonant intervals
    cons_stretch_max=2.0,     # ceiling when a consonant interval must absorb time of a closed short vowel
    closed_short_max_matras=1.4,
    max_nucleus_stretch=40.0,  # ceiling of (nucleus out / nucleus in); effectively off by default
    min_nucleus_stretch=0.8,
    tukey_alpha=0.5,          # share of the nucleus (both ends together) kept near natural speed
    glide_ms=None,            # None = the spec's glideMs
    pitch_strength=1.0,       # 1 = flat notes; <1 keeps that share of the natural contour
    level_boost_max_db=6.0,   # weak nuclei (pada-final vowels) are raised by at most this much; 0 = off
    level_boost_margin_db=5.0,
    unplanned_pause_max_s=0.08,
    lead_s=0.10, tail_s=0.30,
    clean_pulses=False,       # psola: drop glottal pulses where this script's own voicing track says unvoiced
    restore_unvoiced=True,    # copy unstretched voiceless stretches verbatim from the source over the resynthesis
    praat_seed=5489,          # Praat's overlap-add uses random grains in voiceless parts; seeded for repeatability
    target_active_rms=0.16,   # every output is brought to this active RMS (None = leave the level alone)
    drone_db=None,            # None = no drone; else level of the drone relative to the voice RMS (e.g. -26)
    peak_norm=0.97,           # hard ceiling, applied only when the result would still exceed it
    time_mode="spec",         # spec = durations from the tune spec; natural = no time change at all;
                              # fixed = every nucleus stretched by fixed_nucleus_stretch (limit tests)
    fixed_nucleus_stretch=None,
)


# ---------------------------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------------------------

def _tukey(u: np.ndarray, alpha: float) -> np.ndarray:
    w = np.ones_like(u)
    if alpha <= 0:
        return w
    a = alpha / 2.0
    lo, hi = u < a, u > 1 - a
    w[lo] = 0.5 - 0.5 * np.cos(np.pi * u[lo] / a)
    w[hi] = 0.5 - 0.5 * np.cos(np.pi * (1 - u[hi]) / a)
    return w


def build_plan(sloka: dict, ali: dict, tg: list[dict], st: dict, dur: float, matra_s: float) -> dict:
    """Time map + per-akshara bookkeeping. All source times in seconds of the base clip."""
    per = ali["aksharas"]
    tr = ali["tracks"]
    n = len(per)
    ncell = int(np.ceil(dur / GRID))
    fac = np.ones(ncell)
    cell_t = (np.arange(ncell) + 0.5) * GRID

    def cells(t0, t1):
        return slice(int(round(t0 / GRID)), max(int(round(t0 / GRID)), int(round(t1 / GRID))))

    def set_uniform(t0, t1, out_dur):
        sl = cells(t0, t1)
        src = (sl.stop - sl.start) * GRID
        if src <= 0:
            return 0.0
        fac[sl] = max(out_dur, 0.0) / src
        return src

    # where speech starts and ends
    full = tr["full_db"]
    floor = np.percentile(full, 95) - 35.0
    loud = np.where(full > floor)[0]
    speech_start = max(0.0, tr["t"][loud[0]] - 0.01) if loud.size else 0.0
    speech_end = min(dur, tr["t"][loud[-1]] + 0.02) if loud.size else dur

    # cells of a consonant interval that may be lengthened: voiced (nasals, l, r, v, y) or silent (closures)
    fi = np.clip((cell_t / A.FRAME_S).astype(int), 0, len(full) - 1)
    stretchable = (tr["f0"][fi] > 0) | (full[fi] < floor)

    valid = [k for k in range(n) if per[k]["n0"] is not None]
    if not valid:
        raise SystemExit("[engine] no vowel nucleus was found in the clip")
    first, last = valid[0], valid[-1]
    book = [dict(k=k, text=per[k]["text"], weight=sloka["aks"][k]["weight"], vowelLength=sloka["aks"][k]["vowelLength"],
                 targetCents=tg[k]["cents"], matras=tg[k]["matras"], slotS=tg[k]["slotS"], boundary=tg[k]["boundary"],
                 plannedPauseS=tg[k]["pauseAfterS"], srcN0=per[k]["n0"], srcN1=per[k]["n1"],
                 alignPass=per[k]["pass"]) for k in range(n)]
    inserts = []   # (source time, seconds of silence to insert)

    mode = st.get("time_mode", "spec")
    # leading silence and the first consonant
    if mode == "spec":
        set_uniform(0.0, speech_start, min(speech_start, st["lead_s"]))
        set_uniform(speech_start, per[first]["n0"], (per[first]["n0"] - speech_start) * st["cons_scale"])

    for vi, k in enumerate(valid):
        a, b = per[k], book[k]
        n0, n1 = a["n0"], a["n1"]
        v = n1 - n0
        nxt = valid[vi + 1] if vi + 1 < len(valid) else None
        end = per[nxt]["n0"] if nxt is not None else speech_end
        end = max(end, n1)
        # slot = this akshara's + any following aksharas that have no nucleus of their own
        skipped = range(k + 1, nxt if nxt is not None else n)
        slot = b["slotS"] + sum(book[j]["slotS"] for j in skipped)
        planned_pause = max([b["plannedPauseS"]] + [book[j]["plannedPauseS"] for j in skipped])
        for j in skipped:
            book[j]["note"] = "no nucleus found; its slot was given to the previous akshara"
        pause = a.get("pauseAfter")
        if nxt is not None and skipped:
            pause = pause or next((per[j].get("pauseAfter") for j in skipped if per[j].get("pauseAfter")), None)
        if pause is not None:
            p0, p1 = max(pause[0], n1), min(pause[1], end)
            if p1 - p0 < 0.02:
                pause = None
        if nxt is None:
            in_slot = (n1, end)            # final coda
            after = None
            pause_src = (end, dur)
            pause_out = st["tail_s"]
        elif pause is not None:
            in_slot, pause_src, after = (n1, p0), (p0, p1), (p1, end)
            pause_out = planned_pause if planned_pause > 0 else min(p1 - p0, st["unplanned_pause_max_s"])
        elif planned_pause > 0:
            s = float(np.clip(per[nxt]["mmsOnset"], n1 + 0.005, end - 0.005)) if end - n1 > 0.012 else n1
            in_slot, pause_src, after = (n1, s), None, (s, end)
            inserts.append((s, planned_pause))
            pause_out = planned_pause
        else:
            in_slot, pause_src, after, pause_out = (n1, end), None, None, 0.0
        c_in = in_slot[1] - in_slot[0]
        cons_out = c_in * st["cons_scale"]
        nuc_out = slot - cons_out
        closed_short = (b["vowelLength"] == "short" and b["weight"] == "guru" and not b["boundary"])
        over_cap = 0.0
        cons_add = 0.0
        sl_c = cells(in_slot[0], in_slot[1])
        n_str = int(stretchable[sl_c].sum())
        if closed_short:
            cap = st["closed_short_max_matras"] * matra_s
            if nuc_out > cap:
                cons_add = min(nuc_out - cap, n_str * GRID * st["cons_scale"] * (st["cons_stretch_max"] - 1.0))
                cons_out += cons_add
                nuc_out = slot - cons_out
                over_cap = max(0.0, nuc_out - cap)
        nuc_out = float(np.clip(nuc_out, v * st["min_nucleus_stretch"], v * st["max_nucleus_stretch"]))
        if mode != "spec":
            # limit tests: no rhythm model at all, consonants and pauses untouched
            nuc_out = v * (float(st["fixed_nucleus_stretch"]) if mode == "fixed" else 1.0)
            cons_out, after, over_cap, cons_add = c_in, None, 0.0, 0.0
            pause_out = (pause_src[1] - pause_src[0]) if pause_src is not None else 0.0
            if pause_src is None and inserts and inserts[-1][0] == in_slot[1]:
                inserts.pop()
            slot = nuc_out + cons_out
        # write factors
        sl = cells(n0, n1)
        vv = (sl.stop - sl.start) * GRID
        if nuc_out >= vv and vv > 0:
            u = (cell_t[sl] - n0) / max(v, 1e-6)
            w = _tukey(np.clip(u, 0, 1), st["tukey_alpha"])
            amp = (nuc_out - vv) / max(w.sum() * GRID, 1e-9)
            fac[sl] = 1.0 + amp * w
        elif vv > 0:
            fac[sl] = nuc_out / vv
        set_uniform(in_slot[0], in_slot[1], cons_out - cons_add)
        if cons_add > 0 and n_str > 0:
            idx = np.arange(sl_c.start, sl_c.stop)[stretchable[sl_c]]
            fac[idx] *= 1.0 + cons_add / (n_str * GRID * st["cons_scale"])
        if pause_src is not None:
            set_uniform(pause_src[0], pause_src[1], pause_out)
        if after is not None:
            set_uniform(after[0], after[1], (after[1] - after[0]) * st["cons_scale"])
        b.update(slotUsedS=slot, srcNucleusS=v, outNucleusS=nuc_out, nucleusStretch=nuc_out / v if v > 0 else None,
                 peakFactor=float(fac[sl].max()) if vv > 0 else None,
                 srcConsInSlotS=c_in, outConsInSlotS=cons_out, consStretch=(cons_out / c_in) if c_in > 1e-6 else None,
                 consAddedS=cons_add, consStretchableS=n_str * GRID,
                 slotErrorS=(nuc_out + cons_out) - slot, closedShort=bool(closed_short), shortVowelOverCapS=over_cap,
                 pauseSrcS=(pause_src[1] - pause_src[0]) if pause_src else 0.0, pauseOutS=pause_out,
                 pauseInserted=bool(pause_src is None and pause_out > 0))

    T = np.concatenate([[0.0], np.cumsum(fac * GRID)])          # output time at source grid points
    src_grid = np.arange(ncell + 1) * GRID

    def to_out(t):
        return np.interp(t, src_grid, T)

    def to_src(Tq):
        return np.interp(Tq, T, src_grid)

    for b in book:
        if b["srcN0"] is not None:
            b["outN0"], b["outN1"] = float(to_out(b["srcN0"])), float(to_out(b["srcN1"]))
    return {"fac": fac, "T": T, "src_grid": src_grid, "to_out": to_out, "to_src": to_src, "book": book,
            "inserts": inserts, "valid": valid, "outDur": float(T[-1]), "speechStart": speech_start, "speechEnd": speech_end}


def target_contour(plan: dict, glide_s: float, step: float = 0.004):
    """Target cents on an output-time grid: flat per akshara, cosine glide ending at the next vowel onset."""
    book = [plan["book"][k] for k in plan["valid"]]
    N0 = np.array([b["outN0"] for b in book])
    N1 = np.array([b["outN1"] for b in book])
    note = np.array([b["targetCents"] for b in book])
    Tq = np.arange(0.0, plan["outDur"] + step, step)
    idx = np.clip(np.searchsorted(N0, Tq, side="right") - 1, 0, len(book) - 1)
    c = note[idx].astype(float)
    for i in range(len(book) - 1):
        if note[i + 1] == note[i]:
            continue
        g1 = N0[i + 1]
        g0 = max(g1 - glide_s, 0.5 * (N0[i] + N1[i]))
        if g1 - g0 < 0.01:
            continue
        m = (Tq >= g0) & (Tq < g1)
        fr = (Tq[m] - g0) / (g1 - g0)
        c[m] = note[i] + (note[i + 1] - note[i]) * (0.5 - 0.5 * np.cos(np.pi * fr))
    return Tq, c


# ---------------------------------------------------------------------------------------------
# backends
# ---------------------------------------------------------------------------------------------

def render_psola(x, sr, plan, Tq, hz, pitch_range, voiced_track, clean_pulses: bool, seed=5489) -> tuple[np.ndarray, dict]:
    import parselmouth
    from parselmouth.praat import call

    from parselmouth.praat import run as praat_run

    dur = len(x) / sr
    if seed is not None:
        praat_run(f"random_initializeWithSeedUnsafelyButPredictably({int(seed)})")
    snd = parselmouth.Sound(x, sampling_frequency=sr)
    manip = call(snd, "To Manipulation", 0.005, pitch_range[0], pitch_range[1])
    info = {"praat": parselmouth.PRAAT_VERSION, "method": "Manipulation: Get resynthesis (overlap-add)", "seed": seed}
    if clean_pulses:
        pp = call(manip, "Extract pulses")
        n_before = int(call(pp, "Get number of points"))
        t, vo = voiced_track
        # unvoiced runs of this script's own (energy-gated) voicing track
        runs, start = [], None
        for i, v in enumerate(vo):
            if not v and start is None:
                start = i
            if v and start is not None:
                runs.append((start, i))
                start = None
        if start is not None:
            runs.append((start, len(vo)))
        for i0, i1 in runs:
            if (i1 - i0) * A.FRAME_S >= 0.02:
                call(pp, "Remove points between", float(t[i0] - A.FRAME_S / 2 + 0.004), float(t[i1 - 1] + A.FRAME_S / 2 - 0.004))
        n_after = int(call(pp, "Get number of points"))
        call([manip, pp], "Replace pulses")
        info["pulses"] = {"before": n_before, "afterCleaning": n_after}
    pt = call("Create PitchTier", "target", 0.0, dur)
    ts = plan["to_src"](Tq)
    keep = np.concatenate([[True], np.diff(ts) > 1e-6])
    for t_, h_ in zip(ts[keep], hz[keep]):
        call(pt, "Add point", float(t_), float(h_))
    call([manip, pt], "Replace pitch tier")
    dt = call("Create DurationTier", "stretch", 0.0, dur)
    fac = plan["fac"]
    cell_t = (np.arange(len(fac)) + 0.5) * GRID
    # only the points where the factor changes (plus both neighbours) are needed for exact linear interpolation
    ch = np.ones(len(fac), dtype=bool)
    ch[1:-1] = (np.abs(np.diff(fac[:-1])) > 1e-9) | (np.abs(np.diff(fac[1:])) > 1e-9)
    for t_, f_ in zip(cell_t[ch], fac[ch]):
        call(dt, "Add point", float(t_), float(f_))
    call([manip, dt], "Replace duration tier")
    out = call(manip, "Get resynthesis (overlap-add)")
    info["pitchTierPoints"] = int(keep.sum())
    info["durationTierPoints"] = int(ch.sum())
    return np.asarray(out.values[0], dtype=np.float64), info


def _pyworld():
    site = os.path.join(C.PRIVATE_VENV, "lib", f"python{sys.version_info.major}.{sys.version_info.minor}", "site-packages")
    if site not in sys.path:
        sys.path.append(site)   # appended LAST: numpy etc. still come from the shared venv
    import pyworld

    return pyworld


def render_world(x, sr, plan, Tq, hz, pitch_range, f0_track) -> tuple[np.ndarray, dict]:
    pw = _pyworld()
    fp_ms = 5.0
    xx = np.ascontiguousarray(x, dtype=np.float64)
    nfr = int(len(xx) / sr / (fp_ms / 1000.0)) + 1
    tw = np.arange(nfr) * fp_ms / 1000.0
    t, f0p = f0_track
    f0 = np.interp(tw, t, f0p)
    vo = np.interp(tw, t, (f0p > 0).astype(float)) > 0.5
    f0 = np.where(vo, f0, 0.0)
    f0 = pw.stonemask(xx, np.ascontiguousarray(f0), tw, sr)
    f0 = np.where(vo & (f0 >= pitch_range[0] * 0.8), f0, 0.0)
    fft_size = pw.get_cheaptrick_fft_size(sr, pitch_range[0])
    sp = pw.cheaptrick(xx, f0, tw, sr, f0_floor=pitch_range[0], fft_size=fft_size)
    ap = pw.d4c(xx, f0, tw, sr, fft_size=fft_size)
    To = np.arange(0.0, plan["outDur"], fp_ms / 1000.0)
    ts = plan["to_src"](To)
    pos = np.clip(ts / (fp_ms / 1000.0), 0, nfr - 1.001)
    i0 = np.floor(pos).astype(int)
    fr = (pos - i0)[:, None]
    lsp = np.log(sp)
    sp_o = np.exp((1 - fr) * lsp[i0] + fr * lsp[i0 + 1])
    ap_o = np.clip((1 - fr) * ap[i0] + fr * ap[i0 + 1], 0.0, 1.0)
    near = np.where(fr[:, 0] < 0.5, i0, i0 + 1)
    v_o = f0[near] > 0
    f0_o = np.where(v_o, np.interp(To, Tq, hz), 0.0)
    y = pw.synthesize(np.ascontiguousarray(f0_o), np.ascontiguousarray(sp_o), np.ascontiguousarray(ap_o), sr, fp_ms)
    return np.asarray(y, dtype=np.float64), {"pyworld": getattr(pw, "__version__", "0.3.x"), "framePeriodMs": fp_ms,
                                             "fftSize": int(fft_size), "analysis": "Praat AC F0 (energy-gated) + StoneMask, CheapTrick, D4C",
                                             "framesIn": int(nfr), "framesOut": int(len(To))}


# ---------------------------------------------------------------------------------------------
# small signal helpers
# ---------------------------------------------------------------------------------------------

def level_boost(x, sr, ali, st) -> tuple[np.ndarray, list]:
    """Raise weak vowel nuclei (typically pada-final vowels the TTS lets die away). Returns (signal, gains)."""
    per = ali["aksharas"]
    mx = st["level_boost_max_db"]
    if not mx or mx <= 0:
        return x, []
    lv = np.array([a["meanDb"] for a in per if a.get("n0") is not None])
    ref = float(np.median(lv)) - st["level_boost_margin_db"]
    g = np.zeros(len(x))
    ramp = 0.025
    gains = []
    t = np.arange(len(x)) / sr
    for k, a in enumerate(per):
        if a.get("n0") is None or a["meanDb"] >= ref:
            continue
        gk = float(min(mx, ref - a["meanDb"]))
        t0 = a["n0"]
        t1 = a["pauseAfter"][0] if a.get("pauseAfter") else a["n1"]
        t1 = max(t1, a["n1"])
        env = np.clip((t - (t0 - ramp)) / ramp, 0, 1) * np.clip(((t1 + ramp) - t) / ramp, 0, 1)
        g = np.maximum(g, gk * env)
        gains.append({"k": k, "text": a["text"], "gainDb": round(gk, 2)})
    y = x * 10.0 ** (g / 20.0)
    return y, gains


def restore_unvoiced(y, xs, sr, plan, voiced_track, guard=0.006, xfade=0.004, min_run=0.016) -> tuple[np.ndarray, dict]:
    """Copy voiceless source stretches whose duration is unchanged (factor 1) over the resynthesis.
    Keeps bursts and frication exactly as the TTS made them; cross-fades at both ends."""
    t, vo = voiced_track
    fac, to_out = plan["fac"], plan["to_out"]
    y = y.copy()
    runs, start = [], None
    for i, v in enumerate(vo):
        if not v and start is None:
            start = i
        if v and start is not None:
            runs.append((t[start] - A.FRAME_S / 2, t[i - 1] + A.FRAME_S / 2))
            start = None
    if start is not None:
        runs.append((t[start] - A.FRAME_S / 2, t[len(vo) - 1] + A.FRAME_S / 2))
    nx = int(xfade * sr)
    total, pieces = 0.0, 0
    for ta, tb in runs:
        ta, tb = ta + guard, tb - guard
        if tb - ta < min_run:
            continue
        c0, c1 = int(round(ta / GRID)), min(int(round(tb / GRID)), len(fac))
        same = np.abs(fac[c0:c1] - 1.0) < 1e-6
        j = 0
        while j < len(same):
            if not same[j]:
                j += 1
                continue
            e = j
            while e < len(same) and same[e]:
                e += 1
            sa, sb = (c0 + j) * GRID, (c0 + e) * GRID
            j = e
            if sb - sa < min_run:
                continue
            i_src = int(round(sa * sr))
            i_out = int(round(float(to_out(sa)) * sr))
            m = min(int(round((sb - sa) * sr)), len(xs) - i_src, len(y) - i_out)
            if m <= 2 * nx:
                continue
            w = np.ones(m)
            w[:nx] = np.linspace(0, 1, nx)
            w[-nx:] = np.linspace(1, 0, nx)
            y[i_out:i_out + m] = y[i_out:i_out + m] * (1 - w) + xs[i_src:i_src + m] * w
            total += m / sr
            pieces += 1
    return y, {"pieces": pieces, "secondsRestored": round(total, 3)}


def insert_silences(y, sr, inserts_out) -> np.ndarray:
    """inserts_out: [(output time, seconds)], ascending. 6 ms fades on both sides of each cut."""
    if not inserts_out:
        return y
    fade = int(0.006 * sr)
    parts, prev = [], 0
    for T0, secs in inserts_out:
        i = int(round(T0 * sr))
        i = min(max(i, prev + fade), len(y) - fade)
        seg = y[prev:i].copy()
        seg[-fade:] *= np.linspace(1, 0, fade)
        parts.append(seg)
        parts.append(np.zeros(int(round(secs * sr))))
        y = y.copy()
        y[i:i + fade] *= np.linspace(0, 1, fade)
        prev = i
    parts.append(y[prev:])
    return np.concatenate(parts)


def make_drone(n: int, sr: int, tonic_hz: float, voice_rms: float, rel_db: float) -> tuple[np.ndarray, dict]:
    """Additive-synthesis drone: tonic and the fifth above (3:2), four harmonics each, slow gentle swell.
    Made from sine waves here; no sample of any instrument or recording is used."""
    t = np.arange(n) / sr
    d = np.zeros(n)
    parts = []
    for f, wgt in ((tonic_hz, 1.0), (tonic_hz * 1.5, 0.6)):
        for h, amp in ((1, 1.0), (2, 0.5), (3, 0.25), (4, 0.125)):
            d += wgt * amp * np.sin(2 * np.pi * f * h * t + 0.7 * h)
            parts.append({"hz": round(f * h, 2), "amp": round(wgt * amp, 3)})
    d *= 1.0 + 0.08 * np.sin(2 * np.pi * 0.13 * t)
    fade = int(0.4 * sr)
    if n > 2 * fade:
        d[:fade] *= np.linspace(0, 1, fade) ** 2
        d[-fade:] *= np.linspace(1, 0, fade) ** 2
    d *= voice_rms * 10.0 ** (rel_db / 20.0) / (np.sqrt(np.mean(d ** 2)) + 1e-12)
    return d, {"partials": parts, "relDbToVoiceRms": rel_db, "swellHz": 0.13, "source": "additive sine synthesis in tl_engine.make_drone"}


def active_rms(y, sr) -> float:
    fr = int(0.02 * sr)
    e = np.array([np.sqrt(np.mean(y[i:i + fr] ** 2)) for i in range(0, max(len(y) - fr, 1), fr)])
    thr = e.max() * 10 ** (-30 / 20) if e.size else 0.0
    act = e[e > thr]
    return float(np.sqrt(np.mean(act ** 2))) if act.size else 0.0


# ---------------------------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------------------------

def render(wav: str, sloka: dict, spec: dict, settings: dict | None = None, ali: dict | None = None,
           x: np.ndarray | None = None, sr: int | None = None) -> tuple[np.ndarray, int, dict]:
    st = dict(DEFAULTS)
    st.update({k: v for k, v in (settings or {}).items() if v is not None or k in ("tonic_hz", "drone_db")})
    t_start = time.time()
    if x is None:
        x, sr = C.read_wav_mono(wav)
    dur = len(x) / sr
    if ali is None:
        ali = A.align_clip(x, sr, sloka["aks"])
    tr = ali["tracks"]
    matra_s = float(st["matra_s"] if st["matra_s"] is not None else spec["timing"]["matraSeconds"])
    glide_s = float(st["glide_ms"] if st["glide_ms"] is not None else spec.get("glideMs", 60)) / 1000.0
    tg = S.targets(spec, sloka, matra_s=matra_s, guru_ratio=st["guru_ratio"])
    tonic = float(st["tonic_hz"]) if st["tonic_hz"] else float(ali["summary"]["f0MedianNucleiHz"])
    vf = tr["f0"][tr["f0"] > 0]
    med = float(np.median(vf))
    pitch_range = (float(np.clip(0.5 * med, 50, 150)), float(np.clip(2.6 * med, 250, 700)))

    xs, gains = level_boost(x, sr, ali, st)
    pre_peak = float(np.max(np.abs(xs)))
    pre_scale = 1.0
    if pre_peak > 0.98:
        pre_scale = 0.98 / pre_peak
        xs = xs * pre_scale

    plan = build_plan(sloka, ali, tg, st, dur, matra_s)
    Tq, cents = target_contour(plan, glide_s)
    if st["pitch_strength"] < 1.0:
        # blend with the natural contour (cents re tonic), taken at the matching source time
        ts = plan["to_src"](Tq)
        f0s = np.interp(ts, tr["t"], np.where(tr["f0"] > 0, tr["f0"], np.nan))
        nat = 1200.0 * np.log2(np.where(np.isnan(f0s), tonic, f0s) / tonic)
        nat = np.where(np.isnan(f0s), cents, nat)
        cents_used = st["pitch_strength"] * cents + (1.0 - st["pitch_strength"]) * nat
    else:
        cents_used = cents
    hz = C.cents_to_hz(cents_used, tonic)

    voiced_track = (tr["t"], tr["f0"] > 0)
    if st["backend"] == "psola":
        y, binfo = render_psola(xs, sr, plan, Tq, hz, pitch_range, voiced_track, st["clean_pulses"], st["praat_seed"])
    elif st["backend"] == "world":
        y, binfo = render_world(xs, sr, plan, Tq, hz, pitch_range, (tr["t"], tr["f0"]))
    else:
        raise SystemExit(f"unknown backend {st['backend']}")
    synth_dur = len(y) / sr
    restore_info = None
    if st["restore_unvoiced"]:
        y, restore_info = restore_unvoiced(y, xs, sr, plan, voiced_track)

    # pause insertion on the output timeline
    ins_out, shift = [], 0.0
    ins_book = []
    for s, secs in plan["inserts"]:
        T0 = float(plan["to_out"](s))
        ins_out.append((T0 + shift, secs))
        ins_book.append({"srcT": round(s, 4), "outT": round(T0 + shift, 4), "seconds": round(secs, 4)})
        shift += secs
    y = insert_silences(y, sr, ins_out)

    def final_time(T0: float) -> float:   # output time after the insertions
        return T0 + sum(secs for (Ti, secs), (s, _) in zip(ins_out, plan["inserts"]) if plan["to_out"](s) <= T0 + 1e-9)

    raw_peak = float(np.max(np.abs(y))) if len(y) else 0.0
    n_over = int(np.sum(np.abs(y) >= 1.0))
    voice_rms = active_rms(y, sr)
    drone_info = None
    if st["drone_db"] is not None:
        d, drone_info = make_drone(len(y), sr, tonic, voice_rms, float(st["drone_db"]))
        y = y + d
    gain = 1.0
    if st["target_active_rms"]:
        gain = float(st["target_active_rms"]) / max(voice_rms, 1e-9)
        y = y * gain
    mix_peak = float(np.max(np.abs(y))) if len(y) else 0.0
    if mix_peak > st["peak_norm"]:
        gain *= st["peak_norm"] / mix_peak
        y = y * (st["peak_norm"] / mix_peak)

    book = plan["book"]
    for b in book:
        if b.get("outN0") is not None:
            b["outN0"], b["outN1"] = final_time(b["outN0"]), final_time(b["outN1"])
    stretch = np.array([b["nucleusStretch"] for b in book if b.get("nucleusStretch")])
    shifts = np.array([b["targetCents"] - 1200 * np.log2(per["f0Median"] / tonic)
                       for b, per in zip(book, ali["aksharas"]) if per.get("f0Median")])
    log = {
        "tool": "tl_engine.py (SlokaSteps tune-layer prototype)",
        "framing": "Prosody modification of a synthetic speaking voice. The tune is a project-authored prototype, "
                   "not a traditional or official melody. Generated audio is needs-review until a qualified person approves it.",
        "input": {"wav": os.path.abspath(wav) if wav else None, "sampleRate": sr, "seconds": round(dur, 3),
                  "wavSha256": C.sha256_file(wav) if wav and os.path.exists(wav) else None},
        "sloka": {"id": sloka["id"], "text": sloka["text"], "metre": sloka["metre"], "nAksharas": len(sloka["aks"])},
        "spec": {"id": spec["id"], "path": spec.get("_path"), "sha256": spec.get("_sha256"), "status": spec["status"],
                 "provenance": spec["provenance"]},
        "settings": {**{k: st[k] for k in DEFAULTS}, "matra_s_used": matra_s, "glide_ms_used": glide_s * 1000.0,
                     "tonic_hz_used": round(tonic, 3), "pitchRangeHz": [round(pitch_range[0], 1), round(pitch_range[1], 1)]},
        "alignment": ali["summary"],
        "backend": binfo,
        "levelBoost": {"gains": gains, "prePeak": round(pre_peak, 4), "preScale": round(pre_scale, 4)},
        "output": {"seconds": round(len(y) / sr, 3), "plannedSeconds": round(plan["outDur"] + shift, 3),
                   "synthSecondsBeforeInserts": round(synth_dur, 3), "rawPeak": round(raw_peak, 4),
                   "samplesAtOrOverFullScaleBeforeGain": n_over, "peakAfterLevelling": round(min(mix_peak, st["peak_norm"]), 4),
                   "gainApplied": round(gain, 4), "voiceActiveRmsBeforeGain": round(voice_rms, 5)},
        "restoreUnvoiced": restore_info,
        "insertedPauses": ins_book,
        "drone": drone_info,
        "summary": {
            "nucleusStretchMedian": C.r(np.median(stretch), 2), "nucleusStretchMax": C.r(np.max(stretch), 2),
            "peakFactorMax": C.r(max(b["peakFactor"] for b in book if b.get("peakFactor")), 2),
            "pitchShiftAbsMedianCents": C.r(np.median(np.abs(shifts)), 0), "pitchShiftMaxCents": C.r(np.max(shifts), 0),
            "pitchShiftMinCents": C.r(np.min(shifts), 0),
            "slotErrorAbsMaxS": C.r(max(abs(b["slotErrorS"]) for b in book if "slotErrorS" in b), 3),
            "nSlotsOffBy20ms": int(sum(abs(b["slotErrorS"]) > 0.02 for b in book if "slotErrorS" in b)),
            "nShortVowelOverCap": int(sum(b.get("shortVowelOverCapS", 0) > 0.02 for b in book)),
            "seconds": round(time.time() - t_start, 2)},
        "aksharas": [{kk: (C.r(v, 4) if isinstance(v, float) else v) for kk, v in b.items()} for b in book],
        "timeMap": {"note": "output time (s) of the source at every 5 ms, before pause insertion",
                    "stepS": 0.005, "outT": [round(float(v), 4) for v in plan["T"][::5]]},
        "targetContour": {"note": "target cents re tonic every 20 ms of output time (before pause insertion)",
                          "stepS": 0.02, "cents": [round(float(v), 1) for v in cents_used[::5]]},
    }
    return y, sr, log


def add_setting_args(ap: argparse.ArgumentParser) -> None:
    ap.add_argument("--backend", choices=["psola", "world"])
    ap.add_argument("--tonic-hz", type=float, help="tonic in Hz (default: median F0 of the clip's vowel nuclei)")
    ap.add_argument("--matra-s", type=float, help="seconds per matra (default: the spec's)")
    ap.add_argument("--guru-ratio", type=float, help="matras of a guru akshara (default: the spec's, 2)")
    ap.add_argument("--cons-scale", type=float)
    ap.add_argument("--cons-stretch-max", type=float)
    ap.add_argument("--closed-short-max-matras", type=float)
    ap.add_argument("--max-nucleus-stretch", type=float)
    ap.add_argument("--min-nucleus-stretch", type=float)
    ap.add_argument("--tukey-alpha", type=float)
    ap.add_argument("--glide-ms", type=float)
    ap.add_argument("--pitch-strength", type=float)
    ap.add_argument("--level-boost-max-db", type=float)
    ap.add_argument("--drone-db", type=float, help="add a synthetic drone this many dB relative to the voice RMS (e.g. -26)")
    ap.add_argument("--clean-pulses", action="store_true")
    ap.add_argument("--no-restore-unvoiced", action="store_true")
    ap.add_argument("--praat-seed", type=int)
    ap.add_argument("--target-active-rms", type=float)
    ap.add_argument("--time-mode", choices=["spec", "natural", "fixed"])
    ap.add_argument("--fixed-nucleus-stretch", type=float)


def settings_from_args(a) -> dict:
    keys = ["backend", "tonic_hz", "matra_s", "guru_ratio", "cons_scale", "cons_stretch_max", "closed_short_max_matras",
            "max_nucleus_stretch", "min_nucleus_stretch", "tukey_alpha", "glide_ms", "pitch_strength",
            "level_boost_max_db", "drone_db", "time_mode", "fixed_nucleus_stretch"]
    st = {k: getattr(a, k) for k in keys if getattr(a, k, None) is not None}
    if getattr(a, "clean_pulses", False):
        st["clean_pulses"] = True
    if getattr(a, "no_restore_unvoiced", False):
        st["restore_unvoiced"] = False
    for k in ("praat_seed", "target_active_rms"):
        if getattr(a, k, None) is not None:
            st[k] = getattr(a, k)
    return st


def main() -> None:
    ap = argparse.ArgumentParser(description="Tune layer: speech WAV + text + tune spec -> chant-like WAV + JSON log")
    ap.add_argument("--wav", required=True, help="base speech clip (mono WAV)")
    ap.add_argument("--sloka", choices=C.TEST_SLOKAS)
    ap.add_argument("--text", help="Devanagari verse with dandas (instead of --sloka)")
    ap.add_argument("--spec", required=True, help="spec id in specs/ or a path to a spec JSON")
    ap.add_argument("--out", required=True)
    add_setting_args(ap)
    a = ap.parse_args()
    C.ensure_dirs()
    sloka = C.load_sloka(a.sloka) if a.sloka else C.sloka_from_text(a.text)
    spec = S.load_spec(a.spec)
    y, sr, log = render(a.wav, sloka, spec, settings_from_args(a))
    C.write_wav_mono(a.out, y, sr)
    log["output"]["wav"] = os.path.abspath(a.out)
    log["output"]["wavSha256"] = C.sha256_file(a.out)
    C.dump_json(log, os.path.splitext(a.out)[0] + ".json")
    s = log["summary"]
    print(f"{sloka['id']} spec={spec['id']} backend={log['settings']['backend']} tonic={log['settings']['tonic_hz_used']} Hz "
          f"-> {log['output']['seconds']} s  stretch median {s['nucleusStretchMedian']} max {s['nucleusStretchMax']}  "
          f"shift |median| {s['pitchShiftAbsMedianCents']} c range [{s['pitchShiftMinCents']}, {s['pitchShiftMaxCents']}]  "
          f"slots off >20 ms: {s['nSlotsOffBy20ms']}  wrote {a.out}")


if __name__ == "__main__":
    main()
