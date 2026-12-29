"""
rhythm_07_crosscheck.py -- does the laghu/guru separation survive a change of aligner?

The headline durations (rhythm_02) come from the primary aligner (MMS_FA). Here the same akshara-level contrast is recomputed
from (a) the second aligner (Su-srota CTC starts, 40 ms grid; only aksharas whose start AND next start are `own`, i.e. acoustically
supported) and (b) the MMS emissions on a window grid shifted by 5 s (mmsAltStartS). Orthographic durations only (start to next start),
body aksharas (not pada-final, not group-last), anushtubh. Ratio = mean guru / mean laghu with a cluster bootstrap by breath group.
This is a check of aligner dependence, not a ground-truth validation.
Run: source ~/SlokaSteps/ml/env.sh && python rhythm_07_crosscheck.py     Output: .../analysis/rhythm/crosscheck.json
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, *_ = R.load()
res = {"definition": __doc__}
for name, getter, need_own in (("primary MMS startS", lambda x, n: n["startS"] - x["startS"], False),
                                ("second aligner Su-srota CTC (own starts only)", lambda x, n: n["ctcStartS"] - x["ctcStartS"], True),
                                ("MMS on grid shifted 5 s", lambda x, n: n["mmsAltStartS"] - x["mmsAltStartS"], False)):
    lag, gur = {}, {}
    for xs in groups.values():
        for j in range(len(xs) - 1):
            x, n = xs[j], xs[j + 1]
            if x["metre"] != "anushtubh" or x["isPadaFinal"]:
                continue
            if need_own and not (x["ctcStartKind"] == "own" and n["ctcStartKind"] == "own"):
                continue
            d = getter(x, n)
            if d <= 0:
                continue
            (lag if x["weight"] == "laghu" else gur).setdefault(x["g"], []).append(d)
    gids = sorted(set(lag) | set(gur))
    num = [gur.get(g, []) for g in gids]
    den = [lag.get(g, []) for g in gids]
    pt = R.boot_ratio(num, den, 1000)
    L = [v for g in lag.values() for v in g]
    G = [v for g in gur.values() for v in g]
    from scipy.stats import mannwhitneyu
    auc = float(mannwhitneyu(G, L, alternative="greater").statistic / (len(G) * len(L)))
    res[name] = {"n_laghu": len(L), "n_guru": len(G), "laghu_mean_ms": round(1000 * float(np.mean(L)), 1), "guru_mean_ms": round(1000 * float(np.mean(G)), 1),
                 "ratio": round(pt[0], 3), "ci95": [round(pt[1], 3), round(pt[2], 3)], "auc_guru_longer": round(auc, 3)}
R.dump(res, "crosscheck.json")
for k, v in res.items():
    if k != "definition":
        print(k, v)
