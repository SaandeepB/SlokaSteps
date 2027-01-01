"""
fe_01_probe.py -- (a) empirical output frame stride, (b) MPS-vs-CPU equality on a short clip.

Nothing is assumed about the stride: it is measured two independent ways.
  A. LENGTH FIT: feed N-sample excerpts for many N, record the number of output frames T(N),
     least-squares fit N = a*T + b; `a` is samples per output frame.
  B. SHIFT TEST: decode one excerpt, then the same audio starting S samples EARLIER (so every
     event moves S samples later inside the window). For S = k * stride the greedy non-blank
     token onsets should move by exactly k frames. Reports the median onset displacement
     (frames) per shift and the implied samples/frame.

Then decodes one 20 s excerpt on CPU and on MPS and compares: max |dlogp| and whether the
greedy frame-level argmax path and decoded text are identical.

Usage:  python fe_01_probe.py            (writes MSV_ROOT/asr/probe.json and prints it)
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import soundfile as sf

import fe_common as C

PROBE_START_S = 120.0     # excerpt start for the probes (arbitrary, away from the file head)


def main() -> None:
    import torch

    os.makedirs(C.ASR_DIR, exist_ok=True)
    out: dict = {}
    model, info, sub = C.load_model("cpu")
    vocab = C.vocab_pieces(sub, info)
    out["model_info"] = {k: v for k, v in info.items() if k != "sa_columns"}
    print("MODEL", json.dumps(out["model_info"]))

    f = sf.SoundFile(C.WAV_16K)
    assert f.samplerate == C.SR and f.channels == 1
    total = f.frames

    def read(start: int, n: int) -> np.ndarray:
        f.seek(start)
        return f.read(n, dtype="float32")

    s0 = int(PROBE_START_S * C.SR)

    # ---- A. length fit -------------------------------------------------------------
    rows = []
    for n in list(range(16000, 16000 + 2000, 97)) + [32000, 48000, 64000, 80000, 160000, 160000 + 1,
                                                      160000 + 159, 160000 + 160, 160000 + 319, 160000 + 320,
                                                      160000 + 639, 160000 + 640, 320000, 480000]:
        lp, _, el, raw_t = C.sa_logprobs(model, info, read(s0, n), "cpu")
        assert lp.shape[0] == el, (lp.shape, el)
        rows.append((n, el, raw_t))
    N = np.array([r[0] for r in rows], dtype=np.float64)
    T = np.array([r[1] for r in rows], dtype=np.float64)
    a, b = np.polyfit(T, N, 1)
    out["length_fit"] = {
        "n_points": len(rows), "samples_per_frame_slope": float(a), "intercept_samples": float(b),
        "examples_N_to_T_and_rawT": {str(n): [int(t), int(rt)] for n, t, rt in rows[-14:]},
        "raw_tensor_minus_valid_len_values": sorted({int(rt - t) for _n, t, rt in rows}),
        "closed_form_checks": {
            "T == ((N//160 - 1)//2)//2 + 1": bool(all(int(t) == ((int(n) // 160 - 1) // 2) // 2 + 1 for n, t, _rt in rows)),
            "T == N//640 for N multiple of 640": bool(all(int(t) == int(n) // 640 for n, t, _rt in rows if int(n) % 640 == 0)),
            "T == N//640": bool(all(int(t) == int(n) // 640 for n, t, _rt in rows)),
            "T == N//640 + 1": bool(all(int(t) == int(n) // 640 + 1 for n, t, _rt in rows)),
            "T == ceil(N/640)": bool(all(int(t) == -(-int(n) // 640) for n, t, _rt in rows)),
            "T == (N//160 + 1 + 3)//4": bool(all(int(t) == (int(n) // 160 + 1 + 3) // 4 for n, t, _rt in rows)),
            "T == ((N//160+1 -1)//2 +1 -1)//2 + 1": bool(all(int(t) == ((int(n) // 160) // 2) // 2 + 1 for n, t, _rt in rows)),
        },
    }
    print("LENGTH_FIT", json.dumps(out["length_fit"]))

    # ---- B. shift test -------------------------------------------------------------
    n = 20 * C.SR
    base_ids = C.greedy_ids(C.sa_logprobs(model, info, read(s0, n), "cpu")[0])
    base_tok = C.collapse(base_ids)
    shift_rows = []
    for S in (160, 320, 640, 1280, 1920, 3200, 6400, 16000):
        ids = C.greedy_ids(C.sa_logprobs(model, info, read(s0 - S, n), "cpu")[0])
        tok = C.collapse(ids)
        # match tokens by greedy 1:1 nearest same-id onset within +-40 frames of the predicted place
        disp = []
        used = set()
        for c, s, _e in base_tok:
            best = None
            for j, (c2, s2, _e2) in enumerate(tok):
                if c2 == c and j not in used and abs(s2 - s) <= 40:
                    if best is None or abs((s2 - s) - S / 640.0) < abs((tok[best][1] - s) - S / 640.0):
                        best = j
            if best is not None:
                used.add(best)
                disp.append(tok[best][1] - s)
        disp = np.array(disp)
        shift_rows.append({
            "shift_samples": S, "base_tokens": len(base_tok), "matched_tokens": int(len(disp)),
            "median_onset_displacement_frames": float(np.median(disp)), "mean_onset_displacement_frames": float(disp.mean()),
            "frac_at_median": float((disp == np.median(disp)).mean()),
            "implied_samples_per_frame": (float(S / np.median(disp)) if np.median(disp) != 0 else None),
        })
        print("SHIFT", json.dumps(shift_rows[-1]))
    out["shift_test"] = shift_rows

    # ---- C. MPS vs CPU on a short clip --------------------------------------------
    clip = read(s0, n)
    t0 = time.time()
    lp_c, mass_c, _ = C.sa_logprobs(model, info, clip, "cpu")[:3]
    t_cpu = time.time() - t0
    res = {"clip_start_s": PROBE_START_S, "clip_s": n / C.SR, "cpu_seconds": round(t_cpu, 3),
           "mps_available": bool(torch.backends.mps.is_available())}
    if res["mps_available"]:
        m2, info2, _ = C.load_model("mps")
        C.sa_logprobs(m2, info2, clip[: C.SR], "mps")  # warm-up
        t0 = time.time()
        lp_m, mass_m, _ = C.sa_logprobs(m2, info2, clip, "mps")[:3]
        res["mps_seconds"] = round(time.time() - t0, 3)
        res["same_shape"] = lp_m.shape == lp_c.shape
        res["max_abs_logp_diff"] = float(np.abs(lp_m - lp_c).max())
        res["max_abs_prob_diff"] = float(np.abs(np.exp(lp_m) - np.exp(lp_c)).max())
        res["argmax_path_identical"] = bool((C.greedy_ids(lp_m) == C.greedy_ids(lp_c)).all())
        res["argmax_frames_differing"] = int((C.greedy_ids(lp_m) != C.greedy_ids(lp_c)).sum())
        res["text_identical"] = C.decode_text(lp_m, vocab) == C.decode_text(lp_c, vocab)
        # second, longer clip (60 s) to see whether equality holds at the window length used later
        clip60 = read(s0, 60 * C.SR)
        a60 = C.sa_logprobs(model, info, clip60, "cpu")[0]
        b60 = C.sa_logprobs(m2, info2, clip60, "mps")[0]
        res["clip60_max_abs_logp_diff"] = float(np.abs(a60 - b60).max())
        res["clip60_argmax_frames_differing"] = int((C.greedy_ids(a60) != C.greedy_ids(b60)).sum())
        res["clip60_text_identical"] = C.decode_text(a60, vocab) == C.decode_text(b60, vocab)
    res["cpu_text_20s"] = C.decode_text(lp_c, vocab)
    res["cpu_mean_sa_mass_20s"] = float(mass_c.mean())
    out["mps_vs_cpu"] = res
    print("MPS_VS_CPU", json.dumps(res, ensure_ascii=False))

    out["audio"] = {"path": C.WAV_16K, "samples": int(total), "duration_s": total / C.SR}
    json.dump(out, open(os.path.join(C.ASR_DIR, "probe.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", os.path.join(C.ASR_DIR, "probe.json"))


if __name__ == "__main__":
    main()
