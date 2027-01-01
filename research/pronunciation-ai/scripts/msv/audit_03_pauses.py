"""audit_03: own pause detector on the 500-3500 Hz envelope (audit_01a). A 'gap' = a run of 5 ms frames with level < THR dB.
THR chosen from the file itself: floor = 3rd percentile of the envelope (-46 dB); THR = floor + 8 dB. Sensitivity at +6 and +10.
Tests R-14 (pause length after half-verse/verse), R-15 (pada ends, word boundaries, half-verse ends), C-11 (word boundaries inside pada)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
a = C.load_align(); E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']; byri = {r['ri']: r for r in a}
floor = np.percentile(e, 3)
def runs(thr):
    low = e < thr; d = np.diff(low.astype(int)); st = list(np.where(d == 1)[0]+1); en = list(np.where(d == -1)[0]+1)
    if low[0]: st = [0]+st
    if low[-1]: en = en+[len(low)]
    return [(t[s], t[min(x, len(t)-1)]) for s, x in zip(st, en)]
out = {"floor_dB": float(floor)}
for off in (6, 8, 10):
    thr = floor+off; R = runs(thr); rs_ = np.array(R)
    res = {"thr_dB": float(thr), "nRuns": len(R)}
    def gap_in(lo, hi, minlen=0.12):
        # longest low run overlapping [lo, hi]
        m = (rs_[:, 1] > lo) & (rs_[:, 0] < hi); 
        if not m.any(): return 0.0
        return float((rs_[m, 1]-rs_[m, 0]).max())
    # boundaries inside groups
    cats = collections.defaultdict(list)
    for r in a:
        nx = byri.get(r['ri']+1)
        if nx is None or nx['g'] != r['g']: continue
        lo, hi = r['nucleusStartS'] if r['nucleusOk'] else r['startS'], nx['startS']
        if r['boundaryAfter'] == 'pada-end': k = 'pada-end(inside group)'
        elif r['isWordFinal'] and r['boundaryAfter'] == 'inside-pada': k = 'word-boundary inside pada'
        elif r['boundaryAfter'] == 'inside-pada': k = 'within-word'
        else: k = r['boundaryAfter']
        cats[k].append(gap_in(lo, hi))
    for k, v in cats.items():
        v = np.array(v); res[k] = {"n": len(v), "ge120ms": int((v >= .12).sum()), "ge200ms": int((v >= .2).sum()), "ge300ms": int((v >= .3).sum()), "median_ms": 1000*float(np.median(v))}
    # group boundaries: gap length between voiceEnd of g and groupStart of g+1
    gb = collections.defaultdict(list); gaps = []
    gs = {}
    for r in a: gs.setdefault(r['g'], []).append(r)
    ks = sorted(gs)
    for k0, k1 in zip(ks, ks[1:]):
        last = gs[k0][-1]; first = gs[k1][0]
        lo, hi = last['voiceEndS']-0.1, first['groupStartS']+0.1
        m = (rs_[:, 1] > lo) & (rs_[:, 0] < hi)
        d = float((rs_[m, 1]-rs_[m, 0]).max()) if m.any() else 0.0
        cat = last['boundaryAfter']; gb[cat].append(d)
    res['groupBoundaries_own_gap_s'] = {k: {"n": len(v), "median": float(np.median(v)), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90)), "frac_ge120ms": float((np.array(v) >= .12).mean())} for k, v in gb.items()}
    out[f"thr+{off}"] = res
# alignment's own pause durations by boundary
P = C.load_pauses()['majorPauses']; pb = collections.defaultdict(list)
for p in P: pb[p['boundaryType']].append(p['durationS'])
out['alignmentPauses_by_boundaryType'] = {k: {"n": len(v), "median": float(np.median(v)), "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90))} for k, v in pb.items()}
allp = np.array([p['durationS'] for p in P]); out['alignmentPauses_all'] = {"n": len(allp), "p10": float(np.percentile(allp, 10)), "p50": float(np.median(allp)), "p90": float(np.percentile(allp, 90)), "min": float(allp.min()), "max": float(allp.max())}
# half-verse vs verse medians with a Mann-Whitney test
from scipy import stats
h = pb.get('half-verse-end', []); v = pb.get('verse-end', [])
if h and v: out['halfVsVerse_MWU_p'] = float(stats.mannwhitneyu(h, v).pvalue)
json.dump(out, open(C.OUT+"/audit_03_pauses.json", "w"), indent=1); print(json.dumps(out, indent=1))
