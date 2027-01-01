"""audit_04c: P-03 (drone lines from pause audio), P-09, P-12, P-16, P-17, P-14 re-measured on own clean track (same construction as audit_04b)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
from scipy import stats
import audit_common as C
exec(open('audit_04b_pitch.py').read().split("# P-01")[0].split("out = {}")[0])  # imports + loads (a, P, pr, py, tt, fp, fy ...)
out = {}
x = C.audio16()
seg = np.concatenate([x[int(p['startS']*16000)+800:int(p['endS']*16000)-800] for p in P['majorPauses'] if p['durationS'] > 0.3])
f, S = ss.welch(seg, 16000, nperseg=2**17, noverlap=2**16, window='hann')
def peak(lo, hi):
    m = (f >= lo) & (f <= hi); i = np.where(m)[0][S[m].argmax()]
    y0, y1, y2 = np.log(S[i-1:i+2]); d = 0.5*(y0-y2)/(y0-2*y1+y2); return float(f[i]+d*(f[1]-f[0]))
a1, a2 = peak(110, 117), peak(166, 174)
out['P03'] = {"pauseAudio_s": len(seg)/16000, "line1_Hz": a1, "line2_Hz": a2, "ratio": a2/a1}
# clean track
both = (fp > 0) & (fy > 0); dd = np.abs(1200*np.log2(np.where(both, fp, 1)/np.where(both, fy, 1))); ok = both & (dd < 50)
ing = np.zeros(len(tt), bool)
for r in a: ing[np.searchsorted(tt, r['groupStartS']):np.searchsorted(tt, r['voiceEndS'])] = True
clean = np.where(ok & ing, 1200*np.log2(np.where(ok, 0.5*(fp+fy), 1)/340.0), np.nan)
byri = {r['ri']: r for r in a}
def window(r, fr0, fr1):
    s, w = r['nucleusStartS'], r['nucleusEndS']-r['nucleusStartS']
    i0, i1 = np.searchsorted(tt, s+fr0*w), np.searchsorted(tt, s+fr1*w); v = clean[i0:i1]; return v[~np.isnan(v)]
def pitch(r, a0=.25, a1=.75):
    if not r['nucleusOk']: return np.nan
    v = window(r, a0, a1); return float(np.median(v)) if len(v) >= 3 else np.nan
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
# P-09: odd pada position1 by weight; level classes thresholds -100 / 40
cls = lambda v: 'L' if v < -100 else ('M' if v < 40 else 'H')
cnt = collections.defaultdict(collections.Counter)
for g, rs in G.items():
    if len(rs) == 16 and rs[0]['metre'] == 'anushtubh':
        r = rs[0]; v = pitch(r)
        if not np.isnan(v): cnt[r['weight']][cls(v)] += 1
out['P09'] = {k: dict(v) for k, v in cnt.items()}
# P-16 step sizes, P-12 final-syllable drift, P-17 range
steps_chg, steps_same = [], []
tm = {0: 'MHMHMLMH', 1: 'LMLMMHMM'}
for g, rs in G.items():
    if len(rs) == 16 and rs[0]['metre'] == 'anushtubh':
        for pi in (0, 1):
            pd_ = rs[8*pi:8*pi+8]; vs = [pitch(r) for r in pd_]
            for j in range(7):
                if np.isnan(vs[j]) or np.isnan(vs[j+1]): continue
                (steps_chg if tm[pi][j] != tm[pi][j+1] else steps_same).append(abs(vs[j+1]-vs[j]))
out['P16'] = {"changes_n": len(steps_chg), "changes_median": float(np.median(steps_chg)), "same_n": len(steps_same), "same_median": float(np.median(steps_same)), "same_p90": float(np.percentile(steps_same, 90))}
# first-third displacement toward previous note when level changes
disp = []
for g, rs in G.items():
    for r0, r1 in zip(rs, rs[1:]):
        if r1['isPadaFinal'] and False: pass
        p0, p1 = pitch(r0), pitch(r1)
        if np.isnan(p0) or np.isnan(p1) or abs(p1-p0) < 100 or not r1['nucleusOk']: continue
        v = window(r1, 0, 1/3)
        if len(v) >= 3: disp.append((np.median(v)-p1)/(p0-p1))
out['P16']['first_third_displacement_toward_previous_note_fraction_median'] = float(np.median(disp)); out['P16']['n_disp'] = len(disp)
# P-12: late minus early inside nucleus for pada-final vs others
fin, oth = [], []
for r in a:
    if not r['nucleusOk'] or r['extraMetrical']: continue
    e1, l1 = window(r, .1, .4), window(r, .6, .9)
    if len(e1) >= 3 and len(l1) >= 3:
        (fin if r['isPadaFinal'] else oth).append(np.median(l1)-np.median(e1))
def cb(v, w): 
    rng = np.random.default_rng(C.SEED); v = np.array(v); w = np.array(w)
    return [float(np.percentile([np.median(rng.choice(v, len(v)))-np.median(rng.choice(w, len(w))) for _ in range(1000)], q)) for q in (2.5, 97.5)]
out['P12'] = {"final_n": len(fin), "other_n": len(oth), "final_median": float(np.median(fin)), "other_median": float(np.median(oth)), "diff": float(np.median(fin)-np.median(oth)), "ci_iid": cb(fin, oth)}
# P-17: within-nucleus range of clean frames p90-p10
rg = []
for r in a:
    if r['nucleusOk']:
        v = window(r, 0, 1)
        if len(v) >= 6: rg.append(np.percentile(v, 90)-np.percentile(v, 10))
out['P17'] = {"n": len(rg), "median": float(np.median(rg)), "p95": float(np.percentile(rg, 95)), "frac_ge50": float((np.array(rg) >= 50).mean())}
# P-14 prose
levels = {'prose': [], 'verse': []}
ch = {'prose': [], 'verse': []}
for g, rs in G.items():
    k = 'prose' if rs[0]['kind'] == 'prose' else 'verse'
    vs = [pitch(r) for r in rs]
    levels[k] += [cls(v) for v in vs if not np.isnan(v)]
    for u, w in zip(vs, vs[1:]):
        if not np.isnan(u) and not np.isnan(w): ch[k].append(cls(u) != cls(w))
out['P14'] = {k: {"n": len(v), "H_share": float(np.mean([x == 'H' for x in v]))} for k, v in levels.items()}
out['P14']['level_change_rate'] = {k: [len(v), float(np.mean(v))] for k, v in ch.items()}
json.dump(out, open(C.OUT+"/audit_04c_pitch_more.json", "w"), indent=1, default=float); print(json.dumps(out, indent=1, default=float))
