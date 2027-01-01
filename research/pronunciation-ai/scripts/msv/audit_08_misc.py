"""audit_08: R-16 counts, R-19 Shukla syllable table, P-08 template stability by section and 5-minute block (own pitch track), P-20 spec-file existence."""
import sys, json, collections, os; sys.path.insert(0, '.')
import numpy as np
import audit_common as C
a = C.load_align(); out = {}; byri = {r['ri']: r for r in a}
G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
n16 = [rs for rs in G.values() if len(rs) == 16]
out['R16'] = {"groups": len(G), "len16_all_metres": len(n16), "len16_anushtubh": sum(rs[0]['metre'] == 'anushtubh' for rs in n16),
              "groups_with_a_16_aksharas_line_inside(>=16 and exactly one line instance of 16)": sum(1 for rs in G.values() if len({r['lineInstance'] for r in rs}) == 1 and len(rs) == 16),
              "lengthHist": dict(sorted(collections.Counter(len(rs) for rs in G.values()).items()))}
# R-19
sh = [r for r in a if r['lineId'] in ('inv-v001.1', 'inv-v001.2') and r['lineRepeat'] == 1]
R19 = {}
for lid in ('inv-v001.1', 'inv-v001.2'):
    ls = [r for r in sh if r['lineId'] == lid]; body = ls[:-1]
    L = [r['vowelIoiS'] for r in body if r['weight'] == 'laghu' and r['vowelIoiS']]; Gu = [r['vowelIoiS'] for r in body if r['weight'] == 'guru' and r['vowelIoiS']]
    R19[lid] = {"nL": len(L), "nG": len(Gu), "laghu_ms_vv": 1000*float(np.mean(L)), "guru_ms_vv": 1000*float(np.mean(Gu)), "final_syllable_onset_to_voice_end_ms": 1000*(ls[-1]['voiceEndS']-ls[-1]['startS'])}
all16 = [rs for rs in G.values() if len(rs) == 16 and rs[0]['metre'] == 'anushtubh']; fe = np.array([1000*(rs[-1]['voiceEndS']-rs[-1]['startS']) for rs in all16])
for lid in R19: R19[lid]['final_percentile_among_310'] = float((fe < R19[lid]['final_syllable_onset_to_voice_end_ms']).mean()*100)
out['R19'] = R19
# P-08
pr = np.load(C.OUT+"/f0_praat.npz"); py = np.load(C.OUT+"/f0_pyin.npz"); n = min(len(pr['t']), len(py['t'])); tt = pr['t'][:n]; fp, fy = pr['f0'][:n], py['f0'][:n]
ok = (fp > 0) & (fy > 0); dd = np.abs(1200*np.log2(np.where(ok, fp, 1)/np.where(ok, fy, 1))); ok &= dd < 50
cl = np.where(ok, 1200*np.log2(np.where(ok, 0.5*(fp+fy), 1)/340.0), np.nan)
def pit(r):
    if not r['nucleusOk']: return np.nan
    w = r['nucleusEndS']-r['nucleusStartS']; v = cl[np.searchsorted(tt, r['nucleusStartS']+.25*w):np.searchsorted(tt, r['nucleusStartS']+.75*w)]; v = v[~np.isnan(v)]
    return float(np.median(v)) if len(v) >= 3 else np.nan
cen = np.array([-200., 0., 80.]); lvl = lambda x: int(np.abs(cen-x).argmin())
tm = {0: [1, 2, 1, 2, 1, 0, 1, 2], 1: [0, 1, 0, 1, 1, 2, 1, 1]}
hit = collections.defaultdict(lambda: [0, 0])
for rs in all16:
    for pi in (0, 1):
        for j in range(8):
            v = pit(rs[8*pi+j])
            if np.isnan(v): continue
            for key in (rs[0]['part'], f"block{int(rs[0]['startS']//300)}", f"unit-type:{rs[0]['unitId'][:3]}"):
                hit[key][1] += 1; hit[key][0] += (lvl(v) == tm[pi][j])
out['P08_levelAccuracy_by_section_and_block'] = {k: [v[1], round(v[0]/v[1], 4)] for k, v in sorted(hit.items())}
# P-20
spec = '/Users/bodas/conductor/workspaces/slokasteps/cambridge/research/pronunciation-ai/scripts/tune/specs/measured-msv-anushtubh.json'
out['P20'] = {"specExists": os.path.exists(spec)}
if out['P20']['specExists']:
    d = json.load(open(spec)); out['P20']['topKeys'] = list(d.keys())[:12]; out['P20']['basedOnRecording'] = d.get('basedOnRecording')
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_08_misc.json", "w"), indent=1)
