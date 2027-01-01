"""pitch_09_sensitivity.py -- sensitivity of the position-template result to the F0 source: Praat alone (no pYIN, no agreement gate)
vs the clean two-tracker track. Same modal patterns and cut-offs as pitch_04. Usage: source ml/env.sh; python -I pitch_09_sensitivity.py
"""
import json, os
from collections import defaultdict
import numpy as np
ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]; P = {r["ri"]: r for r in json.load(open(f"{PD}/akshara_pitch.json"))}
pat = json.load(open(f"{PD}/template.json"))["modal_pattern_by_parity"]
lev = lambda c: "L" if c < -100 else ("H" if c > 40 else "M")
pad = defaultdict(list)
for a in A:
    if a["metre"] == "anushtubh" and a["kind"] == "verse": pad[(a["lineInstance"], a["padaIndex"])].append(a)
n = ok = 0; n2 = ok2 = 0; cov_p = cov_c = tot = 0
for (li, pi), v in pad.items():
    if len(v) != 8: continue
    par = "odd" if ((int(v[0]["lineId"].split(".")[-1]) - 1) * 2 + pi + 1) % 2 else "even"
    for j, a in enumerate(v):
        p = P[a["ri"]]; tot += 1; cov_c += bool(p.get("ok")); cov_p += "praatMid" in p
        if "praatMid" in p: n += 1; ok += lev(p["praatMid"]) == pat[par][j]
        if p.get("ok"): n2 += 1; ok2 += lev(p["mid"]) == pat[par][j]
print(f"aksharas in 8-akshara anushtubh padas: {tot}")
print(f"Praat-only: coverage {cov_p/tot:.3f}, level-class match with modal pattern {ok/n:.4f} (n={n})")
print(f"clean two-tracker: coverage {cov_c/tot:.3f}, match {ok2/n2:.4f} (n={n2})")
