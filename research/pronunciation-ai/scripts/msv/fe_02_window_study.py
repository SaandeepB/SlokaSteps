"""
fe_02_window_study.py -- choose the decode window length / overlap by measuring how STABLE
the decode is when the window grid is placed differently. No reference text is used.

For every configuration (window W seconds, overlap O seconds, hop H = W - O), on each of three
3-minute excerpts (primary A = 600-780 s; B = 90-270 s and C = 1500-1680 s as cross-checks):

  placement stability of the STITCHED result (central-region stitch with the seam-safe cut of
  fe_common.stitch_windows) -- THE SELECTION CRITERION:
     place_aks_dist      mean pairwise akshara edit distance / max length between the stitched
                         decodes of the excerpt obtained with the grid shifted by 0, H/3, 2H/3
     place_aks_dist_max  the worst of those pairs
     place_char_dist     same on space-stripped characters
     place_frame_agree   mean pairwise fraction of excerpt frames with equal greedy argmax
     mid_place_aks_dist  place_aks_dist when the cut is the plain overlap midpoint (no seam search)
     avg_place_aks_dist  place_aks_dist of an ALTERNATIVE to stitching: sin^2-weighted mean of the
                         posteriors of all windows covering a frame (tested, not adopted)
  overlap agreement (two decodes of the SAME audio, one from the tail of window i, one from
  the head of window i+1) -- secondary; it includes the window-edge zones and, for short
  overlaps, a chopping artefact at the region boundaries:
     ov_frame_agree      fraction of overlap frames whose greedy argmax is equal
     ov_aks_dist         akshara edit distance / max length, whole overlap region
     ov_mid_aks_dist     same, restricted to the middle half of the overlap
  descriptive:
     blank_frac, mean_tok_maxpost (non-blank greedy tokens), mean_sa_mass, n_aksharas

Also:
  * edge profile for W = 10, 15, 30 s (hop 1 s, all three excerpts): greedy-argmax disagreement
    between a window's first / last seconds and the majority decode of the same frame taken from
    windows in which that frame is far from both edges -> how wide the unreliable margin is.
  * cross-config distance: akshara distance of every config's stitched decode to every other
    config's (does window length change WHAT is decoded?).
  * one-pass decode of each whole 180 s excerpt as an extra row (shows the collapse on long input).

Usage:  python fe_02_window_study.py [--device cpu|mps]      (about 9 minutes on MPS)
Writes: MSV_ROOT/asr/window_study.json   and prints the tables.
"""
from __future__ import annotations

import argparse
import itertools
import json
import os
import time

import numpy as np
import soundfile as sf

import fe_common as C

STRIDE = 640                                   # samples per output frame (measured by fe_01_probe.py)
EXCERPTS = {"A_600_780": (600.0, 780.0), "B_90_270": (90.0, 270.0), "C_1500_1680": (1500.0, 1680.0)}
PRIMARY = "A_600_780"
CONFIGS = [  # (window_s, overlap_s)
    # coarse sweep
    (8, 2), (8, 4),
    (10, 2), (10, 5),
    (15, 3), (15, 5), (15, 7.52),
    (20, 4), (20, 6.64), (20, 10),
    (30, 6), (30, 10), (30, 15),
    (45, 9), (45, 15), (45, 22.52),
    (60, 12), (60, 20), (60, 30),
    (90, 30),
    # fine sweep around the stable region (added after the coarse sweep showed long windows delete content)
    (4, 2), (4, 3), (6, 3), (6, 4), (6, 4.48), (8, 5.36), (8, 6),
    (10, 6.64), (10, 7.52), (10, 8), (12, 6), (12, 8), (12, 9), (12, 10),
    (15, 10), (15, 11.24), (15, 12), (20, 13.36), (20, 15),
]


