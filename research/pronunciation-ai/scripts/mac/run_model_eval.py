"""
Run the SAME evaluation (16-clip held-out CER/WER/SN-WER + P4a/P4b + P5 hard negatives,
identical normalisation via common_text.py, identical decode-consensus/abstain via
verify_against_text.py) on ANY IndicConformer-style hybrid .nemo, through the generic
CTC-only loader. Written from scratch (SlokaSteps research-analyst, 2026-10-24).

Intended for:  ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large  (after the HF gate is accepted)
Dry-run proof: run it on the Su-srota .nemo and confirm it reproduces baseline_susrota_exact16.json
exactly (it does -- see 13-*.md).

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python run_model_eval.py --ml-root ~/SlokaSteps/ml --nemo models/ai4bharat_sa/indicconformer_stt_sa_hybrid_rnnt_large.nemo --label ai4bharat_sa
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ml-root", required=True)
    ap.add_argument("--nemo", required=True, help="path relative to ml-root (or absolute)")
    ap.add_argument("--label", required=True)
    ap.add_argument("--manifest", default="clips/held_out_manifest.json")
    ap.add_argument("--compare-to", default="results/baseline_susrota_exact16.json",
                    help="earlier results JSON (relative to ml-root) to diff against")
    a = ap.parse_args()
    ml = os.path.abspath(os.path.expanduser(a.ml_root))

    os.chdir(SCRIPTS)
    sys.path.insert(0, SCRIPTS)
    sys.path.insert(0, HERE)
    import ctc_only_generic as G  # noqa: E402
    import run_p4_p5_tests as p  # noqa: E402
    from common_text import char_error_rate, sandhi_normalised_wer, word_error_rate  # noqa: E402
    from load_susrota_ctc import ctc_logprobs_full_vocab, read_wav_16k_mono  # noqa: E402

    os.chdir(ml)
    sys.stdout.reconfigure(encoding="utf-8")
    nemo_path = a.nemo if os.path.isabs(a.nemo) else os.path.join(ml, a.nemo)
    if not os.path.exists(nemo_path):
        raise SystemExit(f"[blocked] {nemo_path} not found. For the AI4Bharat model: accept the HF gate, `hf auth login`, then run scripts/mac/resume_after_gate.sh")

    t0 = time.time()
    model, info = G.load_ctc_only(nemo_path)
    info["cold_load_s"] = round(time.time() - t0, 2)
    print("LOADED", json.dumps(info))
    G.patch_susrota_module_to_model(model, info)

    clips = json.load(open(a.manifest, encoding="utf-8"))
    per_clip = []
    for c in clips:
        lp = ctc_logprobs_full_vocab(model, read_wav_16k_mono(c["wav_path"]))
        hyp = G.greedy_decode(model, info, lp)
        per_clip.append({"clip_id": c["clip_id"], "duration_s": c["duration_s"], "ref": c["text"], "hyp": hyp,
                         "cer": char_error_rate(c["text"], hyp), "wer": word_error_rate(c["text"], hyp),
                         "sn_wer": sandhi_normalised_wer(c["text"], hyp)})
        print(f"[{c['clip_id']}] CER={per_clip[-1]['cer']:.3f}")
    n = len(per_clip)
    holdout = {"n_clips": n, "mean_cer": sum(r["cer"] for r in per_clip) / n,
               "mean_wer": sum(r["wer"] for r in per_clip) / n,
               "mean_sn_wer": sum(r["sn_wer"] for r in per_clip) / n, "per_clip": per_clip}
    print({k: v for k, v in holdout.items() if k != "per_clip"})

    p4a, p4b, p5 = p.run_p4a(model, clips), p.run_p4b(model, clips), p.run_p5(model, clips)

    diff = None
    if os.path.exists(a.compare_to):
        ref = json.load(open(a.compare_to, encoding="utf-8"))
        rmap = {r["clip_id"]: r for r in ref["holdout"]["per_clip"]}
        diff = {"identical_hyp_clips": sum(1 for r in per_clip if rmap[r["clip_id"]]["hyp"] == r["hyp"]), "of": n,
                "mean_cer": [ref["holdout"]["mean_cer"], holdout["mean_cer"]],
                "p4a_grand_total": [ref["p4p5"]["p4a"]["grand_total"], p4a["grand_total"]],
                "p4b_corrupted": [ref["p4p5"]["p4b"]["corrupted_positions"], p4b["corrupted_positions"]],
                "p4b_clean": [ref["p4p5"]["p4b"]["clean_positions"], p4b["clean_positions"]],
                "p5_tallies": {k: [ref["p4p5"]["p5"][k]["tally"], p5[k]["tally"]] for k in p5}}
        print("DIFF vs", a.compare_to, json.dumps(diff, ensure_ascii=False, indent=1))

    os.makedirs("results", exist_ok=True)
    out = f"results/eval_{a.label}.json"
    json.dump({"label": a.label, "nemo": nemo_path, "model_info": info, "holdout": holdout,
               "p4p5": {"p4a": p4a, "p4b": p4b, "p5": p5}, "diff_vs_compare_to": diff},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("wrote", os.path.abspath(out))


if __name__ == "__main__":
    main()
