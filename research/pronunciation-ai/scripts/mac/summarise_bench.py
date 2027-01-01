"""Summarise <ml>/results/bench_mac.jsonl into tables + the clearly-labelled extrapolation arithmetic.
Measured columns come straight from the JSONL; the extrapolation block is arithmetic on those rates (NOT a measurement)."""
import json, sys, os
ml = os.path.abspath(os.path.expanduser(sys.argv[1]))
rows = [json.loads(l) for l in open(os.path.join(ml, "results/bench_mac.jsonl"))]
print("| batch (file order) | config | mode | batch audio s | n steps | step s min / median / mean | audio-s per wall-s (mean) | peak MPS driver GB | peak footprint GB | error |")
print("|---|---|---|---|---|---|---|---|---|---|")
for i, r in enumerate(rows):
    if r.get("steps_timed", 0) == 0 and not r.get("error"): continue
    print(f"| {i} | {r['tag']} | {r['mode']} {r['device']} {r['dtype']} | {r['batch_audio_s']:.0f} | {r['steps_timed']} | "
          f"{r.get('step_s_min')} / {r.get('step_s_median')} / {r.get('step_s_mean')} | {r.get('audio_s_per_wall_s_mean')} | "
          f"{r.get('peak_mps_driver_alloc_GB')} | {r.get('time_l_peak_footprint_GB')} | {(r.get('error') or '')[:40]} |")
print()
print("EXTRAPOLATION (arithmetic on measured rates; NOT a measurement). hours per epoch = audio_hours*3600/rate/3600 = audio_hours/rate")
for name, rate in [("MPS fp32 unthrottled (12x10, 97.1)", 97.1), ("MPS bf16 sustained 5 min (24x10, 167.3)", 167.3),
                   ("MPS fp32 throttled-regime mean (6x10 batch-1, 25.7)", 25.7), ("MPS fp32 throttled worst (3x20 batch-1, 12.0)", 12.0),
                   ("CPU fp32 (6x10, 14.2)", 14.2)]:
    print(f"- {name}: 100 h epoch = {100/rate:.2f} h ; 17.37 h epoch = {17.37/rate*60:.1f} min ; 30 epochs of 17.37 h = {30*17.37/rate:.1f} h")
