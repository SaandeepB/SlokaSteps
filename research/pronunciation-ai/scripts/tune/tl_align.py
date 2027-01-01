"""
tl_align.py -- syllable timing for the tune layer: forced alignment + acoustic nucleus search + self-check.

Step 1 (model): torchaudio.pipelines.MMS_FA (wav2vec2 CTC over 28 romanised characters, 20 ms frames)
  force-aligns the clip to the EXPECTED text (romanised per akshara by tl_common.romanise_aks). This gives,
  for every akshara, the frame where its first consonant starts and the frame where its vowel starts.
  LICENCE: the MMS_FA weights are CC-BY-NC 4.0 -> local research measurement only, nothing shipped.
Step 2 (signal): CTC boundaries are coarse (20 ms, peaky), so the vowel NUCLEUS is then searched
  acoustically inside the window the aligner points at: the voiced stretch around the peak of the
  100-3000 Hz energy (the band keeps the low first formant of i/u, which a 500 Hz cut-off lost in a first
  attempt, and plays down sibilant noise), cut where the energy falls `drop_db` below the peak or voicing stops.
  The edges come from the strongest spectral-change maximum near each aligner anchor (the anchors were
  seen to lag the spectral boundaries by roughly 10-45 ms on these clips).
Step 3 (self-check per akshara, no ground truth exists):
    voiced     >= 80 % of the nucleus frames are voiced (Praat autocorrelation pitch)
    long       nucleus >= 30 ms
    loud       nucleus peak is not more than 18 dB under the clip's median nucleus peak
  An akshara PASSES when these three hold (they are what a stretch needs). Two more are reported, not
  required, because they fail by design in chains of sonorants (l, m, n, r, v, y next to a vowel carry
  as much 100-3000 Hz energy as the vowel in this voice):
    bounded    both nucleus edges sit on a spectral-change maximum or a voicing/energy edge
    energyPeak a local maximum of the smoothed band energy (prominence >= 1.5 dB) lies inside the nucleus
  All of this is a plausibility check, not a measured boundary accuracy.

Also here: inherent-vowel evidence. For an akshara whose vowel is the unwritten 'a', the clip is aligned
twice, with and without that 'a' in the romanised text; the Viterbi log-probability difference says
whether the aligner hears a vowel there (positive = vowel supported). Hindi-style schwa deletion by the
TTS shows up as negative values.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I tl_align.py --wav <speech.wav> --sloka shuklambaradharam [--out <json>] [--variant-scan]
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_common as C  # noqa: E402

MMS_SR = 16_000
MMS_STRIDE_S = 0.02
FRAME_S = 0.005          # acoustic analysis step
PITCH_FLOOR, PITCH_CEIL = 60.0, 350.0

_MMS = {}


def mms_model():
    """Load MMS_FA once (CPU; the clips are a few seconds long). Uses the cached weights in TORCH_HOME."""
    if "model" not in _MMS:
        import torch
        import torchaudio

        bundle = torchaudio.pipelines.MMS_FA
        ckpt = os.path.join(os.environ.get("TORCH_HOME", os.path.join(C.ML_ROOT, "torch-cache")), "hub", "checkpoints", "model.pt")
        if not os.path.exists(ckpt):
            raise SystemExit("[blocked] MMS_FA weights are not in TORCH_HOME yet; wait for the other study's download "
                             "instead of starting a competing one")
        torch.set_num_threads(4)
        _MMS["model"] = bundle.get_model(with_star=False).eval()
        _MMS["labels"] = list(bundle.get_labels(star=None))
        _MMS["dict"] = {c: i for i, c in enumerate(_MMS["labels"])}
    return _MMS["model"], _MMS["labels"], _MMS["dict"]


def mms_emissions(x: np.ndarray, sr: int) -> np.ndarray:
    """Log-probabilities [T, 28] at 20 ms for a mono signal (resampled to 16 kHz here)."""
    import torch

    model, _, _ = mms_model()
    y = C.resample(x, sr, MMS_SR).astype(np.float32)
    with torch.inference_mode():
        em, _ = model(torch.from_numpy(y).unsqueeze(0))
    return em[0].float().numpy()


def viterbi(em: np.ndarray, toks: list[dict]) -> tuple[list[dict], float]:
    """Forced alignment of the token list. Returns (spans, total log-prob of the best path).
    span: {ch, ak, role, f0, f1 (frames, half-open), p (mean posterior over the span)}"""
    import torch
    import torchaudio.functional as AF

    _, _, d = mms_model()
    ids = torch.tensor([[d[t["ch"]] for t in toks]], dtype=torch.int32)
    ali, sc = AF.forced_align(torch.from_numpy(em).unsqueeze(0), ids, blank=0)
    ali, sc = ali[0], sc[0]
    spans = AF.merge_tokens(ali, sc.exp())
    assert len(spans) == len(toks), (len(spans), len(toks))
    out = []
    for t, s in zip(toks, spans):
        out.append({**t, "f0": int(s.start), "f1": int(s.end), "p": float(s.score)})
    return out, float(sc.sum())


# ---------------------------------------------------------------------------------------------
# acoustic tracks
# ---------------------------------------------------------------------------------------------

def acoustic_tracks(x: np.ndarray, sr: int) -> dict:
    """5 ms tracks: f0 (Hz, 0 = unvoiced; Praat AC), band energy dB (100-3000 Hz), full-band dB,
    spectral flux (mean absolute change of a 40-band log-mel spectrum across 20 ms, in dB)."""
    import librosa
    import parselmouth
    from scipy.signal import butter, sosfiltfilt

    snd = parselmouth.Sound(x, sampling_frequency=sr)
    n = int(np.floor(len(x) / sr / FRAME_S))
    t = (np.arange(n) + 0.5) * FRAME_S
    pitch = snd.to_pitch_ac(time_step=FRAME_S, pitch_floor=PITCH_FLOOR, pitch_ceiling=PITCH_CEIL)
    f0 = np.array([pitch.get_value_at_time(tt) for tt in t])
    f0 = np.nan_to_num(f0, nan=0.0)
    sos = butter(4, [100.0, min(3000.0, sr / 2 - 200)], btype="band", fs=sr, output="sos")
    xb = sosfiltfilt(sos, x)
    win = int(round(0.020 * sr))
    w = np.hanning(win)
    w /= w.sum()

    def env_db(sig):
        e = np.convolve(sig ** 2, w, mode="same")
        idx = np.clip((t * sr).astype(int), 0, len(sig) - 1)
        return 10.0 * np.log10(e[idx] + 1e-12)

    band = env_db(xb)
    # a pitch candidate in noise (sibilants) is not voicing: require some low-band energy too
    f0 = np.where(band >= band.max() - 32.0, f0, 0.0)
    hop = int(round(sr * FRAME_S))
    wl = int(round(sr * 0.025))
    nfft = int(2 ** np.ceil(np.log2(wl)))
    S = librosa.feature.melspectrogram(y=x.astype(np.float32), sr=sr, n_fft=nfft, win_length=wl, hop_length=hop,
                                       n_mels=40, fmin=80, fmax=min(8000, sr / 2), center=True, power=2.0)
    L = 10.0 * np.log10(S + 1e-10)
    L = np.maximum(L, L.max() - 70.0)
    d = np.zeros(L.shape[1])
    d[2:-2] = np.mean(np.abs(L[:, 4:] - L[:, :-4]), axis=0)
    d1 = np.zeros(L.shape[1])
    d1[1:] = np.mean(np.abs(L[:, 1:] - L[:, :-1]), axis=0)     # frame-to-frame (5 ms) change, for artefact checks
    tt = np.arange(L.shape[1]) * hop / sr
    return {"t": t, "f0": f0, "band_db": band, "full_db": env_db(x), "flux": np.interp(t, tt, d),
            "flux1": np.interp(t, tt, d1), "logmel_t": tt, "logmel": L}


def _local_maxima(y: np.ndarray, prominence: float = 1.5) -> np.ndarray:
    from scipy.signal import find_peaks

    pk, _ = find_peaks(y, prominence=prominence)
    return pk


def _boundary(flux_pk: np.ndarray, flux: np.ndarray, t: np.ndarray, lo: float, hi: float, centre: float,
              sigma: float = 0.025):
    """Spectral-change maximum inside [lo, hi] with the best (height x closeness to `centre`) score
    (None when there is none)."""
    c = flux_pk[(t[flux_pk] >= lo) & (t[flux_pk] <= hi)]
    if c.size == 0:
        return None
    score = flux[c] * np.exp(-0.5 * ((t[c] - centre) / sigma) ** 2)
    return float(t[c[np.argmax(score)]])


# ---------------------------------------------------------------------------------------------
# akshara segments
# ---------------------------------------------------------------------------------------------
# The aligner's token starts were seen to LAG the visible spectral boundaries by about 10-45 ms on these
# clips (they are CTC spike positions, not boundaries), so a boundary is searched from 55 ms before to
# 10 ms after each anchor, preferring maxima about 20 ms before it.
ANCHOR_BEFORE_S, ANCHOR_AFTER_S, ANCHOR_LAG_S = 0.055, 0.010, 0.020


def align_clip(x: np.ndarray, sr: int, aks: list[dict], long_vowels: str = "double", anusvara: str = "homorganic",
               drop_db: float = 12.0, em: np.ndarray | None = None) -> dict:
    """Full alignment of one clip. Returns {aksharas:[...], summary:{...}, tracks (not serialisable)}."""
    if em is None:
        em = mms_emissions(x, sr)
    toks = C.romanise_aks(aks, long_vowels=long_vowels, anusvara=anusvara)
    spans, total = viterbi(em, toks)
    tr = acoustic_tracks(x, sr)
    t, f0, e, flux = tr["t"], tr["f0"], tr["band_db"], tr["flux"]
    voiced = f0 > 0
    from scipy.ndimage import uniform_filter1d

    e_s = uniform_filter1d(e, 3)
    e_peaks = _local_maxima(uniform_filter1d(e, 5), 1.5)
    f_peaks = _local_maxima(flux, 1.0)
    dur = len(x) / sr
    n = len(aks)

    per = []
    for k in range(n):
        mine = [s for s in spans if s["ak"] == k]
        vw = [s for s in mine if s["role"] == "vowel"]
        po = [s for s in mine if s["role"] == "post"]
        nxt = [s for s in spans if s["ak"] == k + 1]
        t_on = mine[0]["f0"] * MMS_STRIDE_S
        t_v0 = vw[0]["f0"] * MMS_STRIDE_S
        if po:
            t_v1 = po[0]["f0"] * MMS_STRIDE_S
        elif nxt:
            t_v1 = nxt[0]["f0"] * MMS_STRIDE_S
        else:
            t_v1 = dur
        t_end = nxt[0]["f0"] * MMS_STRIDE_S if nxt else dur
        per.append({"k": k, "text": aks[k]["text"], "roman": "".join(s["ch"] for s in mine),
                    "mmsOnset": t_on, "mmsVowel": t_v0, "mmsVowelEnd": t_v1, "mmsNext": t_end,
                    "mmsVowelP": float(np.mean([s["p"] for s in vw])),
                    "mmsMinP": float(min(s["p"] for s in mine))})

    prev_end = 0.0
    for k, a in enumerate(per):
        # left edge: spectral boundary near the vowel anchor
        lo = max(prev_end + FRAME_S, a["mmsVowel"] - ANCHOR_BEFORE_S)
        b0 = _boundary(f_peaks, flux, t, lo, a["mmsVowel"] + ANCHOR_AFTER_S, a["mmsVowel"] - ANCHOR_LAG_S)
        left_from = "flux"
        if b0 is None:
            b0, left_from = max(lo, a["mmsVowel"] - 0.02), "anchor"
        # right edge: spectral boundary near the next anchor (never past the next akshara's vowel anchor)
        hi_cap = per[k + 1]["mmsVowel"] - 0.01 if k + 1 < n else dur
        b1 = _boundary(f_peaks, flux, t, max(b0 + 0.035, a["mmsVowelEnd"] - ANCHOR_BEFORE_S),
                       min(hi_cap, a["mmsVowelEnd"] + ANCHOR_AFTER_S), a["mmsVowelEnd"] - ANCHOR_LAG_S)
        right_from = "flux"
        if b1 is None:
            b1, right_from = min(hi_cap, max(b0 + 0.03, a["mmsVowelEnd"] - 0.02)), "anchor"
        i0, i1 = int(np.searchsorted(t, b0)), int(np.searchsorted(t, b1))
        i1 = max(i1, i0 + 1)
        cand = np.arange(i0, min(i1, len(t)))
        vc = cand[voiced[cand]] if cand.size else cand
        a["boundL"], a["boundR"], a["boundLFrom"], a["boundRFrom"] = float(b0), float(b1), left_from, right_from
        if vc.size == 0:
            a.update(n0=None, n1=None, nucleusDur=0.0, voicedShare=0.0, peakDb=None, hasEnergyPeak=False)
            continue
        # a pause after the vowel can make [b0, b1] very long: take the energy peak of the first 0.4 s
        head = vc[t[vc] <= b0 + 0.40]
        ip = head[np.argmax(e_s[head])]
        thr = e_s[ip] - drop_db
        l = ip
        while l - 1 >= i0 and voiced[l - 1] and e_s[l - 1] >= thr:
            l -= 1
        rr = ip
        while rr + 1 < min(i1, len(t)) and voiced[rr + 1] and e_s[rr + 1] >= thr:
            rr += 1
        if l > i0:
            a["boundLFrom"] = "voicing/energy"
        if rr < min(i1, len(t)) - 1:
            a["boundRFrom"] = "voicing/energy"
        n0, n1 = t[l] - FRAME_S / 2, t[rr] + FRAME_S / 2
        prev_end = float(n1)
        seg = slice(l, rr + 1)
        a.update(n0=float(n0), n1=float(n1), nucleusDur=float(n1 - n0),
                 voicedShare=float(voiced[seg].mean()), peakDb=float(e_s[ip]), peakT=float(t[ip]),
                 meanDb=float(10 * np.log10(np.mean(10 ** (e[seg] / 10)))),
                 hasEnergyPeak=bool(np.any((e_peaks >= l) & (e_peaks <= rr))),
                 f0Median=float(np.median(f0[seg][voiced[seg]])))

    pk = np.array([a["peakDb"] for a in per if a.get("peakDb") is not None])
    ref_pk = float(np.median(pk)) if pk.size else 0.0
    for a in per:
        ok_v = a["voicedShare"] >= 0.8
        ok_l = a["nucleusDur"] >= 0.03
        ok_e = a["peakDb"] is not None and a["peakDb"] >= ref_pk - 18.0
        a["checks"] = {"voiced": bool(ok_v), "long": bool(ok_l), "loud": bool(ok_e),
                       "bounded": bool(a["boundLFrom"] != "anchor" and a["boundRFrom"] != "anchor"),
                       "energyPeak": bool(a["hasEnergyPeak"])}
        # pass = the three checks a stretch needs; 'bounded' and 'energyPeak' are reported separately
        a["pass"] = bool(ok_v and ok_l and ok_e)

    # pauses: unvoiced low-energy stretches >= 120 ms between nuclei (the TTS pauses at dandas)
    full = tr["full_db"]
    floor = np.percentile(full, 95) - 35.0
    for k, a in enumerate(per):
        a["pauseAfter"] = None
        if a["n1"] is None:
            continue
        nxt_n0 = per[k + 1]["n0"] if k + 1 < n and per[k + 1]["n0"] is not None else dur
        i0, i1 = np.searchsorted(t, a["n1"]), np.searchsorted(t, nxt_n0)
        quiet = (full[i0:i1] < floor) & (~voiced[i0:i1])
        best, cur, start = (0, 0), 0, 0
        for j, q in enumerate(quiet):
            if q:
                if cur == 0:
                    start = j
                cur += 1
                if cur > best[1] - best[0]:
                    best = (start, start + cur)
            else:
                cur = 0
        if (best[1] - best[0]) * FRAME_S >= 0.12:
            a["pauseAfter"] = [float(t[i0 + best[0]] - FRAME_S / 2), float(t[i0 + best[1] - 1] + FRAME_S / 2)]

    vf = f0[voiced]
    nuc_f0 = np.array([a["f0Median"] for a in per if a.get("f0Median")])
    summary = {
        "nAksharas": n, "nPass": int(sum(a["pass"] for a in per)),
        "nVoiced": int(sum(a["checks"]["voiced"] for a in per)), "nLong": int(sum(a["checks"]["long"] for a in per)),
        "nLoud": int(sum(a["checks"]["loud"] for a in per)), "nBounded": int(sum(a["checks"]["bounded"] for a in per)),
        "nEnergyPeak": int(sum(a["checks"]["energyPeak"] for a in per)),
        "failed": [{"k": a["k"], "text": a["text"], "checks": a["checks"]} for a in per if not a["pass"]],
        "viterbiLogProb": total, "meanTokenPosterior": float(np.mean([s["p"] for s in spans])),
        "tokensBelow0.5": int(sum(s["p"] < 0.5 for s in spans)), "nTokens": len(spans),
        "romanisation": {"longVowels": long_vowels, "anusvara": anusvara},
        "f0MedianAllVoicedHz": float(np.median(vf)) if vf.size else None,
        "f0MedianNucleiHz": float(np.median(nuc_f0)) if nuc_f0.size else None,
        "f0P05Hz": float(np.percentile(vf, 5)) if vf.size else None,
        "f0P95Hz": float(np.percentile(vf, 95)) if vf.size else None,
        "durationS": dur, "sampleRate": sr,
        "nucleusDurMedianS": float(np.median([a["nucleusDur"] for a in per])),
        "nucleusDurMinS": float(np.min([a["nucleusDur"] for a in per])),
        "pauses": [{"afterK": a["k"], "span": a["pauseAfter"]} for a in per if a["pauseAfter"]],
    }
    return {"aksharas": per, "summary": summary, "spans": spans, "tracks": tr, "emissions": em}


def inherent_vowel_evidence(em: np.ndarray, aks: list[dict], long_vowels: str = "double",
                            anusvara: str = "homorganic") -> list[dict]:
    """For every inherent-'a' akshara: Viterbi log-prob WITH the 'a' minus WITHOUT it (aligner-only evidence)."""
    base_toks = C.romanise_aks(aks, long_vowels=long_vowels, anusvara=anusvara)
    _, base = viterbi(em, base_toks)
    out = []
    for k, a in enumerate(aks):
        if not C.is_inherent_a(a):
            continue
        toks = C.romanise_aks(aks, long_vowels=long_vowels, anusvara=anusvara, drop_inherent={k})
        try:
            _, alt = viterbi(em, toks)
        except Exception:  # noqa: BLE001  (cannot align without it at all)
            alt = float("-inf")
        out.append({"k": k, "text": a["text"], "isWordFinal": bool(a["isWordFinal"]), "weight": a["weight"],
                    "llrWithMinusWithout": float(base - alt)})
    return out


def serialisable(res: dict) -> dict:
    return {"summary": res["summary"],
            "aksharas": [{kk: (C.r(v, 4) if isinstance(v, float) else v) for kk, v in a.items()} for a in res["aksharas"]],
            "tokens": [{"ch": s["ch"], "ak": s["ak"], "role": s["role"], "t0": C.r(s["f0"] * MMS_STRIDE_S, 3),
                        "t1": C.r(s["f1"] * MMS_STRIDE_S, 3), "p": C.r(s["p"], 3)} for s in res["spans"]]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", required=True)
    ap.add_argument("--sloka", choices=C.TEST_SLOKAS)
    ap.add_argument("--text", help="Devanagari verse when not one of the test slokas")
    ap.add_argument("--out")
    ap.add_argument("--variant-scan", action="store_true", help="compare the romanisation variants by alignment score")
    a = ap.parse_args()
    C.ensure_dirs()
    sl = C.load_sloka(a.sloka) if a.sloka else C.sloka_from_text(a.text)
    x, sr = C.read_wav_mono(a.wav)
    em = mms_emissions(x, sr)
    if a.variant_scan:
        for lv in ("double", "single"):
            for an in ("homorganic", "m"):
                r = align_clip(x, sr, sl["aks"], lv, an, em=em)
                s = r["summary"]
                print(f"longVowels={lv:6s} anusvara={an:10s} viterbi={s['viterbiLogProb']:9.2f} meanP={s['meanTokenPosterior']:.3f} "
                      f"tokens<0.5={s['tokensBelow0.5']}/{s['nTokens']} pass={s['nPass']}/{s['nAksharas']}")
    res = align_clip(x, sr, sl["aks"], em=em)
    ev = inherent_vowel_evidence(em, sl["aks"])
    out = serialisable(res)
    out["inherentVowel"] = ev
    out["wav"] = os.path.abspath(a.wav)
    out["sloka"] = sl["id"]
    path = a.out or os.path.join(C.ALIGN_DIR, os.path.splitext(os.path.basename(a.wav))[0] + ".align.json")
    C.dump_json(out, path)
    s = res["summary"]
    print(f"{sl['id']}: pass {s['nPass']}/{s['nAksharas']} (voiced {s['nVoiced']}, long {s['nLong']}, loud {s['nLoud']}; bounded {s['nBounded']}, energyPeak {s['nEnergyPeak']})  meanP {s['meanTokenPosterior']:.3f}  f0 median nuclei {s['f0MedianNucleiHz']:.1f} Hz  "
          f"nucleus median {s['nucleusDurMedianS'] * 1000:.0f} ms  pauses {[(p['afterK'], round(p['span'][1] - p['span'][0], 2)) for p in s['pauses']]}")
    for p in res["aksharas"]:
        ak = sl["aks"][p["k"]]
        flag = ("" if p["pass"] else "  FAIL") + " " + ",".join("!" + c for c, v in p["checks"].items() if not v)
        n0 = f"{p['n0']:.3f}" if p["n0"] is not None else "  -  "
        n1 = f"{p['n1']:.3f}" if p["n1"] is not None else "  -  "
        print(f"{p['k']:3d} {p['roman']:7s} {ak['weight'][0].upper()} on {p['mmsOnset']:.2f} v {p['mmsVowel']:.2f}-{p['mmsVowelEnd']:.2f}  nuc {n0}-{n1} "
              f"({p['nucleusDur'] * 1000:4.0f} ms) f0 {p.get('f0Median', 0) or 0:5.1f} vP {p['mmsVowelP']:.2f}{flag}")
    neg = [e for e in ev if e["llrWithMinusWithout"] < 0]
    print(f"inherent 'a': {len(ev)} aksharas, aligner prefers NO vowel for {len(neg)}: {[(e['k'], e['text'], round(e['llrWithMinusWithout'], 1)) for e in neg]}")
    print("wrote", path)


if __name__ == "__main__":
    main()
