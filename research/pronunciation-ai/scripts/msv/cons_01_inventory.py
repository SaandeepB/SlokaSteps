"""Count each consonant phenomenon in the as-recited text (n), all aksharas and reliable ones.
Run: source /Users/bodas/SlokaSteps/ml/env.sh; python -I cons_01_inventory.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import Counter
import cons_common as c

a = c.load_aks()
inv = {}
def cnt(name, pred):
    s = [x for x in a if pred(x)]
    inv[name] = {'n': len(s), 'nReliable': sum(1 for x in s if x['reliable']), 'nDurReliable': sum(1 for x in s if x['durationReliable'])}
    print(f"{name:40s} n={len(s):5d} reliable={inv[name]['nReliable']:5d} durRel={inv[name]['nDurReliable']:5d}")
single = lambda x: x['nc'] == 1
lastc = lambda x: x['cons'][-1] if x['cons'] else ''
for ch in 'कखगघचछजझटठडढतथदधपफबभ':
    cnt(f"single-onset {c.ROMAN[ch]} ({ch})", lambda x, ch=ch: single(x) and x['cons'][0] == ch)
for ch in 'शषस':
    cnt(f"single-onset {c.ROMAN[ch]} ({ch})", lambda x, ch=ch: single(x) and x['cons'][0] == ch)
    cnt(f"any onset containing {c.ROMAN[ch]}", lambda x, ch=ch: ch in x['cons'])
for ch in 'णनमयरलवह':
    cnt(f"single-onset {c.ROMAN[ch]} ({ch})", lambda x, ch=ch: single(x) and x['cons'][0] == ch)
# series
for nm, chs in [('voiceless unaspirated', 'कचटतप'), ('voiceless aspirated', 'खछठथफ'), ('voiced unaspirated', 'गजडदब'), ('voiced aspirated', 'घझढधभ'),
                ('retroflex stops', 'टठडढ'), ('dental stops', 'तथदध'), ('retroflex nasal ण', 'ण'), ('dental nasal न', 'न')]:
    cnt(f"single-onset {nm}", lambda x, chs=chs: single(x) and x['cons'][0] in chs)
# geminates: same consonant twice in onset, or onset ending consonant == preceding akshara coda (virama in previous). Onset like 'त्त'
cnt('onset geminate (xx)', lambda x: x['nc'] == 2 and x['cons'][0] == x['cons'][1])
for ch in 'तन':
    cnt(f"onset geminate {c.ROMAN[ch]}{c.ROMAN[ch]}", lambda x, ch=ch: x['cons'] == [ch, ch])
cnt('onset of two with other stop+stop non-gem', lambda x: x['nc'] == 2 and x['cons'][0] != x['cons'][1] and c.CINFO[x['cons'][0]][1] == 'stop' and c.CINFO[x['cons'][1]][1] == 'stop')
cnt('repha: onset starts with र + consonant', lambda x: x['nc'] >= 2 and x['cons'][0] == 'र')
cnt('repha + doubled (र्त्त, र्म्म etc.: r then xx)', lambda x: x['nc'] >= 3 and x['cons'][0] == 'र' and x['cons'][1] == x['cons'][2])
cnt('repha + single consonant (र्C)', lambda x: x['nc'] == 2 and x['cons'][0] == 'र')
cnt('conjunct ज्ञ', lambda x: 'ज्ञ' in x['onset'])
cnt('conjunct क्ष', lambda x: 'क्ष' in x['onset'])
for pat in ['ह्म', 'ह्न', 'ह्य', 'ह्व', 'ह्ल', 'ह्र']:
    cnt(f'cluster {pat}', lambda x, pat=pat: pat in x['onset'])
cnt('nasal+stop onset (न्द etc.)', lambda x: x['nc'] == 2 and c.CINFO[x['cons'][0]][1] == 'nasal' and c.CINFO[x['cons'][1]][1] == 'stop')
cnt('coda म् / त् / न् / क् (word-final in-akshara)', lambda x: x['coda'] != '')
# word junctures
bnd = Counter(); 
for i, x in enumerate(a[:-1]):
    if x['g'] != a[i + 1]['g']: continue
    key = ('inside-pada', 'word-final' if x['isWordFinal'] else 'word-internal') if x['boundaryAfter'] == 'inside-pada' else (x['boundaryAfter'], 'word-final' if x['isWordFinal'] else 'word-internal')
    bnd[key] += 1
inv['boundaries'] = {f'{k[0]}|{k[1]}': v for k, v in bnd.items()}
print(bnd)
print('onset cluster inventory top:', Counter(x['onset'] for x in a if x['nc'] >= 2).most_common(25))
json.dump(inv, open(c.OUT + '/inventory.json', 'w'), ensure_ascii=False, indent=1)
