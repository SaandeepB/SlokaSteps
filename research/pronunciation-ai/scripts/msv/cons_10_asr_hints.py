"""ASR-decode hints (asr-only evidence) from decode_differences.json: how often the Su-srota decode swaps members of a contrast pair.
Opportunities = number of reference onset-component values of that kind (as stored in the file). Run: python -I cons_10_asr_hints.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cons_common as c
d = json.load(open(c.MSV + '/align/decode_differences.json'))['componentConfusions']
on = [r for r in d if r['component'] == 'onset']
opp = {}
for r in on: opp[r['ref']] = r['referenceOpportunities']
def rate(name, refs, asrs_of):
    n = tot = 0; ex = []
    for r in on:
        if r['ref'] in refs and r['asr'] in asrs_of.get(r['ref'], []):
            n += r['count']; ex.append(f"{r['ref']}->{r['asr']}:{r['count']}")
    tot = sum(opp.get(k, 0) for k in refs)
    print(f'{name:45s} swaps={n:3d} of reference opportunities listed={tot:5d} ({100*n/max(tot,1):.1f}%)  {ex}')
    return n, tot
print('NOTE: opportunities are only available for ref values that have at least one listed confusion; values with none are missing, so denominators are lower bounds')
asp = {'kh': ['k'], 'gh': ['g'], 'th': ['t'], 'dh': ['d'], 'bh': ['b'], 'Th': ['T'], 'Dh': ['D'], 'ch': ['c'], 'k': ['kh'], 'g': ['gh'], 't': ['th'], 'd': ['dh'], 'b': ['bh'], 'T': ['Th'], 'D': ['Dh'], 'c': ['ch']}
rate('aspirate <-> plain partner (either way)', list(asp), asp)
rate('  aspirate decoded as plain', ['kh', 'gh', 'th', 'dh', 'bh', 'Th', 'Dh', 'ch'], asp)
rate('  plain decoded as aspirate', ['k', 'g', 't', 'd', 'b', 'T', 'D', 'c'], asp)
rd = {'T': ['t'], 'Th': ['th'], 'D': ['d'], 'Dh': ['dh'], 'N': ['n'], 't': ['T'], 'th': ['Th'], 'd': ['D'], 'dh': ['Dh'], 'n': ['N']}
rate('retroflex <-> dental partner (either way)', list(rd), rd)
sib = {'S': ['sh', 's'], 'sh': ['S', 's'], 's': ['S', 'sh']}
rate('sibilant <-> sibilant (any of the three)', list(sib), sib)
rate('  S (retroflex) <-> sh (palatal)', ['S', 'sh'], {'S': ['sh'], 'sh': ['S']})
vb = {'v': ['b', 'bh'], 'b': ['v'], 'bh': ['v']}
rate('v <-> b/bh', list(vb), vb)
rate('v <-> m, m <-> v', ['v', 'm'], {'v': ['m'], 'm': ['v']})
rate('voiced <-> voiceless partner (g/k d/t b/p j/c)', ['g', 'k', 'd', 't', 'b', 'p', 'j', 'c'], {'g': ['k'], 'k': ['g'], 'd': ['t'], 't': ['d'], 'b': ['p'], 'p': ['b'], 'j': ['c'], 'c': ['j']})
