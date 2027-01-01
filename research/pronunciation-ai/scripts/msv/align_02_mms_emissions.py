"""
align_02_mms_emissions.py -- MSV study, ALIGNMENT stage: emissions of the second, independent aligner.

Runs torchaudio.pipelines.MMS_FA (wav2vec2, CTC over 28 romanised characters, one frame per
320 samples = 20 ms) over the whole 16 kHz recording in overlapping windows and stitches the
central parts into ONE matrix, so that every later forced-alignment / hypothesis test is a cheap
slice of a file on disk and never needs the model again.

LICENCE NOTE: the MMS_FA weights are CC-BY-NC 4.0. Local research only. Nothing derived from them
is shipped; the emission matrix stays under MSV_ROOT/align.

Frame convention written to the meta file:
    frame j of the stitched matrix covers samples [320*j, 320*j + 400)  ->  [j*0.02 s, j*0.02 s + 0.025 s)
    column 0 = CTC blank '-', columns 1..27 = the bundle's own labels (saved in the meta file)
    (the bundle's optional star column is NOT saved)

Usage:
    source /Users/bodas/SlokaSteps/ml/env.sh
    python -I align_02_mms_emissions.py [--device mps|cpu] [--window-s 20] [--hop-s 10] [--verify-cpu 3]
    python -I align_02_mms_emissions.py --offset-s 5 --tag _shift5 --verify-cpu 0     # second grid, for the placement check

Outputs (MSV_ROOT/align):
    mms_emissions_lp28.f16.npy   float16 [T, 28] log-probabilities
    mms_emissions_meta.json      window grid, labels, overlap-agreement audit, cpu cross-check
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
ML_ROOT = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
MSV_ROOT = os.path.join(ML_ROOT, "msv")
ALIGN_DIR = os.path.join(MSV_ROOT, "align")
WAV_16K = os.path.join(MSV_ROOT, "audio", "msv_16k_mono.wav")
SR = 16_000
STRIDE = 320          # wav2vec2 feature-extractor stride (5*2*2*2*2*2*2)
RECEPTIVE = 400       # samples seen by one frame of the convolutional front end


def n_frames(n_samples: int) -> int:
    return (n_samples - RECEPTIVE) // STRIDE + 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="mps")
    ap.add_argument("--window-s", type=float, default=20.0)
    ap.add_argument("--hop-s", type=float, default=10.0)
    ap.add_argument("--verify-cpu", type=int, default=3, help="number of windows to re-run on CPU (0 = skip)")
    ap.add_argument("--offset-s", type=float, default=0.0, help="shift the window grid by this much (placement check)")
    ap.add_argument("--tag", default="", help="suffix for the output files, e.g. _shift5")
    args = ap.parse_args()

    import soundfile as sf
    import torch
    import torchaudio

    wav, sr = sf.read(WAV_16K, dtype="float32")
    assert sr == SR and wav.ndim == 1
    N = len(wav)
    T_total = n_frames(N)
    win = int(round(args.window_s * SR))
    hop = int(round(args.hop_s * SR))
    assert win % STRIDE == 0 and hop % STRIDE == 0
    off = int(round(args.offset_s * SR))
    assert off % STRIDE == 0
    starts = ([0] if off else []) + list(range(off, max(1, N - win + 1), hop))
    if starts[-1] + win < N:
        starts.append(((N - win) // STRIDE) * STRIDE)

    bundle = torchaudio.pipelines.MMS_FA
    labels = list(bundle.get_labels(star=None))
    model = bundle.get_model(with_star=False).to(args.device).eval()

    def run(s0: int, device: str, mdl) -> np.ndarray:
        x = torch.from_numpy(wav[s0: s0 + win]).unsqueeze(0).to(device)
        with torch.inference_mode():
            em, _ = mdl(x)
        return em[0].float().cpu().numpy()

    t0 = time.time()
    ems = []
    for k, s0 in enumerate(starts):
        ems.append(run(s0, args.device, model))
        if k % 20 == 0:
            print(f"window {k + 1}/{len(starts)} start {s0 / SR:.1f} s frames {ems[-1].shape[0]} elapsed {time.time() - t0:.1f} s", flush=True)
    dt = time.time() - t0

    # ---- overlap audit: how much do two windows disagree on the same frames, by distance to the nearer edge
    edges = [0.0, 0.5, 1.0, 2.0, 3.0, 5.0, 1e9]
    agree = np.zeros(len(edges) - 1)
    count = np.zeros(len(edges) - 1)
    maxdiff = np.zeros(len(edges) - 1)
    for k in range(len(starts) - 1):
        f0, f1 = starts[k] // STRIDE, starts[k + 1] // STRIDE
        a, b = ems[k], ems[k + 1]
        ov = f0 + a.shape[0] - f1
        if ov <= 0:
            continue
        pa, pb = a[f1 - f0: f1 - f0 + ov], b[:ov]
        d_edge = np.minimum(np.arange(ov), ov - 1 - np.arange(ov)) * STRIDE / SR  # distance to the nearer window edge
        same = pa.argmax(1) == pb.argmax(1)
        dif = np.abs(np.exp(pa) - np.exp(pb)).max(1)
        for e in range(len(edges) - 1):
            m = (d_edge >= edges[e]) & (d_edge < edges[e + 1])
            agree[e] += same[m].sum()
            count[e] += m.sum()
            if m.any():
                maxdiff[e] = max(maxdiff[e], float(dif[m].max()))
    audit = [{"distanceToEdgeS": [edges[e], edges[e + 1] if edges[e + 1] < 1e8 else None], "frames": int(count[e]),
              "argmaxAgreement": round(float(agree[e] / max(count[e], 1)), 5), "maxAbsProbDiff": round(float(maxdiff[e]), 4)}
             for e in range(len(edges) - 1)]

    # ---- stitch: each window contributes the half of every overlap that is nearer to its own centre
    out = np.full((T_total, len(labels)), np.nan, dtype=np.float32)
    kept = []
    for k, s0 in enumerate(starts):
        f0 = s0 // STRIDE
        n = ems[k].shape[0]
        lo = f0 if k == 0 else (f0 + (starts[k - 1] // STRIDE + ems[k - 1].shape[0])) // 2
        hi = f0 + n if k == len(starts) - 1 else ((starts[k + 1] // STRIDE) + f0 + n) // 2
        out[lo:hi] = ems[k][lo - f0: hi - f0]
        kept.append({"index": k, "startSample": int(s0), "startFrame": int(f0), "nFrames": int(n), "keptFromFrame": int(lo), "keptToFrame": int(hi)})
    assert not np.isnan(out).any(), "stitch left a hole"

    cpu = None
    if args.verify_cpu and args.device != "cpu":
        mc = bundle.get_model(with_star=False).eval()
        idx = np.linspace(0, len(starts) - 1, args.verify_cpu).round().astype(int).tolist()
        n_fr = n_dif = 0
        mx = 0.0
        for k in idx:
            c = run(starts[k], "cpu", mc)
            n_fr += c.shape[0]
            n_dif += int((c.argmax(1) != ems[k].argmax(1)).sum())
            mx = max(mx, float(np.abs(np.exp(c) - np.exp(ems[k])).max()))
        cpu = {"windowsChecked": idx, "frames": n_fr, "framesWithDifferentArgmax": n_dif, "maxAbsProbDiff": round(mx, 5)}

    f16 = out.astype(np.float16)
    np.save(os.path.join(ALIGN_DIR, f"mms_emissions_lp28{args.tag}.f16.npy"), f16)
    g = out.argmax(1)
    meta = {
        "audio": WAV_16K, "audioSamples": int(N), "sampleRate": SR, "strideSamples": STRIDE, "receptiveSamples": RECEPTIVE,
        "frameStrideS": STRIDE / SR, "frameTimeConvention": "frame j covers [j*0.02, j*0.02+0.025) s; *S = *Frame * 0.02",
        "nFrames": int(T_total), "nColumns": len(labels), "labels": labels, "blank": 0,
        "windowS": args.window_s, "hopS": args.hop_s, "nWindows": len(starts), "windows": kept,
        "stitch": "each window contributes the half of each overlap nearer its own centre",
        "overlapAudit": audit, "device": args.device, "decodeSeconds": round(dt, 1), "cpuCrossCheck": cpu,
        "blankFraction": round(float((g == 0).mean()), 4),
        "float16": {"greedyFramesChanged": int((f16.astype(np.float32).argmax(1) != g).sum())},
        "model": {"bundle": "torchaudio.pipelines.MMS_FA", "url": bundle._path, "licence": "CC-BY-NC 4.0 (local research only)",
                  "parameters": int(sum(p.numel() for p in model.parameters()))},
    }
    json.dump(meta, open(os.path.join(ALIGN_DIR, f"mms_emissions_meta{args.tag}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in meta.items() if k != "windows"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
