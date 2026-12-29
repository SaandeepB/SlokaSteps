"""Exploratory: median band-energy profiles (dB re local vowel level) around the aligned akshara start, by consonant class.
Single-consonant onsets, reliable, same breath group, previous akshara in group. Plots to MSV/analysis/consonants/plots (private).
Run: python -I cons_03_profiles.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import cons_common as c

B = np.load(c.OUT + '/bands.npy'); meta = json.load(open(c.OUT + '/bands_meta.json'))
HOP = meta['hop'] / meta['sr']; OFF = meta['centreOffsetS']
bn = list(meta['bands'])
def at(t): return int(round((t - OFF) / HOP))
a = c.load_aks()
offs = np.arange(-0.15, 0.2501, 0.005)
classes = {
 'voiceless-unasp stops (k c t p)': lambda x: x['nc'] == 1 and x['cons'][0] in 'कचतप',
 'voiceless-asp stops (kh th)': lambda x: x['nc'] == 1 and x['cons'][0] in 'खथछठफ',
 'voiced-unasp stops (g j d b)': lambda x: x['nc'] == 1 and x['cons'][0] in 'गजदबडड',
 'voiced-asp stops (gh dh bh)': lambda x: x['nc'] == 1 and x['cons'][0] in 'घधभझढ',
 'sh (palatal sib)': lambda x: x['cons'] == ['श'],
 'S (retroflex sib)': lambda x: x['cons'] == ['ष'],
 's (dental sib)': lambda x: x['cons'] == ['स'],
 'nasals m n N': lambda x: x['cons'] in (['म'], ['न'], ['ण']),
 'v': lambda x: x['cons'] == ['व'],
 'y': lambda x: x['cons'] == ['य'],
 'r': lambda x: x['cons'] == ['र'],
 'l': lambda x: x['cons'] == ['ल'],
 'h': lambda x: x['cons'] == ['ह'],
 'vowel-initial': lambda x: x['nc'] == 0,
}
prof = {}
for name, f in classes.items():
    rows = {k: [] for k in bn}
    n = 0
    for i, x in enumerate(a):
        if not (f(x) and x['reliable'] and x['nucleusOk'] and x['posInGroup'] > 1 and not x['isGroupFirst']): continue
        # normalise against the vowel nucleus median level of this akshara (T band) so classes are comparable
        ts = x['startS']; idx = np.array([at(ts + o) for o in offs])
        if idx.min() < 0 or idx.max() >= len(B): continue
        n += 1
        for j, k in enumerate(bn):
            rows[k].append(B[idx, j])
    prof[name] = {'n': n, **{k: np.median(np.array(v), 0) for k, v in rows.items() if v}}
    print(f'{name:36s} n={n}')
for k in ['T', 'L', 'H1', 'H2']:
    print('\n== band', k, 'median dB at offsets from startS (ms)')
    sel = [-100, -60, -40, -20, 0, 20, 40, 60, 80, 120, 160]
    print(f'{"":36s}' + ''.join(f'{s:7d}' for s in sel))
    for name, p in prof.items():
        print(f'{name:36s}' + ''.join(f'{p[k][int(round((s/1000+0.15)/0.005))]:7.1f}' for s in sel))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
os.makedirs(c.OUT + '/plots', exist_ok=True)
fig, ax = plt.subplots(2, 2, figsize=(14, 9))
for axx, k in zip(ax.ravel(), ['T', 'L', 'H1', 'H2']):
    for name, p in prof.items(): axx.plot(offs * 1000, p[k], label=name)
    axx.set_title(k); axx.axvline(0, c='k', lw=.5)
ax[0, 0].legend(fontsize=6); plt.savefig(c.OUT + '/plots/profiles.png', dpi=90)
