"""audit_01f: direct check of the FIRST akshara of each breath group (376): voice onset taken from the envelope (first frame after the preceding gap where level rises
above floor+8 dB, own threshold, scanning from 100 ms before the claimed start). Compare the claimed startS (MMS) and ctcStartS with that. A rough ground truth for onsets after a pause
(initial consonant may be weaker than the vowel, so some lead is expected)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']; a = C.load_align(); floor = np.percentile(e, 3)
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
res = {8: [], 12: []}; dd = {8: [], 12: []}
for off in (8, 12):
    thr = floor+off
    for g, rs in G.items():
        r = rs[0]; i0 = np.searchsorted(t, r['startS']-0.3); i1 = np.searchsorted(t, r['startS']+0.3)
        seg = e[i0:i1]; ab = np.where(seg > thr)[0]
        if len(ab) == 0 or ab[0] == 0: res[off].append(np.nan); dd[off].append(np.nan); continue
        up = t[i0+ab[0]]
        res[off].append(r['startS']-up); dd[off].append((r['ctcStartS']-up) if r['ctcStartKind'] == 'own' else np.nan)
out = {}
for off in (8, 12):
    v = np.array(res[off]); w = np.array(dd[off]); v2 = v[~np.isnan(v)]
    out[f"thr+{off}"] = {"n": len(v2), "median_claimedStart_minus_voiceOnset_ms": 1000*float(np.median(v2)), "mad_ms": 1000*float(np.median(np.abs(v2-np.median(v2)))),
                         "frac_abs_gt60_after_bias": float((np.abs(v2-np.median(v2)) > .06).mean()), "frac_abs_gt100_after_bias": float((np.abs(v2-np.median(v2)) > .10).mean()),
                         "ctc_median_ms": 1000*float(np.nanmedian(w)), "ctc_frac_gt60_after_bias": float((np.abs(w-np.nanmedian(w)) > .06)[~np.isnan(w)].mean())}
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_01f_group_onsets.json", "w"), indent=1)
