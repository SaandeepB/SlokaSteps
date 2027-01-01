"""
Driver for bench_train_step.py: runs ONE config per subprocess under `/usr/bin/time -l`
(so 'peak memory footprint' and 'maximum resident set size' are per config), samples thermal
state / swap / memory pressure before and after, and appends a JSON line to
<ml>/results/bench_mac.jsonl.  Written from scratch (SlokaSteps research-analyst, 2026-10-24).

usage: python bench_grid.py --ml-root ~/SlokaSteps/ml --cfg "mps,fp32,6,10" --cfg "mps,bf16,12,10,warm=2,steps=5,feat=cpu,ctccpu,infer" ...
cfg fields: device,dtype,n_utt,utt_sec[,warm=N][,steps=N][,feat=cpu][,ctccpu][,infer][,fallback]
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def sh(cmd: str) -> str:
    try:
        return subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception as e:  # pragma: no cover
        return f"ERR {e}"


def snapshot() -> dict:
    therm = sh("pmset -g therm")
    return {
        "t": time.strftime("%H:%M:%S"),
        "cpu_speed_limit": (re.findall(r"CPU_Speed_Limit\s*=\s*(\d+)", therm) or ["none-recorded"])[0],
        "swap": sh("sysctl -n vm.swapusage"),
        "mem_free_pct": (re.findall(r"free percentage:\s*(\d+)%", sh("memory_pressure")) or ["?"])[0],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ml-root", required=True)
    ap.add_argument("--cfg", action="append", required=True)
    ap.add_argument("--cooldown", type=int, default=20, help="seconds idle between configs")
    ap.add_argument("--timeout", type=int, default=900)
    a = ap.parse_args()
    ml = os.path.abspath(os.path.expanduser(a.ml_root))
    out_path = os.path.join(ml, "results", "bench_mac.jsonl")

    for cfg in a.cfg:
        f = cfg.split(",")
        dev, dt, n, sec = f[0], f[1], int(f[2]), float(f[3])
        opts = {x.split("=")[0]: (x.split("=")[1] if "=" in x else True) for x in f[4:]}
        cmd = ["/usr/bin/time", "-l", sys.executable, os.path.join(HERE, "bench_train_step.py"),
               "--ml-root", ml, "--device", dev, "--dtype", dt, "--n-utt", str(n), "--utt-sec", str(sec),
               "--warmup", str(opts.get("warm", 3)), "--steps", str(opts.get("steps", 8)), "--min-seconds", str(opts.get("minsec", 90)), "--tag", cfg]
        if opts.get("feat") == "cpu":
            cmd += ["--feat-device", "cpu"]
        if opts.get("ctccpu"):
            cmd += ["--ctc-on-cpu"]
        if opts.get("nosampler"):
            cmd += ["--no-sampler"]
        if opts.get("infer"):
            cmd += ["--mode", "infer"]
        env = dict(os.environ)
        # Safety: hard-cap MPS allocations at the recommended working set (19.07 GB on this 24 GB Mac)
        # so an over-large batch fails with a clean OOM instead of swapping the whole machine.
        env.setdefault("PYTORCH_MPS_HIGH_WATERMARK_RATIO", "1.0")
        env.setdefault("PYTORCH_MPS_LOW_WATERMARK_RATIO", "0.8")
        if opts.get("fallback"):
            env["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"
        else:
            env.pop("PYTORCH_ENABLE_MPS_FALLBACK", None)
        before = snapshot()
        t0 = time.time()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=a.timeout)
            stdout, stderr, rc = p.stdout, p.stderr, p.returncode
        except subprocess.TimeoutExpired as e:
            stdout, stderr, rc = (e.stdout or b"").decode() if isinstance(e.stdout, bytes) else (e.stdout or ""), "TIMEOUT", -9
        after = snapshot()
        m = re.search(r"^RESULT:(.*)$", stdout, re.M)
        res = json.loads(m.group(1)) if m else {"tag": cfg, "error": f"no RESULT line; rc={rc}; stderr tail: {stderr[-500:]}"}
        fp = re.search(r"(\d+)\s+peak memory footprint", stderr)
        rss = re.search(r"(\d+)\s+maximum resident set size", stderr)
        res["time_l_peak_footprint_GB"] = round(int(fp.group(1)) / 1e9, 2) if fp else None
        res["time_l_max_rss_GB"] = round(int(rss.group(1)) / 1e9, 2) if rss else None
        res["process_wall_s"] = round(time.time() - t0, 1)
        res["rc"] = rc
        res["before"], res["after"] = before, after
        with open(out_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(res, ensure_ascii=False) + "\n")
        print(f"{cfg:45s} step_mean={res.get('step_s_mean')} min={res.get('step_s_min')} n={res.get('steps_timed')}  audio_s/wall_s={res.get('audio_s_per_wall_s_mean')}  "
              f"footprint={res['time_l_peak_footprint_GB']}GB mpsdrv={res.get('peak_mps_driver_alloc_GB')}GB  "
              f"therm={after['cpu_speed_limit']} swap_after=[{after['swap']}] err={res.get('error')}", flush=True)
        time.sleep(a.cooldown)


if __name__ == "__main__":
    main()
