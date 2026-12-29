"""audit_01d: re-decode every breath-group CROP (voice +-0.5 s, fresh context, MPS) with the Su-srota CTC, get akshara spike times from the
greedy decode, match decoded aksharas to the reference aksharas of the group (difflib on akshara strings), and compare the decoded spike time with
the claimed startS. Partially independent: same ASR model family as aligner A but a different input context; NOT independent of ASR spelling.
Usage: python audit_01d_redecode.py   (needs ~2 min). Uses fe_common only for model loading/CTC collapse plumbing."""
import sys, json, collections, difflib, time
sys.path.insert(0, '.'); sys.path.insert(0, '..'); sys.path.insert(0, '../mac')
import numpy as np, soundfile as sf
import audit_common as C
import fe_common as F
x = C.audio16(); SR = 16000; STRIDE = 640
a = C.load_align(); G = collections.defaultdict(list)
for r in a: G[r['g']].append(r)
model, info, sub = F.load_model("mps"); vocab = F.vocab_pieces(sub, info)
res = {}; t0 = time.time()
for g, rs in G.items():
    s0 = max(0.0, rs[0]['groupStartS']-0.5); s0 = int(s0*SR//STRIDE)*STRIDE
    s1 = min(len(x), int((rs[0]['voiceEndS']+0.5)*SR)); seg = x[s0:s1]
    lp, _, n, _ = F.sa_logprobs(model, info, seg, "mps")
    toks = F.tokens_from_lp(lp, vocab)
    aks, _ = F.aksharas_from_tokens(toks)
    ref = [r['text'] for r in rs]; dec = [k['akshara'] for k in aks]
    sm = difflib.SequenceMatcher(None, ref, dec, autojunk=False)
    m = {}
    for blk in sm.get_matching_blocks():
        for i in range(blk.size):
            m[rs[blk.a+i]['ri']] = (s0/SR + aks[blk.b+i]['peakFrame']*STRIDE/SR, s0/SR + aks[blk.b+i]['startFrame']*STRIDE/SR)
    res[g] = m
print("decoded", len(G), "groups in", round(time.time()-t0), "s")
S = json.load(open(C.OUT+"/audit_01b_acoustic.json"))["sampleRi"]
off = {ri: v[0]-a[ri]['startS'] for g in res for ri, v in res[g].items()}
offc = {ri: v[0]-a[ri]['ctcStartS'] for g in res for ri, v in res[g].items() if a[ri]['ctcStartKind'] == 'own'}
allv = np.array(list(off.values())); med = np.median(allv)
out = {"nGroups": len(G), "matchedAksharas": len(off), "matchedFrac": len(off)/len(a), "medianOffsetMs_redecodeMinusClaimed": 1000*float(med),
       "madMs": 1000*float(np.median(np.abs(allv-med))), "median_redecode_minus_storedCTC_ms": 1000*float(np.median(list(offc.values()))),
       "frac_redecode_equal_storedCTC_within40ms": float((np.abs(list(offc.values())) <= 0.04).mean())}
rel = {r['ri']: r['reliable'] for r in a}
for nm in ("reliable", "unreliable"):
    ri_all = [r['ri'] for r in a if r['ri'] in off and r['reliable'] == (nm == "reliable")]
    o = np.array([off[i] for i in ri_all])-med
    out["all_"+nm] = {"n": len(o), "gt60": float((np.abs(o) > .06).mean()), "gt100": float((np.abs(o) > .10).mean()), "gt200": float((np.abs(o) > .2).mean())}
    idx = [i for i in S[nm] if i in off]; o = np.array([off[i] for i in idx])-med; gs = [a[i]['g'] for i in idx]; k = int((np.abs(o) > .06).sum())
    out["sample_"+nm] = {"nSample": len(S[nm]), "nMatched": len(idx), "gt60": k, "rate": k/max(1, len(idx)), "wilson95": C.wilson(k, len(idx)),
                         "clusterBoot95": C.cluster_boot((np.abs(o) > .06).astype(float), gs)}
# decodeMatch breakdown
for dm in ("exact", "near", "sub", "del"):
    ri_all = [r['ri'] for r in a if r['ri'] in off and r['decodeMatch'] == dm]
    if ri_all:
        o = np.array([off[i] for i in ri_all])-med; out["decodeMatch_"+dm] = {"n": len(o), "gt60": float((np.abs(o) > .06).mean())}
print(json.dumps(out, indent=1))
json.dump({"summary": out, "offsetsS": {str(k): v for k, v in off.items()}}, open(C.OUT+"/audit_01d_redecode.json", "w"))
