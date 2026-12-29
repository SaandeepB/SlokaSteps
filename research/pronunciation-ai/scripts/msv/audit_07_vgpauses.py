"""audit_07: R-05. Re-implement the vg_measure-style silence rule (10 ms RMS frames; silent when > 35 dB below the clip's 95th-percentile frame RMS; run >= 0.25 s)
from its description in report 16 (not by importing it) on the 6.94-15.65 s excerpt, and report the minimum level inside the 0.46 s line gap."""
import sys; sys.path.insert(0, '.')
import numpy as np, json, audit_common as C
x = C.audio16(); s, e = int(6.94*16000), int(15.65*16000); seg = x[s:e]
n = len(seg)//160; fr = seg[:n*160].reshape(n, 160); rms = 20*np.log10(np.sqrt((fr**2).mean(1))+1e-12); p95 = np.percentile(rms, 95)
thr = p95-35; low = rms < thr
runs = []; cur = 0
for v in low:
    cur = cur+1 if v else (runs.append(cur) or 0) if cur else 0
if cur: runs.append(cur)
a = C.load_align(); gap = [p for p in C.load_pauses()['majorPauses'] if 11.0 < p['startS'] < 11.6]
g = gap[0]; i0, i1 = int((g['startS']-6.94)*100), int((g['endS']-6.94)*100)
out = {"p95_dB": float(p95), "threshold_dB": float(thr), "frames_below": int(low.sum()), "longest_run_s": 0.01*max(runs+[0]), "gap_s": [g['startS'], g['endS']],
       "min_frame_level_in_gap_dB_re_p95": float(rms[i0:i1].min()-p95), "median_in_gap_dB_re_p95": float(np.median(rms[i0:i1])-p95), "median_voiced_dB_re_p95": float(np.median(rms[rms > p95-10])-p95)}
print(json.dumps(out)); json.dump(out, open(C.OUT+"/audit_07_vgpauses.json", "w"))
