"""Statistics on stops_tokens.csv: (1) validation: voiced vs voiceless unaspirated; (2) aspirated vs unaspirated, place-matched.
Headline = reliable aksharas; also prints all tokens as a sensitivity check. Run: python -I cons_05_stops_stats.py"""
import sys, os, csv, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
rows = list(csv.DictReader(open(c.OUT + '/stops_tokens.csv')))
def vals(sel, key): return np.array([float(r[key]) for r in sel])
RES = {}
def summ(tag, label, A, B, key):
    a, b = vals(A, key), vals(B, key)
    if len(a) < 5 or len(b) < 5:
        print(f'  {label:34s} {key:9s} nA={len(a)} nB={len(b)} (too few)'); return
    au = c.auc(a, b); lo, hi = c.auc_ci(a, b)
    ma, mb = np.median(a), np.median(b); cia, cib = c.boot_ci(a), c.boot_ci(b)
    print(f'  {label:34s} {key:9s} nA={len(a):4d} nB={len(b):4d} medA={ma:6.1f} [{cia[0]:.1f},{cia[1]:.1f}] medB={mb:6.1f} [{cib[0]:.1f},{cib[1]:.1f}] AUC(A>B)={au:.2f} [{lo:.2f},{hi:.2f}]')
    RES[f'{tag}|{label}|{key}'] = dict(nA=len(a), nB=len(b), medA=float(ma), medB=float(mb), auc=au, aucCI=[lo, hi])
for rel in (True, False):
    R = [r for r in rows if (not rel or r['reliable'] == '1')]; tag = 'reliable' if rel else 'all'
    print('\n#####', 'RELIABLE ONLY' if rel else 'ALL TOKENS (sensitivity)', 'n=', len(R))
    V = lambda cs: [r for r in R if r['cons'] in cs]
    print('VALIDATION voiceless-unasp (A) vs voiced-unasp (B): (A>B expected for vot; A<B expected for closureL)')
    for k in ['closureL', 'vot', 'aspRatio']:
        summ(tag, 'k c t p  vs  g j d b', V(['k', 'c', 't', 'p']), V(['g', 'j', 'd', 'b']), k)
    print('ASPIRATION  (A = aspirated, B = plain partner; A>B expected for vot and aspRatio)')
    for nm, a_, b_ in [('kh vs k', ['kh'], ['k']), ('th vs t', ['th'], ['t']), ('voiceless asp (kh th) vs plain (k c t p)', ['kh', 'th', 'ch', 'Th'], ['k', 'c', 't', 'p']),
                       ('gh vs g', ['gh'], ['g']), ('dh vs d', ['dh'], ['d']), ('bh vs b', ['bh'], ['b']),
                       ('voiced asp (gh dh bh) vs plain (g d b)', ['gh', 'dh', 'bh'], ['g', 'd', 'b'])]:
        for k in ['vot', 'aspRatio', 'closureL']:
            summ(tag, nm, V(a_), V(b_), k)
json.dump(RES, open(c.OUT + '/stops_stats.json', 'w'), indent=1)
