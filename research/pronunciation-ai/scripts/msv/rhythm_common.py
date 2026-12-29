"""
rhythm_common.py -- shared loaders and helpers of the RHYTHM / METRE / PAUSES stage (import only).

Reads the private alignment data under ~/SlokaSteps/ml/msv/align (never copied into the repo) and
writes only under ~/SlokaSteps/ml/msv/analysis/rhythm.

Definitions used by every rhythm_*.py script (see report 16):
  * akshara     = one orthographic record of alignment.json (a closing consonant sits in the NEXT record).
  * matra       = laghu 1, guru 2 (the record's own `weight`).
  * phonetic syllable ("psyl") = metrical syllable: the akshara's vowel with its own onset, mark and coda,
                  PLUS the first consonant of the next akshara's onset cluster (the closing consonant of an
                  intervocalic cluster belongs to the preceding syllable). Its start is the time of the
                  SECOND onset character when the akshara's onset is a cluster and the akshara is not first
                  in its breath group; otherwise the akshara's startS. Duration = start of next psyl minus start.
  * vv          = vowelIoiS from the alignment (vowel onset to next vowel onset; independent of how a cluster
                  is split).  This is the sensitivity / robustness measure for psyl.
  * orth        = durationS (akshara start to next akshara start).
  Every duration of a group's LAST akshara runs to the voice end (ring-out included) and is kept apart.
"""
from __future__ import annotations

import json
import os
import random
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
MSV = os.path.join(ML, "msv")
ALIGN = os.path.join(MSV, "align")
OUT = os.path.join(MSV, "analysis", "rhythm")
os.makedirs(OUT, exist_ok=True)
SEED = 20261221
VIRAMA = "\u094d"

# Devanagari consonant -> internal symbol (same table the alignment stage used) and symbol -> roman
# letters sent to MMS_FA (profile adopted by the alignment stage). Only the LENGTH in letters is used,
# to find where the second consonant of an onset cluster starts in `chars`.
_CONS = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng", "च": "c", "छ": "ch", "ज": "j", "झ": "jh", "ञ": "ny",
         "ट": "T", "ठ": "Th", "ड": "D", "ढ": "Dh", "ण": "N", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
         "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v",
         "श": "sh", "ष": "S", "स": "s", "ह": "h", "ळ": "L"}


def _profile() -> dict:
    return json.load(open(os.path.join(ALIGN, "mms_roman_profile.json"), encoding="utf-8"))["profile"]


def load():
    """Return (aks, groups, majors, shorts, lines). aks = list of dict with derived fields."""
    a = json.load(open(os.path.join(ALIGN, "alignment.json"), encoding="utf-8"))["aksharas"]
    p = json.load(open(os.path.join(ALIGN, "pauses.json"), encoding="utf-8"))
    lines = json.load(open(os.path.join(ALIGN, "as_recited.json"), encoding="utf-8"))["lines"]
    prof = _profile()
    for x in a:
        x["matra"] = 2 if x["weight"] == "guru" else 1
        # a cluster is written "क" + virama + "ल"; dropping the virama leaves the consonant letters
        cons = [c for c in x["onset"].replace(VIRAMA, "") ]
        lens = [len(prof[_CONS[c]]) for c in cons if c in _CONS]
        onset_chars = [c for c in x["chars"] if c[1] == "onset"]
        x["nOnsetCons"] = len(lens)
        x["onsetCharsOk"] = (sum(lens) == len(onset_chars)) if lens else (len(onset_chars) == 0)
        x["secondOnsetS"] = (onset_chars[lens[0]][2] if len(lens) >= 2 and x["onsetCharsOk"] and len(onset_chars) > lens[0] else None)
    groups = {}
    for x in a:
        groups.setdefault(x["g"], []).append(x)
    for g, xs in groups.items():
        for j, x in enumerate(xs):
            nxt = xs[j + 1] if j + 1 < len(xs) else None
            # psyl start of x and of the next akshara
            x["psylStartS"] = (x["secondOnsetS"] if (not x["isGroupFirst"] and x["secondOnsetS"] is not None) else
                               (x["startS"] if (x["isGroupFirst"] or x["nOnsetCons"] < 2) else None))
        for j, x in enumerate(xs):
            nxt = xs[j + 1] if j + 1 < len(xs) else None
            if nxt is None or x["psylStartS"] is None or nxt["psylStartS"] is None:
                x["psylDurS"] = None
            else:
                x["psylDurS"] = round(nxt["psylStartS"] - x["psylStartS"], 4)
            x["vvS"] = x.get("vowelIoiS")
            x["origS"] = x["durationS"] if nxt is not None else None
            x["groupLastSpanS"] = round(x["voiceEndS"] - x["startS"], 4) if nxt is None else None
    return a, groups, p["majorPauses"], p["shortPauses"], lines


# ----------------------------------------------------------------------------- statistics
def boot_ci(clusters: list[list[float]], stat=np.mean, n_boot: int = 2000, seed: int = SEED):
    """Cluster bootstrap (resample whole clusters, e.g. lines) -> (point, lo95, hi95)."""
    rng = random.Random(seed)
    cl = [c for c in clusters if len(c)]
    if not cl:
        return (None, None, None)
    allv = [v for c in cl for v in c]
    pt = float(stat(allv))
    vals = []
    for _ in range(n_boot):
        s = [cl[rng.randrange(len(cl))] for _ in cl]
        vv = [v for c in s for v in c]
        vals.append(float(stat(vv)))
    return (pt, float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def boot_ratio(num_clusters, den_clusters, n_boot: int = 2000, seed: int = SEED):
    """Bootstrap CI of mean(num)/mean(den) where num and den are lists-of-lists aligned by cluster id
    (same clusters resampled together; a cluster may have an empty list in one of them)."""
    rng = random.Random(seed)
    k = len(num_clusters)
    def r(idx):
        n = [v for i in idx for v in num_clusters[i]]
        d = [v for i in idx for v in den_clusters[i]]
        return float(np.mean(n) / np.mean(d)) if n and d else float("nan")
    pt = r(range(k))
    vals = [r([rng.randrange(k) for _ in range(k)]) for _ in range(n_boot)]
    vals = [v for v in vals if v == v]
    return pt, float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def fmt(t, d=3):
    if t is None or t[0] is None:
        return "n/a"
    return f"{t[0]:.{d}f} [{t[1]:.{d}f}, {t[2]:.{d}f}]"


def pct(v, qs=(10, 25, 50, 75, 90)):
    v = np.asarray(v, dtype=float)
    return {f"p{q}": round(float(np.percentile(v, q)), 3) for q in qs} if len(v) else {}


def dump(obj, name):
    path = os.path.join(OUT, name)
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("wrote", path)
    return path
