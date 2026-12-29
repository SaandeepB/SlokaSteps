"""audit_02b: how well do envelope-peak intervals track the aligned vowel IOIs? (diagnoses the envelope-based guru/laghu ratio)"""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np, scipy.signal as ss
from scipy import stats
import audit_common as C
a = C.load_align(); E = np.load(C.OUT+"/envelope.npz"); t, e = E['t'], E['e']
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
xs, ys, wt, grp = [], [], [], []
for g, rs in G.items():
    i0, i1 = np.searchsorted(t, rs[0]['groupStartS']-0.05), np.searchsorted(t, rs[0]['voiceEndS']+0.05)
    for prom in (3.0,):
        pk, _ = ss.find_peaks(e[i0:i1], prominence=prom, distance=16); pk = t[i0+pk]
    if len(pk) != len(rs): continue
    for k in range(len(rs)-1):
        r = rs[k]
        if r['vowelIoiS'] is None or r['isPadaFinal'] or r['extraMetrical']: continue
        xs.append(r['vowelIoiS']); ys.append(pk[k+1]-pk[k]); wt.append(r['weight']); grp.append(g)
xs, ys = np.array(xs), np.array(ys)
print("n", len(xs), "corr(vv, peakIOI)", np.corrcoef(xs, ys)[0, 1], "median |diff| ms", 1000*np.median(np.abs(xs-ys)))
print("peak-vs-aligned IOI mean laghu/guru", [ (w, 1000*ys[np.array(wt)==w].mean(), 1000*xs[np.array(wt)==w].mean()) for w in ('laghu','guru')])
# within the SAME aksharas: ratio guru/laghu under aligned vv vs peak IOI
for nm, v in (("alignedVV", xs), ("peakIOI", ys)):
    L = v[np.array(wt) == 'laghu']; Gu = v[np.array(wt) == 'guru']; print(nm, "ratio", Gu.mean()/L.mean(), "median ratio", np.median(Gu)/np.median(L), "AUC", stats.mannwhitneyu(Gu, L).statistic/(len(Gu)*len(L)))
# alternative independent: sum of IOIs over a pada vs matras (does the envelope total time scale w/ matras)? use group: peak time spans per matra
