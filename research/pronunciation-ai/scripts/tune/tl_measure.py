"""
tl_measure.py -- measurements on tune-layer outputs. NOTHING here judges how a clip sounds.

For each rendered clip (WAV + the JSON log tl_engine.py wrote next to it) and its base speech clip:

  pitch       cents error between the achieved F0 and the target note over the vowel nuclei.
              Per nucleus: median F0 of the middle 60 % of the planned output nucleus. Two trackers:
              Praat autocorrelation (the same family the PSOLA analysis uses) and librosa pYIN (independent).
  duration    (a) planned: how far the engine's own plan is from the spec's slots (from the log);
              (b) achieved: the OUTPUT is force-aligned again (MMS_FA + nucleus search, tl_align.py) and its
                  vowel-onset-to-vowel-onset intervals are compared with the spec's slots (20 ms aligner frames).
  asr         Su-srota CTC greedy transcript of base and output; akshara error rate and CER against the app
              text. LABEL: asr-only. The model has no licence -> local measurement only. An ASR trained on
              recitation is not a listener; a change here says "the recogniser was confused", nothing more.
  inherent-a  for each akshara with the unwritten 'a': aligner log-likelihood with the vowel minus without it
              (tl_align.inherent_vowel_evidence), base versus output; plus whether a nucleus was found.
  artefacts   clipping (samples at or over full scale before the level gain, from the log; and in the file),
              voicing flips (output frame voiced/unvoiced differs from the source frame it came from),
              spectral jumps at joins (5 ms log-mel change at nucleus edges and pause edges, output minus source),
              sample jumps (largest |x[n]-x[n-1]|), HNR in the nuclei, share of "static" nucleus frames
              (frame-to-frame spectral change below the 5th percentile of the source's nuclei), and how even
              the nucleus levels are.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I tl_measure.py --out-wav <a.wav> [<b.wav> ...] [--no-asr] [--json <metrics.json>]
  python -I tl_measure.py --base-only <base.wav> --sloka <id>          # measures of a base clip alone
"""
from __future__ import annotations

import argparse
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_align as A  # noqa: E402
import tl_common as C  # noqa: E402

_ASR = {}


# ---------------------------------------------------------------------------------------------
# ASR (asr-only measurements)
# ---------------------------------------------------------------------------------------------

def asr_model():
    if "m" not in _ASR:
        import logging

        logging.disable(logging.WARNING)
        import ctc_only_generic as G  # scripts/mac (read-only import)

        m, info = G.load_ctc_only(C.SUSROTA_NEMO)
        _ASR.update(m=m, info=info, G=G)
    return _ASR["m"], _ASR["info"], _ASR["G"]


def asr_transcribe(x: np.ndarray, sr: int) -> str:
    import torch

    m, info, G = asr_model()
    y = C.resample(x, sr, 16_000).astype(np.float32)
    with torch.no_grad():
        lp, _, _ = m.forward(input_signal=torch.tensor(y).unsqueeze(0), input_signal_length=torch.tensor([len(y)]))
    return G.greedy_decode(m, info, lp[0].cpu().numpy())


_LEN_NEUTRAL = str.maketrans({"ा": "", "ी": "ि", "ू": "ु", "ॄ": "ृ", "आ": "अ", "ई": "इ", "ऊ": "उ"})


def akshara_error(ref_text: str, hyp_text: str) -> dict:
    """Akshara error rate (Levenshtein over orthographic aksharas / reference aksharas), CER, and the same
    akshara error rate after removing the short/long distinction of a, i, u on both sides ("aerNoLength"):
    a stretched short vowel that the recogniser writes long is then not counted."""
    import common_text as CT  # scripts/ (read-only import)

    def count(r_txt, h_txt):
        ref = CT.segment_aksharas(CT.canonicalise_for_alignment(r_txt))
        hyp = CT.segment_aksharas(CT.canonicalise_for_alignment(h_txt))
        pairs = CT.align(ref, hyp)
        sub = sum(1 for a, b in pairs if a is not None and b is not None and a != b)
        dele = sum(1 for a, b in pairs if b is None)
        ins = sum(1 for a, b in pairs if a is None)
        return ref, pairs, sub, dele, ins

    ref, pairs, sub, dele, ins = count(ref_text, hyp_text)
    _, _, s2, d2, i2 = count(ref_text.translate(_LEN_NEUTRAL), hyp_text.translate(_LEN_NEUTRAL))
    return {"nRef": len(ref), "sub": sub, "del": dele, "ins": ins, "aer": (sub + dele + ins) / max(len(ref), 1),
            "aerNoLength": (s2 + d2 + i2) / max(len(ref), 1),
            "cer": CT.char_error_rate(CT.canonicalise_for_alignment(ref_text), CT.canonicalise_for_alignment(hyp_text)),
            "wrong": [(a, b) for a, b in pairs if a != b]}


