"""Do the ASR 'hints' point at acoustic differences? Tokens whose reference onset is त (t) but whose decode starts with द (d), versus other single-onset त tokens:
closure-voicing level (closureL, validated in cons_05 as a voiced/voiceless cue). Run: python -I cons_15_hint_check.py"""
import sys, os, csv
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c
a = c.load_aks()
st = {int(r['ri']): r for r in csv.DictReader(open(c.OUT + '/stops_tokens.csv'))}
hint, other = [], []
for x in a:
    if x['cons'] != ['त'] or x['ri'] not in st: continue
    r = st[x['ri']]
    if x['decodeMatch'] not in ('exact', 'near', 'sub'): continue
    asr1 = x['asrText'][:1]
    (hint if asr1 == 'द' else other).append(float(r['closureL']))
h, o = np.array(hint), np.array(other)
print('t tokens decoded as d: n=%d median closureL %.1f dB | other t tokens: n=%d median %.1f dB' % (len(h), np.median(h), len(o), np.median(o)))
if len(h) >= 5:
    lo, hi = c.auc_ci(h, o); print('AUC(hint > other) = %.2f [%.2f,%.2f]  (voiced reference tokens g j d b have median %.1f)' % (c.auc(h, o), lo, hi,
          np.median([float(r['closureL']) for r in st.values() if r['cons'] in ('g', 'j', 'd', 'b')])))
