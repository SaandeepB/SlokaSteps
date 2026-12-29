"""Breathy-voice cue after voiced aspirates. Measures in the 20-70 ms after voicing onset: Praat HNR (cc), H1-H2 (dB), and L/M spectral tilt.
Validation first: vowels after h (a breathy-voiced glottal fricative) vs after plain sonorants (m n v y r l), same vowel 'a'.
Tokens: single-onset, reliable, following vowel short/long 'a' only (अ, आ) so the vowel quality is held constant.
Run: python -I cons_06_breathy.py"""
import sys, os, json, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, parselmouth
from parselmouth.praat import call
import cons_common as c
import cons_04_stops as s4

y, sr = c.load_audio()
a = c.load_aks()
stop_rows = {int(r['ri']): r for r in csv.DictReader(open(c.OUT + '/stops_tokens.csv'))}
DELAY = [0.0]
def seg_feats(t0):
    t0 = t0 + DELAY[0]
    """features of the 50 ms of vowel starting at t0 (s)"""
    i0 = int((t0 - 0.06) * sr); i1 = int((t0 + 0.13) * sr)
    snd = parselmouth.Sound(y[i0:i1].astype(np.float64), sr)
    pit = snd.to_pitch_ac(time_step=0.005, pitch_floor=100, pitch_ceiling=500)
    hnr = snd.to_harmonicity_cc(time_step=0.005, minimum_pitch=100)
    tt = np.arange(0.06 + 0.02, 0.06 + 0.07, 0.005)
    h = [call(hnr, 'Get value at time', t, 'cubic') for t in tt]
    h = [v for v in h if np.isfinite(v)]
    f0s = [call(pit, 'Get value at time', t, 'Hertz', 'linear') for t in tt]
    f0s = [v for v in f0s if np.isfinite(v)]
    if len(h) < 6 or len(f0s) < 6: return None
    f0 = float(np.median(f0s))
    n0 = int((0.06 + 0.02) * sr); n1 = int((0.06 + 0.07) * sr)
    seg = y[i0:i1][n0:n1] * np.hanning(n1 - n0)
    S = np.abs(np.fft.rfft(seg, 16384)); fr = np.fft.rfftfreq(16384, 1 / sr)
    def pk(f): 
        m = (fr > f * 0.93) & (fr < f * 1.07); return 20 * np.log10(S[m].max() + 1e-12)
    h1h2 = pk(f0) - pk(2 * f0)
    Pw = S ** 2
    tilt = 10 * np.log10(Pw[(fr > 100) & (fr < 1000)].sum()) - 10 * np.log10(Pw[(fr > 1000) & (fr < 3500)].sum())
    return {'hnr': float(np.mean(h)), 'h1h2': float(h1h2), 'tilt': float(tilt), 'f0': f0}

rows = []
for x in a:
    if not (x['nc'] == 1 and x['reliable'] and x['vowel'] == 'अ' and x['mark'] == '' and x['posInGroup'] > 1): continue
    ch = x['cons'][0]
    if ch in 'गजदबघधभकचतपखथछ' or ch in 'ह' or ch in 'मनवयरल':
        # voicing onset: stops from stop csv; sonorants/h: nucleusStartS
        if ch in 'गजदबघधभकचतपखथछ':
            r = stop_rows.get(x['ri']);  
            if r is None: continue
            t0 = x['startS'] + float(r['voicingRelS']) / 1000
        else:
            if not x['nucleusOk']: continue
            t0 = x['nucleusStartS']
        f = seg_feats(t0)
        if f: rows.append({'ri': x['ri'], 'cons': c.ROMAN[ch], 'cls': ('voiced-asp' if ch in 'घधभ' else 'voiced-plain' if ch in 'गजदब' else 'voiceless-asp' if ch in 'खथछ' else 'voiceless-plain' if ch in 'कचतप' else 'h' if ch == 'ह' else 'sonorant'), **f})
print('tokens', len(rows))
with open(c.OUT + '/breathy_tokens.csv', 'w') as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def g(cls): return [r for r in rows if r['cls'] in cls]
res = {}
def cmp(label, A, B, key):
    a_ = np.array([r[key] for r in A]); b_ = np.array([r[key] for r in B])
    au = c.auc(a_, b_); lo, hi = c.auc_ci(a_, b_)
    print(f'  {label:36s} {key:6s} nA={len(a_):4d} nB={len(b_):4d} medA={np.median(a_):6.2f} medB={np.median(b_):6.2f} AUC(A>B)={au:.2f} [{lo:.2f},{hi:.2f}]')
    res[f'{label}|{key}'] = dict(nA=len(a_), nB=len(b_), medA=float(np.median(a_)), medB=float(np.median(b_)), auc=au, aucCI=[lo, hi])
print('VALIDATION: h (breathy) vs sonorants, vowel a.   Expect HNR lower for h (AUC<0.5), H1-H2 and tilt higher (AUC>0.5)')
for k in ['hnr', 'h1h2', 'tilt']: cmp('h vs sonorant', g(['h']), g(['sonorant']), k)
print('SECOND VALIDATION: voiceless aspirated (kh th ch) vs voiceless plain (k c t p), vowel a. Aspiration is definitional here (and aspRatio separated them)')
for k in ['hnr', 'h1h2', 'tilt']: cmp('voiceless-asp vs voiceless-plain', g(['voiceless-asp']), g(['voiceless-plain']), k)
print('TEST: voiced aspirated vs plain voiced stops, vowel a')
for k in ['hnr', 'h1h2', 'tilt']: cmp('voiced-asp vs voiced-plain', g(['voiced-asp']), g(['voiced-plain']), k)
for pair in [('dh', 'd'), ('bh', 'b')]:
    for k in ['hnr', 'h1h2', 'tilt']: cmp(f'{pair[0]} vs {pair[1]}', [r for r in rows if r['cons'] == pair[0]], [r for r in rows if r['cons'] == pair[1]], k)
# f0 comparability
for cls in ['voiced-asp', 'voiced-plain', 'voiceless-asp', 'voiceless-plain', 'h', 'sonorant']:
    print(cls, 'median f0 Hz', round(float(np.median([r['f0'] for r in g([cls])])), 1), 'n', len(g([cls])))
print('SENSITIVITY: window start delayed after voicing onset (does the voiced-asp vs plain difference survive 40 and 80 ms later?)')
recs = [(x, c.ROMAN[x['cons'][0]]) for x in a if x['nc'] == 1 and x['reliable'] and x['vowel'] == 'अ' and x['mark'] == '' and x['posInGroup'] > 1 and x['cons'][0] in 'गजदबघधभ' and int(x['ri']) in stop_rows]
for d in (0.04, 0.08):
    DELAY[0] = d; rr = []
    for x, nm in recs:
        f = seg_feats(x['startS'] + float(stop_rows[x['ri']]['voicingRelS']) / 1000)
        if f: rr.append({'cls': 'voiced-asp' if x['cons'][0] in 'घधभ' else 'voiced-plain', **f})
    for k in ['hnr', 'h1h2']:
        cmp(f'delay +{int(d*1000)} ms voiced-asp vs plain', [r for r in rr if r['cls'] == 'voiced-asp'], [r for r in rr if r['cls'] == 'voiced-plain'], k)
DELAY[0] = 0.0
json.dump(res, open(c.OUT + '/breathy_stats.json', 'w'), indent=1)
