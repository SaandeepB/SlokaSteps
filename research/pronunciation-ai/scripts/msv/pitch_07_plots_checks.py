"""pitch_07_plots_checks.py -- private plots (ml/msv/plots/pitch_*.png) and one extra check on large within-nucleus movement.
Check: among nuclei whose clean-track range is >= 50 cents, how many are confirmed by BOTH trackers (each >= 40 cents)?
Usage: source ml/env.sh; python -I pitch_07_plots_checks.py
"""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch"); PL = os.path.join(ML, "msv/plots")
P = json.load(open(f"{PD}/akshara_pitch.json")); T = json.load(open(f"{PD}/template.json"))
mid = np.array([p["mid"] for p in P if p.get("ok")])
fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
ax[0].hist(mid, bins=np.arange(-300, 150, 5), color="#3b6ea5"); ax[0].set_xlabel("cents re 340 Hz (per-akshara median, nucleus centre)"); ax[0].set_ylabel("aksharas")
ax[0].set_title(f"pitch set, n={len(mid)}")
for par, c in (("odd", "#c0392b"), ("even", "#2471a3")):
    t = T["template_by_parity"][par]; x = np.arange(1, 9)
    ax[1].errorbar(x + (0.06 if par == "odd" else -0.06), [d["median"] for d in t], yerr=[[d["median"] - d["iqr"][0] for d in t], [d["iqr"][1] - d["median"] for d in t]], fmt="o-", color=c, label=f"{par} padas (a,c)" if par == "odd" else "even padas (b,d)")
ax[1].set_xlabel("position in pada"); ax[1].set_ylabel("cents re 340 Hz (median, IQR)"); ax[1].legend(); ax[1].set_title("anushtubh position template (one recording)")
fig.tight_layout(); fig.savefig(f"{PL}/pitch_set_and_template.png", dpi=110)
big = [p for p in P if p.get("rng", 0) >= 50 and "rngPraat" in p and "rngPyin" in p]
conf = [p for p in big if p["rngPraat"] >= 40 and p["rngPyin"] >= 40]
print("nuclei with clean-track range>=50 and both trackers available:", len(big), "confirmed by both:", len(conf), f"{len(conf)/len(big):.2f}")
allr = [p for p in P if p.get("rng") is not None]; print("nuclei with range:", len(allr), "share >=50 confirmed by both:", f"{len(conf)/len(allr):.4f}")