# ---------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------

def hnr_track(x, sr, t):
    import parselmouth

    snd = parselmouth.Sound(x, sampling_frequency=sr)
    h = snd.to_harmonicity_cc(time_step=A.FRAME_S, minimum_pitch=60.0)
    v = np.array([h.get_value(tt) for tt in t])
    return np.where(np.isnan(v) | (v < -100), np.nan, v)


def pyin_track(x, sr, fmin=55.0, fmax=400.0):
    import librosa

    hop = int(round(sr * 0.010))
    f0, vflag, _ = librosa.pyin(x.astype(np.float32), fmin=fmin, fmax=fmax, sr=sr, frame_length=2048, hop_length=hop)
    return np.arange(len(f0)) * hop / sr, np.where(vflag, f0, np.nan)


def mfcc_track(x, sr):
    """13 mel-cepstral coefficients (c1..c13) every 5 ms, for a smoothed-envelope distance."""
    import librosa

    hop = int(round(sr * A.FRAME_S))
    wl = int(round(sr * 0.025))
    nfft = int(2 ** np.ceil(np.log2(wl)))
    S = librosa.feature.melspectrogram(y=x.astype(np.float32), sr=sr, n_fft=nfft, win_length=wl, hop_length=hop,
                                       n_mels=40, fmin=80, fmax=min(8000, sr / 2), power=2.0)
    mf = librosa.feature.mfcc(S=librosa.power_to_db(S, top_db=80.0), n_mfcc=14)[1:]
    return np.arange(mf.shape[1]) * hop / sr, mf


def mcd_db(a: np.ndarray, b: np.ndarray) -> float:
    """Mel-cepstral distortion (dB) between two mean cepstra (librosa's dB-scaled, ortho-DCT cepstra)."""
    return float(np.sqrt(2.0 * np.sum((a - b) ** 2)) / np.sqrt(40.0) * 1.0)


def final_out_time(log: dict):
    """Function source time -> final output time (after pause insertion)."""
    tm = log["timeMap"]
    src = np.arange(len(tm["outT"])) * tm["stepS"]
    out = np.array(tm["outT"])
    ins = [(p["srcT"], p["seconds"]) for p in log.get("insertedPauses", [])]

    def f(ts):
        ts = np.asarray(ts, dtype=float)
        T = np.interp(ts, src, out)
        for s, secs in ins:
            T = T + np.where(ts >= s, secs, 0.0)
        return T

    def inv(Tq):
        Tq = np.asarray(Tq, dtype=float)
        grid = np.arange(0, src[-1] + 1e-9, 0.001)
        return np.interp(Tq, f(grid), grid)

    return f, inv, ins


# ---------------------------------------------------------------------------------------------
# one clip
# ---------------------------------------------------------------------------------------------

def measure_base(x, sr, sloka, with_asr=True) -> dict:
    ali = A.align_clip(x, sr, sloka["aks"])
    ev = A.inherent_vowel_evidence(ali["emissions"], sloka["aks"])
    out = {"alignment": {k: ali["summary"][k] for k in ("nAksharas", "nPass", "nVoiced", "nLong", "nLoud", "nBounded",
                                                        "nEnergyPeak", "meanTokenPosterior", "viterbiLogProb")},
           "inherentVowel": summarise_inherent(ev, ali)}
    if with_asr:
        hyp = asr_transcribe(x, sr)
        out["asr"] = {"hyp": hyp, **akshara_error(sloka["text"], hyp)}
    return out, ali, ev


