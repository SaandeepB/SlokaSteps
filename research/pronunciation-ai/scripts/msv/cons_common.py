"""Shared helpers for the consonant / juncture analysis (stage C-).
Private data stays under MSV; this file only holds code. Prototype research, one reciter."""
import json, os
import numpy as np

MSV = '/Users/bodas/SlokaSteps/ml/msv'
OUT = MSV + '/analysis/consonants'
WAV48 = MSV + '/audio/msv_48k_mono.wav'
ALIGN = MSV + '/align/alignment.json'
PAUSES = MSV + '/align/pauses.json'
VIRAMA = '\u094d'
os.makedirs(OUT, exist_ok=True)

# consonant -> (place, manner, voicing, aspirated)
_ST = {
 'क': ('velar', 'stop', 0, 0), 'ख': ('velar', 'stop', 0, 1), 'ग': ('velar', 'stop', 1, 0), 'घ': ('velar', 'stop', 1, 1), 'ङ': ('velar', 'nasal', 1, 0),
 'च': ('palatal', 'stop', 0, 0), 'छ': ('palatal', 'stop', 0, 1), 'ज': ('palatal', 'stop', 1, 0), 'झ': ('palatal', 'stop', 1, 1), 'ञ': ('palatal', 'nasal', 1, 0),
 'ट': ('retroflex', 'stop', 0, 0), 'ठ': ('retroflex', 'stop', 0, 1), 'ड': ('retroflex', 'stop', 1, 0), 'ढ': ('retroflex', 'stop', 1, 1), 'ण': ('retroflex', 'nasal', 1, 0),
 'त': ('dental', 'stop', 0, 0), 'थ': ('dental', 'stop', 0, 1), 'द': ('dental', 'stop', 1, 0), 'ध': ('dental', 'stop', 1, 1), 'न': ('dental', 'nasal', 1, 0),
 'प': ('labial', 'stop', 0, 0), 'फ': ('labial', 'stop', 0, 1), 'ब': ('labial', 'stop', 1, 0), 'भ': ('labial', 'stop', 1, 1), 'म': ('labial', 'nasal', 1, 0),
 'य': ('palatal', 'approx', 1, 0), 'र': ('alveolar', 'approx', 1, 0), 'ल': ('dental', 'approx', 1, 0), 'व': ('labial', 'approx', 1, 0),
 'श': ('palatal', 'sibilant', 0, 0), 'ष': ('retroflex', 'sibilant', 0, 0), 'स': ('dental', 'sibilant', 0, 0), 'ह': ('glottal', 'h', 1, 0),
}
CINFO = _ST
ROMAN = {'क':'k','ख':'kh','ग':'g','घ':'gh','ङ':'ng','च':'c','छ':'ch','ज':'j','झ':'jh','ञ':'ny','ट':'T','ठ':'Th','ड':'D','ढ':'Dh','ण':'N',
 'त':'t','थ':'th','द':'d','ध':'dh','न':'n','प':'p','फ':'ph','ब':'b','भ':'bh','म':'m','य':'y','र':'r','ल':'l','व':'v','श':'sh','ष':'S','स':'s','ह':'h'}

def onset_cons(onset):
    """'र्व' -> ['र','व'] (consonants of the onset in written order)."""
    return [c for c in onset if c != VIRAMA]

def load_aks():
    d = json.load(open(ALIGN))
    a = d['aksharas']
    for x in a:
        x['cons'] = onset_cons(x['onset'])
        x['nc'] = len(x['cons'])
    return a

def load_audio():
    import soundfile as sf
    y, sr = sf.read(WAV48, dtype='float32')
    assert sr == 48000
    return y, sr

def boot_ci(v, f=np.median, n=2000, seed=1):
    v = np.asarray(v, float)
    if len(v) < 2: return (float('nan'), float('nan'))
    r = np.random.default_rng(seed)
    idx = r.integers(0, len(v), (n, len(v)))
    s = np.array([f(v[i]) for i in idx])
    return (float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5)))

def auc(pos, neg):
    """Mann-Whitney AUC: P(pos > neg) + 0.5 ties."""
    pos = np.asarray(pos, float); neg = np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0: return float('nan')
    allv = np.concatenate([pos, neg])
    ranks = allv.argsort().argsort().astype(float)
    # average ranks for ties
    from scipy.stats import rankdata
    rk = rankdata(allv)
    u = rk[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2
    return float(u / (len(pos) * len(neg)))

def auc_ci(pos, neg, n=1000, seed=2):
    r = np.random.default_rng(seed)
    pos = np.asarray(pos, float); neg = np.asarray(neg, float)
    s = [auc(pos[r.integers(0, len(pos), len(pos))], neg[r.integers(0, len(neg), len(neg))]) for _ in range(n)]
    return (float(np.percentile(s, 2.5)), float(np.percentile(s, 97.5)))