def q(seconds: float) -> int:
    """seconds -> samples, rounded to the frame grid."""
    return int(round(seconds * C.SR / STRIDE)) * STRIDE


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    model, info, sub = C.load_model(a.device)
    vocab = C.vocab_pieces(sub, info)
    f = sf.SoundFile(C.WAV_16K)
    total = f.frames
    cache: dict[tuple[int, int], tuple[np.ndarray, np.ndarray]] = {}

    def win(start: int, n: int):
        """decode samples [start, start+n) (clipped to the file) -> (start_frame, lp, mass)"""
        s = max(0, start)
        e = min(total, start + n)
        key = (s, e)
        if key not in cache:
            f.seek(s)
            lp, mass, _, _ = C.sa_logprobs(model, info, f.read(e - s, dtype="float32"), a.device)
            cache[key] = (lp.astype(np.float16), mass.astype(np.float16))
        lp, mass = cache[key]
        return s // STRIDE, lp.astype(np.float32), mass.astype(np.float32)

    def text_of(lp: np.ndarray) -> str:
        return C.decode_text(lp, vocab)

    def average_windows(ws, f0: int, f1: int) -> np.ndarray:
        """Alternative to the central-region stitch: weighted mean of the POSTERIORS of every
        window covering a frame (weight sin^2 across the window, so the centre counts most)."""
        acc = np.zeros((f1 - f0, 257), dtype=np.float64)
        wsum = np.zeros(f1 - f0, dtype=np.float64)
        for s_, lp, _ in ws:
            T = lp.shape[0]
            wt = np.sin(np.pi * (np.arange(T) + 0.5) / T) ** 2
            a_, b_ = max(s_, f0), min(s_ + T, f1)
            if b_ <= a_:
                continue
            acc[a_ - f0: b_ - f0] += wt[a_ - s_: b_ - s_, None] * np.exp(lp[a_ - s_: b_ - s_].astype(np.float64))
            wsum[a_ - f0: b_ - f0] += wt[a_ - s_: b_ - s_]
        return np.log(acc / wsum[:, None] + 1e-30).astype(np.float32)

    def grid(e0: int, e1: int, W: int, H: int, off: int):
        starts = []
        s = e0 - W + off
        while s < e1:
            starts.append(s)
            s += H
        return [win(s, W) for s in starts]

    results: dict = {"stride_samples": STRIDE, "device": a.device, "excerpts": EXCERPTS, "configs": []}
    stitched_texts: dict[str, dict[str, list[str]]] = {k: {} for k in EXCERPTS}
    t_all = time.time()
    for (Ws, Os) in CONFIGS:
        W, O = q(Ws), q(Os)
        H = W - O
        row = {"window_s": W / C.SR, "overlap_s": O / C.SR, "hop_s": H / C.SR, "per_excerpt": {}}
        for name, (x0, x1) in EXCERPTS.items():
            e0, e1 = q(x0), q(x1)
            f0, f1 = e0 // STRIDE, e1 // STRIDE
            offs = [0, q((H / 3) / C.SR), q((2 * H / 3) / C.SR)]
            stitched = []
            averaged = []
            midcut = []
            ov_fa, ov_d, ov_md, ov_n = [], [], [], 0
            masses = []
            for oi, off in enumerate(offs):
                ws = grid(e0, e1, W, H, off)
                first, st, cuts, stm = C.stitch_windows([(s, lp) for s, lp, _ in ws], [m for _, _, m in ws])
                stitched.append(st[f0 - first: f1 - first])
                averaged.append(average_windows(ws, f0, f1))
                fm, stm_, _, _ = C.stitch_windows([(s, lp) for s, lp, _ in ws], safe_seam=False)
                midcut.append(stm_[f0 - fm: f1 - fm])
                if oi == 0:
                    masses.append(stm[f0 - first: f1 - first])
                    for (s1, lp1, _), (s2, lp2, _) in zip(ws, ws[1:]):
                        a_, b_ = s2, s1 + lp1.shape[0]            # overlap frames [a_, b_)
                        if b_ <= f0 or a_ >= f1 or b_ - a_ < 4:
                            continue
                        p1, p2 = lp1[a_ - s1: b_ - s1], lp2[: b_ - a_]
                        ov_fa.append(float((p1.argmax(1) == p2.argmax(1)).mean()))
                        ov_d.append(C.norm_edit(C.akshara_list(text_of(p1)), C.akshara_list(text_of(p2))))
                        qn = (b_ - a_) // 4
                        ov_md.append(C.norm_edit(C.akshara_list(text_of(p1[qn: (b_ - a_) - qn])),
                                                 C.akshara_list(text_of(p2[qn: (b_ - a_) - qn]))))
                        ov_n += 1
            texts = [text_of(s) for s in stitched]
            aks = [C.akshara_list(t) for t in texts]
            chars = [list(t.replace(" ", "")) for t in texts]
            pairs = list(itertools.combinations(range(len(offs)), 2))
            ids0 = stitched[0].argmax(1)
            toks0 = C.tokens_from_lp(stitched[0], vocab)
            aks_avg = [C.akshara_list(text_of(x)) for x in averaged]
            aks_mid = [C.akshara_list(text_of(x)) for x in midcut]
            row["per_excerpt"][name] = {
                "mid_place_aks_dist": float(np.mean([C.norm_edit(aks_mid[i], aks_mid[j]) for i, j in pairs])),
                "mid_n_aksharas": [len(x) for x in aks_mid],
                "avg_place_aks_dist": float(np.mean([C.norm_edit(aks_avg[i], aks_avg[j]) for i, j in pairs])),
                "avg_place_frame_agree": float(np.mean([(averaged[i].argmax(1) == averaged[j].argmax(1)).mean() for i, j in pairs])),
                "avg_n_aksharas": [len(x) for x in aks_avg],
                "avg_vs_central_aks_dist": float(np.mean([C.norm_edit(aks_avg[i], aks[i]) for i in range(len(offs))])),
                "avg_blank_frac": float((averaged[0].argmax(1) == 0).mean()),
                "n_overlaps": ov_n,
                "ov_frame_agree": float(np.mean(ov_fa)), "ov_aks_dist": float(np.mean(ov_d)),
                "ov_mid_aks_dist": float(np.mean(ov_md)),
                "place_aks_dist": float(np.mean([C.norm_edit(aks[i], aks[j]) for i, j in pairs])),
                "place_aks_dist_max": float(np.max([C.norm_edit(aks[i], aks[j]) for i, j in pairs])),
                "place_char_dist": float(np.mean([C.norm_edit(chars[i], chars[j]) for i, j in pairs])),
                "place_frame_agree": float(np.mean([(stitched[i].argmax(1) == stitched[j].argmax(1)).mean() for i, j in pairs])),
                "blank_frac": float((ids0 == 0).mean()),
                "mean_tok_maxpost": float(np.mean([t["maxPosterior"] for t in toks0])) if toks0 else None,
                "mean_sa_mass": float(masses[0].mean()),
                "n_aksharas": [len(x) for x in aks],
            }
            stitched_texts[name][f"{W / C.SR:g}/{O / C.SR:g}"] = aks[0]
        results["configs"].append(row)
        p = row["per_excerpt"][PRIMARY]
        print(f"W={row['window_s']:6.2f} O={row['overlap_s']:6.2f} | A: ovFrame={p['ov_frame_agree']:.4f} ovAks={p['ov_aks_dist']:.4f} "
              f"ovMid={p['ov_mid_aks_dist']:.4f} placeAks={p['place_aks_dist']:.4f} placeChar={p['place_char_dist']:.4f} "
              f"placeFrame={p['place_frame_agree']:.4f} blank={p['blank_frac']:.3f} post={p['mean_tok_maxpost']:.3f} "
              f"mass={p['mean_sa_mass']:.3f} nAks={p['n_aksharas']} avgPlaceAks={p['avg_place_aks_dist']:.4f} avgNAks={p['avg_n_aksharas']} | "
              + " ".join(f"{k[0]}:placeAks={row['per_excerpt'][k]['place_aks_dist']:.4f}" for k in EXCERPTS if k != PRIMARY),
              flush=True)

    # mean over the three excerpts, ranking
    for row in results["configs"]:
        row["mean_over_excerpts"] = {m: float(np.mean([row["per_excerpt"][k][m] for k in EXCERPTS]))
                                     for m in ("mid_place_aks_dist", "avg_place_aks_dist", "avg_place_frame_agree", "avg_vs_central_aks_dist", "ov_frame_agree", "ov_aks_dist", "ov_mid_aks_dist", "place_aks_dist",
                                               "place_char_dist", "place_frame_agree", "blank_frac", "mean_tok_maxpost", "mean_sa_mass")}
    rank = sorted(results["configs"], key=lambda r: r["mean_over_excerpts"]["place_aks_dist"])
    results["ranking_by_mean_place_aks_dist"] = [[r["window_s"], r["overlap_s"], r["mean_over_excerpts"]["place_aks_dist"]] for r in rank]
    print("RANKING (mean over 3 excerpts; central-stitch [seam-safe cut] place_aks_dist | place_aks_dist_max | mean n_aksharas | plain-midpoint-cut place_aks_dist | averaged-variant place_aks_dist | avg n_aks | avg-vs-central):")
    for r in rank:
        mo = r["mean_over_excerpts"]
        nak = np.mean([np.mean(r["per_excerpt"][k]["n_aksharas"]) for k in EXCERPTS])
        nav = np.mean([np.mean(r["per_excerpt"][k]["avg_n_aksharas"]) for k in EXCERPTS])
        mx = np.max([r["per_excerpt"][k]["place_aks_dist_max"] for k in EXCERPTS])
        r["mean_n_aksharas"] = float(nak); r["mean_avg_n_aksharas"] = float(nav)
        print(f"   W={r['window_s']:6.2f} O={r['overlap_s']:6.2f}  {mo['place_aks_dist']:.4f}  max={mx:.4f}  nAks={nak:6.1f} | midcut {mo['mid_place_aks_dist']:.4f} | avg {mo['avg_place_aks_dist']:.4f}  nAks={nav:6.1f}  avg-vs-central={mo['avg_vs_central_aks_dist']:.4f}"
              f" | ovMid={mo['ov_mid_aks_dist']:.4f} blank={mo['blank_frac']:.3f} post={mo['mean_tok_maxpost']:.3f} mass={mo['mean_sa_mass']:.3f}")

    # one-pass whole-excerpt decode
    one = {}
    for name, (x0, x1) in EXCERPTS.items():
        e0, e1 = q(x0), q(x1)
        _, lp, mass = win(e0, e1 - e0)
        one[name] = {"blank_frac": float((lp.argmax(1) == 0).mean()), "mean_sa_mass": float(mass.mean()),
                     "n_aksharas": len(C.akshara_list(text_of(lp)))}
        stitched_texts[name]["onepass180/0"] = C.akshara_list(text_of(lp))
    results["one_pass_180s"] = one
    print("ONE-PASS 180 s:", json.dumps(one))

    # cross-config distance on the primary excerpt (+ mean over excerpts)
    keys = list(stitched_texts[PRIMARY].keys())
    cross = {}
    for k1 in keys:
        cross[k1] = {k2: float(np.mean([C.norm_edit(stitched_texts[n][k1], stitched_texts[n][k2]) for n in EXCERPTS])) for k2 in keys}
    results["cross_config_aks_dist_mean_over_excerpts"] = cross
    print("CROSS-CONFIG mean akshara distance to all other configs:")
    for k1 in keys:
        others = [cross[k1][k2] for k2 in keys if k2 != k1]
        print(f"   {k1:>14s}  mean={np.mean(others):.4f}  min={np.min(others):.4f}  max={np.max(others):.4f}")

    # edge profile: windows of W s, hop 1 s, on all excerpts; "interior" reference = the decode of
    # the same frame from a window in which it is >= `safe_s` from both edges.
    results["edge_profile"] = {}
    for Ws, safe_s in ((10, 3.0), (15, 5.0), (30, 10.0)):
        W, H = q(Ws), q(1)
        nb, binw = 12, 10          # 12 bins of 0.4 s = first/last 4.8 s (W=10: stops before the safe zone)
        if Ws == 10:
            nb = 7                 # 2.8 s, inside the non-interior zone
        dis_l = np.zeros(nb); cnt_l = np.zeros(nb); dis_r = np.zeros(nb); cnt_r = np.zeros(nb)
        Tw = W // STRIDE
        safe = int(round(safe_s * C.SR / STRIDE))
        for name, (x0, x1) in EXCERPTS.items():
            e0, e1 = q(x0), q(x1)
            ws = grid(e0, e1, W, H, 0)
            interior = {}
            for s_, lp, _ in ws:
                am = lp.argmax(1)
                for t in range(safe, lp.shape[0] - safe):
                    interior.setdefault(s_ + t, []).append(int(am[t]))
            # reference = majority argmax among interior decodes of that frame
            ref = {g: max(set(v), key=v.count) for g, v in interior.items()}
            for s_, lp, _ in ws:
                if lp.shape[0] != Tw:
                    continue
                am = lp.argmax(1)
                for t in list(range(0, nb * binw)) + list(range(Tw - nb * binw, Tw)):
                    g = s_ + t
                    if g not in ref or not (e0 // STRIDE <= g < e1 // STRIDE):
                        continue
                    d = float(int(am[t]) != ref[g])
                    if t < nb * binw:
                        dis_l[t // binw] += d; cnt_l[t // binw] += 1
                    else:
                        dis_r[(Tw - 1 - t) // binw] += d; cnt_r[(Tw - 1 - t) // binw] += 1
        # baseline: disagreement of one interior decode with the interior majority
        results["edge_profile"][f"W{Ws}"] = {
            "bin_seconds": binw * STRIDE / C.SR, "interior_means_at_least_s_from_both_edges": safe_s,
            "left_edge_argmax_disagree": (dis_l / np.maximum(cnt_l, 1)).round(5).tolist(),
            "right_edge_argmax_disagree": (dis_r / np.maximum(cnt_r, 1)).round(5).tolist(),
            "n_frames_per_bin": [int(cnt_l.min()), int(cnt_l.max())],
        }
        print(f"EDGE PROFILE W={Ws} (argmax disagreement vs interior-majority decode; 0.4 s bins counted from the edge; n/bin {int(cnt_l.min())}..{int(cnt_l.max())}):")
        print("   left :", " ".join(f"{x:.3f}" for x in results["edge_profile"][f"W{Ws}"]["left_edge_argmax_disagree"]))
        print("   right:", " ".join(f"{x:.3f}" for x in results["edge_profile"][f"W{Ws}"]["right_edge_argmax_disagree"]))

    results["seconds"] = round(time.time() - t_all, 1)
    os.makedirs(C.ASR_DIR, exist_ok=True)
    json.dump(results, open(os.path.join(C.ASR_DIR, "window_study.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", os.path.join(C.ASR_DIR, "window_study.json"), "in", results["seconds"], "s")


if __name__ == "__main__":
    main()