def summarise_inherent(ev: list[dict], ali: dict) -> dict:
    per = ali["aksharas"]
    llr = np.array([e["llrWithMinusWithout"] for e in ev])
    found = [bool(per[e["k"]]["pass"]) for e in ev]
    return {"n": len(ev), "alignerPrefersVowel": int((llr > 0).sum()), "llrMedian": C.r(np.median(llr), 2),
            "llrMin": C.r(np.min(llr), 2), "nucleusFound": int(sum(found)),
            "negative": [{"k": e["k"], "text": e["text"], "llr": C.r(e["llrWithMinusWithout"], 2)} for e in ev if e["llrWithMinusWithout"] <= 0]}


def measure_output(out_wav: str, with_asr: bool = True, base_cache: dict | None = None) -> dict:
    log = C.load_json(os.path.splitext(out_wav)[0] + ".json")
    base_wav = log["input"]["wav"]
    sloka = C.load_sloka(log["sloka"]["id"]) if log["sloka"]["id"] in C.TEST_SLOKAS else C.sloka_from_text(log["sloka"]["text"], log["sloka"]["id"])
    y, sr = C.read_wav_mono(out_wav)
    base_cache = base_cache if base_cache is not None else {}
    if base_wav not in base_cache:
        x, srx = C.read_wav_mono(base_wav)
        bm, bali, bev = measure_base(x, srx, sloka, with_asr)
        base_cache[base_wav] = (x, srx, bm, bali, bev, hnr_track(x, srx, bali["tracks"]["t"]))
    x, srx, bm, bali, bev, bhnr = base_cache[base_wav]
    tonic = log["settings"]["tonic_hz_used"]
    book = log["aksharas"]
    f_out, f_src, ins = final_out_time(log)

    # ---- tracks of the output
    tr = A.acoustic_tracks(y, sr)
    t, f0 = tr["t"], tr["f0"]
    hn = hnr_track(y, sr, t)
    tp, f0p = pyin_track(y, sr)

    # ---- pitch adherence
    rows = []
    frame_err = []
    for b in book:
        if b.get("outN0") is None:
            continue
        d = b["outN1"] - b["outN0"]
        lo, hi = b["outN0"] + 0.2 * d, b["outN1"] - 0.2 * d
        m = (t >= lo) & (t <= hi) & (f0 > 0)
        mp = (tp >= lo) & (tp <= hi) & ~np.isnan(f0p)
        row = {"k": b["k"], "text": b["text"], "targetCents": b["targetCents"], "nFrames": int(m.sum())}
        if m.sum() >= 2:
            c = 1200 * np.log2(f0[m] / tonic)
            row["praatCents"] = float(np.median(c))
            row["errPraat"] = row["praatCents"] - b["targetCents"]
            frame_err.extend((c - b["targetCents"]).tolist())
        if mp.sum() >= 2:
            row["pyinCents"] = float(np.median(1200 * np.log2(f0p[mp] / tonic)))
            row["errPyin"] = row["pyinCents"] - b["targetCents"]
        rows.append(row)
    ep = np.array([r["errPraat"] for r in rows if "errPraat" in r])
    ey = np.array([r["errPyin"] for r in rows if "errPyin" in r])
    pitch = {"nNuclei": len(rows), "nMeasuredPraat": int(ep.size), "rmsCentsPraat": C.r(C.rms(ep), 1),
             "medianAbsCentsPraat": C.r(np.median(np.abs(ep)), 1) if ep.size else None,
             "within25CentsPraat": int((np.abs(ep) <= 25).sum()), "within50CentsPraat": int((np.abs(ep) <= 50).sum()),
             "worstPraat": sorted([(r["text"], round(r["errPraat"])) for r in rows if "errPraat" in r], key=lambda z: -abs(z[1]))[:4],
             "frameRmsCentsPraat": C.r(C.rms(np.array(frame_err)), 1), "nFramesPraat": len(frame_err),
             "nMeasuredPyin": int(ey.size), "rmsCentsPyin": C.r(C.rms(ey), 1),
             "medianAbsCentsPyin": C.r(np.median(np.abs(ey)), 1) if ey.size else None,
             "within50CentsPyin": int((np.abs(ey) <= 50).sum())}

    # ---- duration adherence
    planned = np.array([b["slotErrorS"] for b in book if "slotErrorS" in b])
    oali = A.align_clip(y, sr, sloka["aks"])
    oper = oali["aksharas"]
    onset_err, slot_err = [], []
    valid = [b for b in book if b.get("outN0") is not None]
    for b in valid:
        o = oper[b["k"]]
        if o["n0"] is not None:
            onset_err.append(o["n0"] - b["outN0"])
    for b0, b1 in zip(valid[:-1], valid[1:]):
        if b0["pauseOutS"] > 0 or b1["k"] != b0["k"] + 1:
            continue                      # intervals across a pause are not slots
        o0, o1 = oper[b0["k"]], oper[b1["k"]]
        if o0["n0"] is None or o1["n0"] is None:
            continue
        slot_err.append((o1["n0"] - o0["n0"]) - b0["slotS"])
    onset_err, slot_err = np.array(onset_err), np.array(slot_err)
    # laghu/guru ratio as realised (re-aligned onsets), non-final slots only
    lag = [oper[b1["k"]]["n0"] - oper[b0["k"]]["n0"] for b0, b1 in zip(valid[:-1], valid[1:])
           if b0["pauseOutS"] == 0 and b1["k"] == b0["k"] + 1 and not b0["boundary"] and b0["weight"] == "laghu"
           and oper[b0["k"]]["n0"] is not None and oper[b1["k"]]["n0"] is not None]
    gur = [oper[b1["k"]]["n0"] - oper[b0["k"]]["n0"] for b0, b1 in zip(valid[:-1], valid[1:])
           if b0["pauseOutS"] == 0 and b1["k"] == b0["k"] + 1 and not b0["boundary"] and b0["weight"] == "guru"
           and oper[b0["k"]]["n0"] is not None and oper[b1["k"]]["n0"] is not None]
    duration = {"plannedSlotErrorRmsMs": C.r(1000 * C.rms(planned), 1), "plannedSlotErrorMaxMs": C.r(1000 * np.max(np.abs(planned)), 1),
                "nSlotsPlanned": int(planned.size),
                "realignedOnsetErrorMedianAbsMs": C.r(1000 * np.median(np.abs(onset_err)), 1) if onset_err.size else None,
                "realignedOnsetErrorP90AbsMs": C.r(1000 * np.percentile(np.abs(onset_err), 90), 1) if onset_err.size else None,
                "nOnsets": int(onset_err.size),
                "realignedSlotErrorRmsMs": C.r(1000 * C.rms(slot_err), 1), "realignedSlotErrorMedianAbsMs": C.r(1000 * np.median(np.abs(slot_err)), 1) if slot_err.size else None,
                "nSlotsRealigned": int(slot_err.size),
                "realisedLaghuMedianS": C.r(np.median(lag), 3) if lag else None, "realisedGuruMedianS": C.r(np.median(gur), 3) if gur else None,
                "realisedGuruLaghuRatio": C.r(np.median(gur) / np.median(lag), 2) if lag and gur else None,
                "nLaghu": len(lag), "nGuru": len(gur),
                "outputAlignment": {k: oali["summary"][k] for k in ("nPass", "nAksharas", "meanTokenPosterior")}}

    # ---- ASR and inherent vowel
    asr = None
    if with_asr:
        hyp = asr_transcribe(y, sr)
        asr = {"label": "asr-only", "base": {k: bm["asr"][k] for k in ("hyp", "aer", "aerNoLength", "cer", "sub", "del", "ins", "nRef")},
               "output": {"hyp": hyp, **{k: v for k, v in akshara_error(sloka["text"], hyp).items()}}}
        asr["aerDelta"] = asr["output"]["aer"] - asr["base"]["aer"]
        asr["aerNoLengthDelta"] = asr["output"]["aerNoLength"] - asr["base"]["aerNoLength"]
    oev = A.inherent_vowel_evidence(oali["emissions"], sloka["aks"])
    inh = {"base": bm["inherentVowel"], "output": summarise_inherent(oev, oali)}

    # ---- artefacts
    bt, bf0 = bali["tracks"]["t"], bali["tracks"]["f0"]
    ts = f_src(t)                                  # source time of every output frame
    in_ins = np.zeros(len(t), dtype=bool)
    for s, secs in ins:
        T0 = float(f_out(s)) - secs
        in_ins |= (t >= T0) & (t < T0 + secs)
    bi = np.clip(np.round(ts / A.FRAME_S - 0.5).astype(int), 0, len(bt) - 1)
    src_v, out_v = bf0[bi] > 0, f0 > 0
    ok = ~in_ins & (ts < bt[-1])
    flips_vu = int((src_v & ~out_v & ok).sum())
    flips_uv = int((~src_v & out_v & ok).sum())
    # joins: nucleus edges and pause edges
    bflux1, oflux1 = bali["tracks"]["flux1"], tr["flux1"]
    excess = []
    for b in valid:
        for src_t, out_t in ((b["srcN0"], b["outN0"]), (b["srcN1"], b["outN1"])):
            mo = (t >= out_t - 0.015) & (t <= out_t + 0.015)
            ms = (bt >= src_t - 0.015) & (bt <= src_t + 0.015)
            if mo.any() and ms.any():
                excess.append(float(oflux1[mo].max() - bflux1[ms].max()))
    excess = np.array(excess)
    # nuclei: HNR, static frames, level
    b_nuc = np.zeros(len(bt), dtype=bool)
    for b in valid:
        b_nuc |= (bt >= b["srcN0"]) & (bt <= b["srcN1"])
    o_nuc = np.zeros(len(t), dtype=bool)
    lv_out, lv_src = [], []
    for b in valid:
        m = (t >= b["outN0"]) & (t <= b["outN1"])
        o_nuc |= m
        if m.any():
            lv_out.append(10 * np.log10(np.mean(10 ** (tr["band_db"][m] / 10))))
        ms = (bt >= b["srcN0"]) & (bt <= b["srcN1"])
        if ms.any():
            lv_src.append(10 * np.log10(np.mean(10 ** (bali["tracks"]["band_db"][ms] / 10))))
    # smoothed spectral envelope of each nucleus, output versus source (middle 60 % of both)
    if "mfcc" not in base_cache:
        base_cache["mfcc"] = {}
    if base_wav not in base_cache["mfcc"]:
        base_cache["mfcc"][base_wav] = mfcc_track(x, srx)
    mt_s, mf_s = base_cache["mfcc"][base_wav]
    mt_o, mf_o = mfcc_track(y, sr)
    mcd = []
    for b in valid:
        ds, do = b["srcN1"] - b["srcN0"], b["outN1"] - b["outN0"]
        ms_ = (mt_s >= b["srcN0"] + 0.2 * ds) & (mt_s <= b["srcN1"] - 0.2 * ds)
        mo_ = (mt_o >= b["outN0"] + 0.2 * do) & (mt_o <= b["outN1"] - 0.2 * do)
        if ms_.any() and mo_.any():
            mcd.append(mcd_db(mf_s[:, ms_].mean(1), mf_o[:, mo_].mean(1)))
    thr = np.percentile(bflux1[b_nuc], 5)
    dy = np.abs(np.diff(y))
    artefacts = {
        "clipping": {"samplesAtOrOverFullScaleBeforeGain": log["output"]["samplesAtOrOverFullScaleBeforeGain"],
                     "rawPeakBeforeGain": log["output"]["rawPeak"], "filePeak": C.r(np.max(np.abs(y)), 4),
                     "fileSamplesAtFullScale": int((np.abs(y) >= 0.999).sum())},
        "voicing": {"framesCompared": int(ok.sum()), "voicedToUnvoiced": flips_vu, "unvoicedToVoiced": flips_uv,
                    "flipShare": C.r((flips_vu + flips_uv) / max(int(ok.sum()), 1), 4),
                    "voicedToUnvoicedShareOfSourceVoiced": C.r(flips_vu / max(int((src_v & ok).sum()), 1), 4)},
        "joins": {"n": int(excess.size), "fluxExcessMedian": C.r(np.median(excess), 2), "fluxExcessP90": C.r(np.percentile(excess, 90), 2),
                  "fluxExcessMax": C.r(np.max(excess), 2), "nExcessOver3": int((excess > 3.0).sum()),
                  "unit": "dB of mean absolute 5-ms log-mel change, output minus source, max within +-15 ms of each nucleus edge"},
        "sampleJumpMax": C.r(dy.max(), 4), "sampleJumpMaxSource": C.r(np.abs(np.diff(x)).max(), 4),
        "hnrNucleiMedianDb": {"source": C.r(np.nanmedian(bhnr[b_nuc]), 1), "output": C.r(np.nanmedian(hn[o_nuc]), 1)},
        "nucleusEnvelopeDistance": {"medianDb": C.r(np.median(mcd), 2), "p90Db": C.r(np.percentile(mcd, 90), 2), "n": len(mcd),
                                    "unit": "distance between mean 13-coefficient mel cepstra of the nucleus, output vs source (dB-scaled cepstra; relative indicator)"},
        "staticNucleusFrameShare": {"source": 0.05, "output": C.r(float((oflux1[o_nuc] < thr).mean()), 3),
                                    "threshold": C.r(thr, 3)},
        "nucleusLevelSdDb": {"source": C.r(np.std(lv_src), 2), "output": C.r(np.std(lv_out), 2)},
        "nucleusLevelRangeDb": {"source": C.r(np.ptp(lv_src), 1), "output": C.r(np.ptp(lv_out), 1)},
    }
    return {"wav": os.path.abspath(out_wav), "base": base_wav, "sloka": sloka["id"], "spec": log["spec"]["id"],
            "backend": log["settings"]["backend"], "seconds": log["output"]["seconds"],
            "engineSummary": log["summary"], "pitch": pitch, "duration": duration, "asr": asr, "inherentVowel": inh,
            "artefacts": artefacts, "pitchRows": rows}


