"""audit_01c: signed offset between the nearest envelope nucleus peak and the claimed nucleus midpoint; null comparison;
per-group best-shift scan. All 6143 aksharas, then the audit sample (same seed/indices as audit_01b)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
import audit_common as C
E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']
a = C.load_align(); S = json.load(open(C.OUT+"/audit_01b_acoustic.json"))["sampleRi"]
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
peaks = {}
for g, rs in G.items():
    i0, i1 = np.searchsorted(t, rs[0]['groupStartS']-0.2), np.searchsorted(t, rs[0]['voiceEndS']+0.2)
    pk, _ = ss.find_peaks(e[i0:i1], prominence=3.0, distance=16); peaks[g] = t[i0+pk]
def mid(r):
    if r['nucleusOk'] and r['nucleusStartS'] is not None: return 0.5*(r['nucleusStartS']+r['nucleusEndS'])
    return 0.5*(r['startS']+r['endS'])
def off(r, shift=0.0):
    p = peaks[r['g']]; m = mid(r)+shift
    d = p-m; return float(d[np.abs(d).argmin()])
rng = np.random.default_rng(C.SEED+1)
off_all = np.array([off(r) for r in a]); null_all = np.array([off(r, rng.choice([-1, 1])*rng.uniform(0.13, 0.30)) for r in a])
rel = np.array([r['reliable'] for r in a])
out = {}
for nm, m in (("all", np.ones(len(a), bool)), ("reliable", rel), ("unreliable", ~rel)):
    o, nl = off_all[m], null_all[m]
    out[nm] = {"n": int(m.sum()), "medianOffsetMs": 1000*float(np.median(o)), "madMs": 1000*float(np.median(np.abs(o-np.median(o)))),
               "gt60msFromNucleusMid": float((np.abs(o) > 0.06).mean()), "gt100ms": float((np.abs(o) > 0.10).mean()),
               "null_gt60": float((np.abs(nl) > 0.06).mean()), "null_gt100": float((np.abs(nl) > 0.10).mean())}
# sample
for nm in ("reliable", "unreliable"):
    idx = S[nm]; o = np.array([off_all[i] for i in idx]); gs = [a[i]['g'] for i in idx]
    k = int((np.abs(o) > 0.06).sum())
    out["sample_"+nm] = {"n": len(idx), "gt60": k, "rate": k/len(idx), "wilson95": C.wilson(k, len(idx)),
                         "clusterBoot95": C.cluster_boot((np.abs(o) > 0.06).astype(float), gs), "medianOffsetMs": 1000*float(np.median(o))}
# per-group best shift: maximise number of peaks inside claimed nucleus spans
shifts = np.arange(-0.20, 0.2001, 0.01); best = []
for g, rs in G.items():
    p = peaks[g]; sc = []
    for s in shifts:
        c = 0
        for r in rs:
            m = mid(r)+s
            c += (np.abs(p-m).min() < 0.04)
        sc.append(c)
    sc = np.array(sc); best.append((g, float(shifts[sc.argmax()]), int(sc.max()), int(sc[len(shifts)//2]), len(rs), rs[0]['groupStartS']))
bs = np.array([b[1] for b in best])
out["groupBestShift"] = {"nGroups": len(best), "medianMs": 1000*float(np.median(bs)), "frac_abs_gt60ms": float((np.abs(bs) > 0.06).mean()),
                          "frac_abs_gt100ms": float((np.abs(bs) > 0.10).mean()), "frac_at_zero_within20": float((np.abs(bs) <= 0.02).mean())}
json.dump({"results": out, "groupBestShift": best}, open(C.OUT+"/audit_01c_offsets.json", "w"), indent=1)
print(json.dumps(out, indent=1))
# bias-corrected (subtract the global median offset)
med = np.median(off_all); bc = {}
for nm, m in (("all", np.ones(len(a), bool)), ("reliable", rel), ("unreliable", ~rel)):
    o = off_all[m]-med
    bc[nm] = {"gt60": float((np.abs(o) > 0.06).mean()), "gt100": float((np.abs(o) > 0.10).mean())}
for nm in ("reliable", "unreliable"):
    o = np.array([off_all[i] for i in S[nm]])-med; gs = [a[i]['g'] for i in S[nm]]
    k = int((np.abs(o) > 0.06).sum()); bc["sample_"+nm] = {"n": len(o), "gt60": k, "rate": k/len(o), "wilson95": C.wilson(k, len(o)), "clusterBoot95": C.cluster_boot((np.abs(o) > 0.06).astype(float), gs)}
# unreliable by cause
cause = collections.defaultdict(list)
for r in a:
    if not r['reliable']: cause[r['unreliableBecause'][0]].append(abs(off_all[r['ri']]-med) > 0.06)
bc["byFirstCause_gt60"] = {k: [len(v), float(np.mean(v))] for k, v in cause.items()}
print("BIAS-CORRECTED", json.dumps(bc, indent=1))
json.dump(bc, open(C.OUT+"/audit_01c_biascorrected.json", "w"), indent=1)
