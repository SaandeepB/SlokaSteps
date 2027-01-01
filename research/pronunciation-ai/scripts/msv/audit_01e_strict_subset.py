"""audit_01e: calibrate the acoustic mismatch rate of audit_01c: rate of |nearest envelope peak - nucleus midpoint - median bias| > 60 ms for subsets of increasing aligner agreement.
If the strictest subset (both aligners within 20 ms, exact decode) shows the same rate as the rest, the rate is mostly the detector's own scatter, not alignment error."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
d = json.load(open(C.OUT+"/audit_01c_offsets.json")); a = C.load_align()
import scipy.signal as ss
E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
peaks = {}
for g, rs in G.items():
    i0, i1 = np.searchsorted(t, rs[0]['groupStartS']-0.2), np.searchsorted(t, rs[0]['voiceEndS']+0.2)
    pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16); peaks[g] = t[i0+pk]
def mid(r): return 0.5*(r['nucleusStartS']+r['nucleusEndS']) if r['nucleusOk'] else 0.5*(r['startS']+r['endS'])
off = np.array([(lambda p, m: (p-m)[np.abs(p-m).argmin()])(peaks[r['g']], mid(r)) for r in a]); med = np.median(off)
sd = np.array([abs(r['startDisagreementMs']) if r['startDisagreementMs'] is not None else 999 for r in a]); sd2 = np.array([abs(r['mmsShiftDisagreementMs'] or 0) for r in a])
dm = np.array([r['decodeMatch'] for r in a]); rel = np.array([r['reliable'] for r in a]); isn = np.array([r['nucleusOk'] for r in a])
subs = {"all": np.ones(len(a), bool), "reliable": rel, "strict: both aligners within 20 ms, exact decode, MMS shift 0": (sd <= 20) & (dm == 'exact') & (sd2 == 0),
        "aligners differ >=80 ms": sd >= 80, "decode del": dm == 'del'}
out = {k: {"n": int(m.sum()), "gt60": float((np.abs(off[m]-med) > .06).mean()), "gt40": float((np.abs(off[m]-med) > .04).mean()), "mad_ms": 1000*float(np.median(np.abs(off[m]-med)))} for k, m in subs.items()}
# by nucleus duration (short nuclei have tighter expected peak position)
for lo, hi in ((0, .1), (.1, .15), (.15, .25), (.25, 9)):
    m = np.array([isn[i] and lo <= (a[i]['nucleusEndS']-a[i]['nucleusStartS']) < hi for i in range(len(a))]); out[f"nucleus {lo}-{hi}s"] = {"n": int(m.sum()), "gt60": float((np.abs(off[m]-med) > .06).mean())}
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_01e_strict_subset.json", "w"), indent=1)
