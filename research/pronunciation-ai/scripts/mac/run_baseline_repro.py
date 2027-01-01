"""
Re-run the earlier (Windows, 2026-09-15) Su-srota held-out decode + P4/P5 tests
on this Mac WITHOUT editing the original scripts, and diff against the committed
Windows result JSONs. Written from scratch (SlokaSteps research-analyst, 2026-10-24).

How: the original scripts use cwd-relative paths (models/..., clips/...). We import
their functions with cwd = the repo scripts dir (they open slokas_reference.json at
import time), then chdir to the ML root so models/ and clips/ resolve to
~/SlokaSteps/ml/{models,clips}. The original main() functions are NOT called
(they would overwrite the committed Windows evidence JSONs); we call the same
inner functions and write to <ml>/results/ instead.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python run_baseline_repro.py --ml-root ~/SlokaSteps/ml --manifest clips/held_out_manifest.json --tag exact16
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)  # research/pronunciation-ai/scripts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ml-root", required=True)
    ap.add_argument("--manifest", default="clips/held_out_manifest.json")
    ap.add_argument("--tag", default="exact16")
    ap.add_argument("--nemo", default="models/susrota/sushrota_sanskrit_asr_v13b.nemo")
    ap.add_argument("--skip-p4p5", action="store_true")
    ap.add_argument("--windows-holdout", default=os.path.join(SCRIPTS, "holdout_decode_results.json"))
    ap.add_argument("--windows-p4p5", default=os.path.join(SCRIPTS, "p4_p5_results.json"))
    a = ap.parse_args()
    ml = os.path.abspath(os.path.expanduser(a.ml_root))

    os.chdir(SCRIPTS)
    sys.path.insert(0, SCRIPTS)
    import torch  # noqa: E402
    import run_p4_p5_tests as p  # noqa: E402  (opens slokas_reference.json at import)
    from common_text import char_error_rate, sandhi_normalised_wer, word_error_rate  # noqa: E402
    from load_susrota_ctc import load_ctc_only_model, transcribe  # noqa: E402

    os.chdir(ml)
    sys.stdout.reconfigure(encoding="utf-8")
    clips = json.load(open(a.manifest, encoding="utf-8"))
    env = {"platform": platform.platform(), "python": platform.python_version(), "torch": torch.__version__,
           "threads": torch.get_num_threads(), "device": "cpu"}
    import nemo  # noqa: E402
    env["nemo"] = nemo.__version__
    print("ENV", env)

    t0 = time.time()
    model = load_ctc_only_model(a.nemo)
    env["cold_load_s"] = round(time.time() - t0, 2)
    print("model loaded in", env["cold_load_s"], "s;",
          "params:", sum(x.numel() for x in model.parameters()))

    per_clip = []
    for c in clips:
        t = time.time()
        hyp = transcribe(model, c["wav_path"])
        dt = time.time() - t
        per_clip.append({"clip_id": c["clip_id"], "duration_s": c["duration_s"], "ref": c["text"], "hyp": hyp,
                         "cer": char_error_rate(c["text"], hyp), "wer": word_error_rate(c["text"], hyp),
                         "sn_wer": sandhi_normalised_wer(c["text"], hyp), "wall_s": dt})
        print(f"[{c['clip_id']}] CER={per_clip[-1]['cer']:.3f} wall={dt:.2f}s")
    n = len(per_clip)
    holdout = {"n_clips": n, "mean_cer": sum(r["cer"] for r in per_clip) / n,
               "mean_wer": sum(r["wer"] for r in per_clip) / n,
               "mean_sn_wer": sum(r["sn_wer"] for r in per_clip) / n, "per_clip": per_clip}
    print({k: v for k, v in holdout.items() if k != "per_clip"})

    # --- diff vs Windows holdout --------------------------------------------
    diff = {}
    if os.path.exists(a.windows_holdout) and a.tag == "exact16":
        w = json.load(open(a.windows_holdout, encoding="utf-8"))
        wmap = {r["clip_id"]: r for r in w["per_clip"]}
        same_hyp = [r["clip_id"] for r in per_clip if wmap[r["clip_id"]]["hyp"] == r["hyp"]]
        diffs = [{"clip_id": r["clip_id"], "windows_hyp": wmap[r["clip_id"]]["hyp"], "mac_hyp": r["hyp"],
                  "windows_cer": wmap[r["clip_id"]]["cer"], "mac_cer": r["cer"]}
                 for r in per_clip if wmap[r["clip_id"]]["hyp"] != r["hyp"]]
        diff["holdout"] = {"identical_hyp_clips": len(same_hyp), "of": n, "differing": diffs,
                           "windows_mean_cer": w["mean_cer"], "mac_mean_cer": holdout["mean_cer"],
                           "windows_mean_wer": w["mean_wer"], "mac_mean_wer": holdout["mean_wer"],
                           "windows_mean_sn_wer": w["mean_sn_wer"], "mac_mean_sn_wer": holdout["mean_sn_wer"]}
        print("DIFF vs Windows (holdout):", json.dumps(diff["holdout"], ensure_ascii=False, indent=1))

    p4p5 = None
    if not a.skip_p4p5:
        p4a = p.run_p4a(model, clips)
        p4b = p.run_p4b(model, clips)
        p5 = p.run_p5(model, clips)  # writes clips/_hardneg_*.wav under cwd (= ml/clips)
        p4p5 = {"p4a": p4a, "p4b": p4b, "p5": p5}
        if os.path.exists(a.windows_p4p5) and a.tag == "exact16":
            wp = json.load(open(a.windows_p4p5, encoding="utf-8"))
            d = {"p4a_grand_total": [wp["p4a"]["grand_total"], p4a["grand_total"]],
                 "p4a_incorrect_examples_equal": wp["p4a"]["incorrect_examples"] == p4a["incorrect_examples"],
                 "p4b_corrupted": [wp["p4b"]["corrupted_positions"], p4b["corrupted_positions"]],
                 "p4b_clean": [wp["p4b"]["clean_positions"], p4b["clean_positions"]],
                 "p5_tallies": {k: [wp["p5"][k]["tally"], p5[k]["tally"]] for k in p5},
                 "p5_decodes_equal": {k: wp["p5"][k]["decodes"] == p5[k]["decodes"] for k in p5}}
            diff["p4p5"] = d
            print("DIFF vs Windows (p4/p5):", json.dumps(d, ensure_ascii=False, indent=1))

    os.makedirs("results", exist_ok=True)
    out = f"results/baseline_susrota_{a.tag}.json"
    json.dump({"env": env, "holdout": holdout, "p4p5": p4p5, "diff_vs_windows": diff},
              open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("wrote", os.path.abspath(out))


if __name__ == "__main__":
    main()
