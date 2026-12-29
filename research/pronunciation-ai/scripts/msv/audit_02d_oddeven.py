"""audit_02d: R-12 odd vs even pada pace, and R-18 pace of other metres vs anushtubh, measured as seconds per matra from first onset to last-but-one onset (no ring-out)."""
import sys, json, collections; sys.path.insert(0, '.')
import numpy as np
from scipy import stats
import audit_common as C
a = C.load_align(); G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
mat = lambda r: 1 if r['weight'] == 'laghu' else 2
pa, pb = [], []
gi = []
for g, rs in G.items():
    if len(rs) == 16 and rs[0]['metre'] == 'anushtubh':
        A = rs[:8]; B = rs[8:]
        pa.append((A[-1]['startS']-A[0]['startS'])/sum(mat(r) for r in A[:-1])); pb.append((B[-2]['startS']-B[0]['startS'])/sum(mat(r) for r in B[:-2]) if False else (B[-1]['startS']-B[0]['startS'])/sum(mat(r) for r in B[:-1]))
        gi.append(g)
pa, pb = np.array(pa), np.array(pb)
d = pb-pa; rng = np.random.default_rng(C.SEED)
out = {"n": len(pa), "pada_a_s_per_matra": float(pa.mean()), "pada_b_s_per_matra": float(pb.mean()), "diff_b_minus_a_mean": float(d.mean()),
       "ci": [float(np.percentile([rng.choice(d, len(d)).mean() for _ in range(2000)], q)) for q in (2.5, 97.5)], "paired_wilcoxon_p": float(stats.wilcoxon(d).pvalue),
       "note": "pada a: first onset of pada a to first onset of pada b over matras of pada a (8 aksharas, continues into b so no pause); pada b: first onset of pada b to onset of its LAST akshara over its first 7 aksharas"}
# in pada a, measure same as b for fairness: first->last onset within a over first 7
pa2 = np.array([(rs[7]['startS']-rs[0]['startS'])/sum(mat(r) for r in rs[:7]) for rs in (G[g] for g in gi)])
pb2 = np.array([(rs[15]['startS']-rs[8]['startS'])/sum(mat(r) for r in rs[8:15]) for rs in (G[g] for g in gi)])
out['like_for_like_first7_a_vs_b'] = {"a": float(pa2.mean()), "b": float(pb2.mean()), "diff": float((pb2-pa2).mean()), "wilcoxon_p": float(stats.wilcoxon(pb2-pa2).pvalue)}
# R-18 other metres s/matra, per group first->last onset aksharas/s
by = collections.defaultdict(list)
for g, rs in G.items():
    if len(rs) >= 8 and rs[0]['kind'] != 'label': by[rs[0]['metre']].append((len(rs)-1)/(rs[-1]['startS']-rs[0]['startS']))
out['R18_first_to_last_onset_akshara_per_s'] = {k: [len(v), float(np.mean(v))] for k, v in by.items()}
print(json.dumps(out, indent=1)); json.dump(out, open(C.OUT+"/audit_02d_oddeven.json", "w"), indent=1)
