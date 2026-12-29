"""
fe_03_decode_full.py -- decode the whole recording in overlapping windows, save every window's
Sanskrit-slice log-probabilities, and stitch them into ONE continuous emission matrix.

Window choice (measured by fe_02_window_study.py, see MSV notes/02-frontend.md): 12 s windows,
2 s hop (10 s overlap). Stitch rule = fe_common.stitch_windows: each window contributes only its
central region. The cut inside every overlap is the frame nearest the overlap midpoint (at most
12 frames = 0.48 s away) at which BOTH windows' greedy output is blank for 2 frames either side,
so a cut never lands on a token spike; every kept frame is >= 4.5 s from both window edges,
except at the very start / end of the file.

Outputs (all under MSV_ROOT/asr):
  msv_windows_lp257.f16.npy     float16 [n_windows, T_w, 257]  per-window log-probs (local columns:
                                0 = blank, 1..256 = Sanskrit piece id + 1), log_softmax over those 257
  msv_windows_index.json        per window: index, startSample, startFrame, nFrames, keptFromFrame,
                                keptToFrame (absolute, exclusive)
  msv_emissions_lp257.f16.npy   float16 [T_total, 257]  the stitched emission matrix
  msv_sa_mass.f16.npy           float16 [T_total]  full-vocab probability mass on the 257 columns
  msv_emissions_meta.json       stride, shapes, window parameters, device, CPU cross-check result
  msv_vocab.json                {"columns": [piece for local column 0..256], "blank": 0, ...}

Usage:  python fe_03_decode_full.py [--window-s 12 --hop-s 2 --device mps] [--verify-cpu] [--placement-check]
        --verify-cpu       decode every window again on CPU and compare with the MPS result (about 5 min)
        --placement-check  decode the file again with the grid shifted by half a hop; report how much the stitched decode changes
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np
import soundfile as sf

import fe_common as C

STRIDE = 640  # samples per output frame (measured by fe_01_probe.py)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--window-s", type=float, default=12.0)
    ap.add_argument("--hop-s", type=float, default=2.0)
    ap.add_argument("--device", default="mps")
    ap.add_argument("--verify-cpu", action="store_true", help="also decode every window on CPU and compare")
    ap.add_argument("--placement-check", action="store_true",
                    help="also decode the whole file with the window grid shifted by half a hop and compare the stitched decodes")
    a = ap.parse_args()

    W = int(round(a.window_s * C.SR / STRIDE)) * STRIDE
    H = int(round(a.hop_s * C.SR / STRIDE)) * STRIDE
    f = sf.SoundFile(C.WAV_16K)
    total = f.frames
    assert f.samplerate == C.SR and f.channels == 1
    assert total % STRIDE == 0, "file length is not a multiple of the frame stride; adjust the last-window logic"
    T_total = total // STRIDE

    starts = list(range(0, total - W + 1, H))
    if starts[-1] + W < total:
        starts.append(total - W)          # last window ends exactly at the end of the file
    print(f"window {W / C.SR:g} s, hop {H / C.SR:g} s, {len(starts)} windows, {T_total} output frames, device {a.device}", flush=True)

    model, info, sub = C.load_model(a.device)
    vocab = C.vocab_pieces(sub, info)

    def run(device: str, mdl, starts=starts):
        lps, masses = [], []
        t0 = time.time()
        for i, s in enumerate(starts):
            f.seek(s)
            lp, mass, n, _raw = C.sa_logprobs(mdl, info, f.read(W, dtype="float32"), device)
            assert n == W // STRIDE, (n, W // STRIDE)
            lps.append(lp)
            masses.append(mass)
            if i % 100 == 0:
                print(f"  [{device}] window {i}/{len(starts)}  {time.time() - t0:.1f} s", flush=True)
        return lps, masses, time.time() - t0

    lps, masses, secs = run(a.device, model)
    print(f"decoded {len(starts)} windows in {secs:.1f} s (audio {len(starts) * W / C.SR:.0f} s; RTF {secs / (len(starts) * W / C.SR):.4f})")

    wins = [(s // STRIDE, lp) for s, lp in zip(starts, lps)]
    seam_info: dict = {}
    first, st, cuts, stm = C.stitch_windows(wins, masses, safe_seam=True, info=seam_info)
    _, st_mid, _, _ = C.stitch_windows(wins, safe_seam=False)
    seam_info["greedyTokens_safeSeam"] = len(C.collapse(C.greedy_ids(st)))
    seam_info["greedyTokens_plainMidpoint"] = len(C.collapse(C.greedy_ids(st_mid)))
    # seam audit: in a +-6 frame neighbourhood of every cut, do the two windows give the same greedy tokens,
    # and does the stitched matrix reproduce them?
    def audit(stitched: np.ndarray, cut_list: list[int]) -> dict:
        ids_s = C.greedy_ids(stitched)
        res = {"bothWindowsAgree_stitchedSame": 0, "bothWindowsAgree_stitchedDiffers": 0, "windowsDisagree": 0}
        for i, c in enumerate(cut_list):
            s1, s2 = wins[i][0], wins[i + 1][0]
            lo, hi = max(c - 6, s2), min(c + 6, s1 + wins[i][1].shape[0])
            ta = [x[0] for x in C.collapse(C.greedy_ids(wins[i][1][lo - s1: hi - s1]))]
            tb = [x[0] for x in C.collapse(C.greedy_ids(wins[i + 1][1][lo - s2: hi - s2]))]
            ts = [x[0] for x in C.collapse(ids_s[lo:hi])]
            if ta != tb:
                res["windowsDisagree"] += 1
            elif ts == ta:
                res["bothWindowsAgree_stitchedSame"] += 1
            else:
                res["bothWindowsAgree_stitchedDiffers"] += 1
        return res

    _, _, cuts_mid, _ = C.stitch_windows(wins, safe_seam=False)
    seam_info["audit_safeSeam"] = audit(st, cuts)
    seam_info["audit_plainMidpoint"] = audit(st_mid, cuts_mid)
    print("SEAMS", json.dumps(seam_info))
    assert first == 0 and st.shape == (T_total, 257), (first, st.shape)
    kept_from = [0] + cuts
    kept_to = cuts + [T_total]

    os.makedirs(C.ASR_DIR, exist_ok=True)
    np.save(os.path.join(C.ASR_DIR, "msv_windows_lp257.f16.npy"), np.stack(lps).astype(np.float16))
    json.dump({"windowSamples": W, "hopSamples": H, "strideSamples": STRIDE, "sampleRate": C.SR,
               "windows": [{"index": i, "startSample": s, "startFrame": s // STRIDE, "nFrames": W // STRIDE,
                            "keptFromFrame": kept_from[i], "keptToFrame": kept_to[i]} for i, s in enumerate(starts)]},
              open(os.path.join(C.ASR_DIR, "msv_windows_index.json"), "w"), indent=0)
    st16 = st.astype(np.float16)
    np.save(os.path.join(C.ASR_DIR, "msv_emissions_lp257.f16.npy"), st16)
    np.save(os.path.join(C.ASR_DIR, "msv_sa_mass.f16.npy"), stm.astype(np.float16))
    json.dump({"columns": vocab, "blank": 0, "wordStartMarker": "▁",
               "note": "local column c>=1 is Sanskrit sub-tokenizer piece id c-1 (full-model output column 4096 + c - 1); column 0 is the CTC blank (full-model column 5632)",
               "saOffsetInFullModel": info["sa_offset"], "saWidth": info["sa_width"], "blankIdInFullModel": info["blank_id"]},
              open(os.path.join(C.ASR_DIR, "msv_vocab.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)

    # float16 round-trip check: does the saved matrix give the same greedy path?
    rt = st16.astype(np.float32)
    f16_same = int((rt.argmax(1) != st.argmax(1)).sum())
    rowsum = np.exp(rt.astype(np.float64)).sum(1)

    meta = {
        "audio": C.WAV_16K, "audioSamples": int(total), "sampleRate": C.SR, "durationS": total / C.SR,
        "strideSamples": STRIDE, "frameStrideS": STRIDE / C.SR, "frameStrideMs": 1000.0 * STRIDE / C.SR,
        "frameTimeConvention": "frame j is nominally centred at j * frameStrideS seconds from the start of the file",
        "nFrames": int(T_total), "nColumns": 257, "dtype": "float16 log-probabilities (natural log), log_softmax over blank + Sanskrit slice",
        "windowS": W / C.SR, "hopS": H / C.SR, "overlapS": (W - H) / C.SR, "nWindows": len(starts),
        "stitch": "central region of each window; cut near the midpoint of each overlap, moved by <= 12 frames to a place where both windows are greedy-blank for 2 frames on each side (fe_common.stitch_windows, safe_seam=True)",
        "seams": seam_info,
        "device": a.device, "decodeSeconds": round(secs, 1),
        "model": {k: v for k, v in info.items() if k != "sa_columns"},
        "float16": {"greedyFramesChangedByFloat16": f16_same, "rowProbSumMin": float(rowsum.min()), "rowProbSumMax": float(rowsum.max()),
                    "minLogProb": float(rt.min())},
        "blankFraction": float((st.argmax(1) == 0).mean()),
        "meanSaMass": float(stm.mean()),
    }

    if a.placement_check:
        # same window length and hop, grid shifted by half a hop (first window still starts at 0, last ends at the file end)
        off = (H // 2 // STRIDE) * STRIDE
        starts2 = sorted(set([0] + list(range(off, total - W + 1, H)) + [total - W]))
        lps2, _m2, _s2 = run(a.device, model, starts2)
        _, st2, _, _ = C.stitch_windows([(s // STRIDE, lp) for s, lp in zip(starts2, lps2)])
        t1, t2 = C.decode_text(st, vocab), C.decode_text(st2, vocab)
        a1, a2 = C.akshara_list(t1), C.akshara_list(t2)
        blocks = {}
        for b in range(0, T_total, 7500):           # 5-minute blocks
            x1 = C.akshara_list(C.decode_text(st[b: b + 7500], vocab))
            x2 = C.akshara_list(C.decode_text(st2[b: b + 7500], vocab))
            blocks[f"{b * STRIDE / C.SR / 60:.0f}-{min(T_total, b + 7500) * STRIDE / C.SR / 60:.0f}min"] = round(C.norm_edit(x1, x2), 4)
        meta["placementCheck"] = {
            "what": "whole file decoded twice: window grid at 0 vs shifted by half a hop; stitched greedy decodes compared",
            "gridShiftS": off / C.SR, "nAksharas": [len(a1), len(a2)],
            "aksharaEditDistanceOverMaxLen": C.norm_edit(a1, a2),
            "charEditDistanceOverMaxLen": C.norm_edit(list(t1.replace(" ", "")), list(t2.replace(" ", ""))),
            "greedyFrameAgreement": float((st.argmax(1) == st2.argmax(1)).mean()),
            "aksharaDistanceBy5MinBlock": blocks,
        }
        print("PLACEMENT CHECK", json.dumps(meta["placementCheck"]))

    if a.verify_cpu and a.device != "cpu":
        cpu_model, _, _ = C.load_model("cpu")
        lps_c, _m, secs_c = run("cpu", cpu_model)
        _, st_c, _, _ = C.stitch_windows([(s // STRIDE, lp) for s, lp in zip(starts, lps_c)])
        A = np.stack(lps); B = np.stack(lps_c)
        meta["cpuCrossCheck"] = {
            "cpuDecodeSeconds": round(secs_c, 1),
            "allWindows_maxAbsLogProbDiff": float(np.abs(A - B).max()),
            "allWindows_maxAbsProbDiff": float(np.abs(np.exp(A) - np.exp(B)).max()),
            "allWindows_argmaxFramesDiffering": int((A.argmax(2) != B.argmax(2)).sum()),
            "allWindows_framesCompared": int(A.shape[0] * A.shape[1]),
            "stitched_argmaxFramesDiffering": int((st.argmax(1) != st_c.argmax(1)).sum()),
            "stitched_textIdentical": C.decode_text(st, vocab) == C.decode_text(st_c, vocab),
        }
        print("CPU CROSS-CHECK", json.dumps(meta["cpuCrossCheck"]))

    json.dump(meta, open(os.path.join(C.ASR_DIR, "msv_emissions_meta.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: meta[k] for k in ("nFrames", "frameStrideMs", "windowS", "hopS", "nWindows", "blankFraction", "meanSaMass", "float16")}))
    print("wrote outputs under", C.ASR_DIR)


if __name__ == "__main__":
    main()