def one_line(m: dict) -> str:
    p, d, a = m["pitch"], m["duration"], m["artefacts"]
    asr = m["asr"]
    s = (f"{os.path.basename(m['wav']):58s} {m['seconds']:6.2f}s  pitch rms {p['rmsCentsPraat']} c (pyin {p['rmsCentsPyin']}) "
         f"in50 {p['within50CentsPraat']}/{p['nMeasuredPraat']}  slot rms {d['realignedSlotErrorRmsMs']} ms  G/L {d['realisedGuruLaghuRatio']}  ")
    if asr:
        s += f"AER {asr['base']['aer']:.3f}->{asr['output']['aer']:.3f} (no-length {asr['base']['aerNoLength']:.3f}->{asr['output']['aerNoLength']:.3f})  "
    s += (f"a+ {m['inherentVowel']['base']['alignerPrefersVowel']}->{m['inherentVowel']['output']['alignerPrefersVowel']}/{m['inherentVowel']['base']['n']}  "
          f"flip {a['voicing']['flipShare']}  HNR {a['hnrNucleiMedianDb']['source']}->{a['hnrNucleiMedianDb']['output']}  "
          f"static {a['staticNucleusFrameShare']['output']}  env {a['nucleusEnvelopeDistance']['medianDb']}  joins>3: {a['joins']['nExcessOver3']}/{a['joins']['n']}")
    return s


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-wav", nargs="*", default=[])
    ap.add_argument("--base-only")
    ap.add_argument("--sloka", choices=C.TEST_SLOKAS)
    ap.add_argument("--no-asr", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    C.ensure_dirs()
    res = []
    if a.base_only:
        x, sr = C.read_wav_mono(a.base_only)
        bm, _, _ = measure_base(x, sr, C.load_sloka(a.sloka), not a.no_asr)
        print(C.json.dumps(bm, ensure_ascii=False, indent=1))
        res.append({"base": a.base_only, **bm})
    cache = {}
    for w in a.out_wav:
        m = measure_output(w, with_asr=not a.no_asr, base_cache=cache)
        res.append(m)
        print(one_line(m), flush=True)
    if a.json:
        C.dump_json(res, a.json)
        print("wrote", a.json)


if __name__ == "__main__":
    main()
