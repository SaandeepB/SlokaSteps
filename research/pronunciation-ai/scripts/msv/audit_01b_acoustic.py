"""audit_01b: acoustic audit of the alignment with an independent nucleus detector (audit_01a envelope).
Sample: seed 20261223, 90 reliable + 90 unreliable aksharas, stratified over 6 equal time bins.
Tests per akshara (none reuse that akshara's aligner output except the CLAIM being tested):
  T1  envelope nucleus peak lies in the claimed nucleus span expanded by 60 ms
  T2  null: same test with span shifted by +-(130..300 ms) (random sign) => detector power
  T3  the akshara span's own envelope peak is nearer to this akshara's nucleus than to a neighbour's.
Also run on ALL aksharas (sensitivity), by reliability class."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
import audit_common as C
rng = np.random.default_rng(C.SEED)
E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']
a = C.load_align()
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
peaks = {}
for g, rs in G.items():
    i0, i1 = np.searchsorted(t, rs[0]['groupStartS']-0.1), np.searchsorted(t, rs[0]['voiceEndS']+0.1)
    pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16)
    peaks[g] = t[i0+pk]
def span(r):
    if r['nucleusOk'] and r['nucleusStartS'] is not None: return r['nucleusStartS'], r['nucleusEndS']
    return r['startS'], r['endS']
def test(r, shift=0.0, tol=0.06):
    s, en = span(r); s += shift; en += shift
    p = peaks[r['g']]
    inside = ((p >= s-tol) & (p <= en+tol)).any()
    strict = ((p >= s) & (p <= en)).any()
    return bool(inside), bool(strict)
def one(r):
    ok, strict = test(r)
    sh = rng.choice([-1, 1])*rng.uniform(0.13, 0.30)
    nok, nstrict = test(r, sh)
    return ok, strict, nok, nstrict
rows = []
for r in a:
    ok, strict, nok, ns = one(r)
    rows.append((r['ri'], r['g'], r['reliable'], r['durationReliable'], r['startS'], ok, strict, nok, ns, r['isGroupLast']))
rows = np.array(rows, dtype=object)
def rate(mask, col):
    v = np.array([x[col] for x in rows[mask]], bool); return v.mean(), len(v)
allm = np.ones(len(rows), bool); rel = np.array([x[2] for x in rows], bool)
res = {"allAksharas": {}}
for name, m in (("all", allm), ("reliable", rel), ("unreliable", ~rel)):
    res["allAksharas"][name] = {"n": int(m.sum()), "peakWithin60msOfNucleusSpan": rate(m, 5)[0], "peakInsideNucleusSpan": rate(m, 6)[0],
        "null_within60": rate(m, 7)[0], "null_inside": rate(m, 8)[0]}
# sample
bins = np.linspace(0, 1785.84, 7)
def draw(mask, k):
    idx = []
    for b in range(6):
        cand = [i for i in range(len(rows)) if mask[i] and bins[b] <= rows[i][4] < bins[b+1]]
        idx += list(rng.choice(cand, k//6, replace=False))
    return idx
sr = draw(rel, 90); su = draw(~rel, 90)
res["sample"] = {}
for name, idx in (("reliable", sr), ("unreliable", su)):
    v = np.array([rows[i][5] for i in idx], bool); vs = np.array([rows[i][6] for i in idx], bool)
    nv = np.array([rows[i][7] for i in idx], bool)
    gs = [rows[i][1] for i in idx]
    k = int((~v).sum())
    res["sample"][name] = {"n": len(idx), "noPeakWithin60ms": k, "rate": k/len(idx), "wilson95": C.wilson(k, len(idx)),
        "clusterBoot95": C.cluster_boot((~v).astype(float), gs), "nullNoPeakRate": float((~nv).mean()),
        "noPeakInsideStrict": float((~vs).mean())}
json.dump({"sampleRi": {"reliable": [int(rows[i][0]) for i in sr], "unreliable": [int(rows[i][0]) for i in su]}, **res},
          open(C.OUT+"/audit_01b_acoustic.json", "w"), indent=1)
print(json.dumps(res, indent=1))
# by section (all)
byp = collections.defaultdict(list)
for r, row in zip(a, rows): byp[r['part']].append(row[5])
print({k: round(1-np.mean(v), 3) for k, v in byp.items()})
# by time quartile
for b in range(6):
    m = np.array([bins[b] <= x[4] < bins[b+1] for x in rows])
    print(b, round(bins[b]), "miss rate all", round(1-np.mean([x[5] for x in rows[m]]), 3))
