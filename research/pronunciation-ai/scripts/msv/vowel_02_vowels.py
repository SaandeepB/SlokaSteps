"""Stage V: inherent a retention, vowel length and quality, vocalic r, diphthongs.
Run: source ~/SlokaSteps/ml/env.sh && python vowel_02_vowels.py   (needs vowel_01_frames.py output)
Prints every number quoted in report 18; writes analysis/vowels/res_02.json."""
import json, warnings, numpy as np
from collections import Counter
import vowel_common as C
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
from sklearn.model_selection import GroupKFold
warnings.filterwarnings("ignore")

T = C.Tracks(); A = C.load_align()
R = {}
pause_tot = []
P = json.load(open(C.MSV + "/align/pauses.json"))
for q in P["majorPauses"]:
    sl = T.sl(q["startS"] + 0.05, q["endS"] - 0.05)
    if sl.stop > sl.start: pause_tot.append(np.median(T.band["b_tot_100_8000"][sl]))
FLOOR = float(np.median(pause_tot)); LVL_THR = FLOOR + 15
print("drone-floor level (100-8000 Hz) median over pauses", round(FLOOR, 1), "dB; presence threshold", round(LVL_THR, 1))

def present_d(d):
    """voiced vowel-like sound occupies the aligned nucleus: >=3 pitch-voiced frames, >=80% voiced, level >= drone floor + 15 dB"""
    return d.get("nvo", 0) >= 3 and d.get("vo_share", 0) >= 0.8 and d.get("lvl_tot", -99) >= LVL_THR
def present(s, e): return present_d(C.feat(T, s, e))

# ---- validation of the "vowel present" criterion on a known voiceless contrast: single-onset sibilant onset spans
sib_spans = [(x["startS"] + .02, x["nucleusStartS"] - .02) for x in A if x["nucleusOk"] and len(x["onset"]) == 1 and x["onset"] in C.SIB
             and x["nucleusStartS"] - x["startS"] >= .10 and not x["isGroupFirst"]]
sib_raw = [(x["startS"], x["nucleusStartS"]) for x in A if x["nucleusOk"] and len(x["onset"]) == 1 and x["onset"] in C.SIB
           and x["nucleusStartS"] - x["startS"] >= .04 and not x["isGroupFirst"]]
fp = np.mean([present(s, e) for s, e in sib_spans]); fp_raw = np.mean([present(s, e) for s, e in sib_raw])
long_nuc = [(x["nucleusStartS"], x["nucleusEndS"]) for x in A if x["nucleusOk"] and x["weightReason"] == "long-vowel" and not x["isGroupLast"]
            and x["nucleusEndS"] - x["nucleusStartS"] >= 0.06]
tp_ = np.mean([present(s, e) for s, e in long_nuc])
vo_pause = np.mean([T.vo[T.sl(q["startS"] + .05, q["endS"] - .05)].mean() for q in P["majorPauses"] if T.sl(q["startS"] + .05, q["endS"] - .05).stop > T.sl(q["startS"] + .05, q["endS"] - .05).start])
print(f"VALIDATION present(): sibilant onset spans, interior (trim 20 ms, span>=100 ms; n={len(sib_spans)}) pass {fp*100:.1f}%; untrimmed spans >=40 ms (n={len(sib_raw)}) pass {fp_raw*100:.1f}%; long-vowel nuclei (n={len(long_nuc)}) pass {tp_*100:.1f}%; pitch-voiced share in drone-only pauses {vo_pause*100:.2f}%")
R["val_present"] = dict(sib_n=len(sib_spans), sib_pass=fp, sib_raw_n=len(sib_raw), sib_raw_pass=fp_raw, long_n=len(long_nuc), long_pass=tp_, floor=FLOOR, pause_voiced=vo_pause)

# ---- per-akshara table for nuclei
def ok(x, rel): return x["nucleusOk"] and (x["durationReliable"] if rel else True)
rows = []
for x in A:
    if not x["nucleusOk"]: continue
    s, e = x["nucleusStartS"], x["nucleusEndS"]
    d = C.feat(T, s, e)
    d.update(ri=x["ri"], q=C.VQ.get(x["vowel"], "?"), wr=x["weightReason"], cl=x["lineInstance"], rel=bool(x["durationReliable"]),
             wf=x["isWordFinal"], pf=x["isPadaFinal"], gl=x["isGroupLast"], gf=x["isGroupFirst"], mark=x["mark"], coda=x["coda"],
             ioi=x["vowelIoiS"], present=bool(present_d(d)), lvl_tot=d.get("lvl_tot", np.nan))
    rows.append(d)
by = {r["ri"]: r for r in rows}

def sel(f, rel=True): return [r for r in rows if f(r) and (r["rel"] or not rel)]
def arr(rs, k): return np.array([r[k] for r in rs if k in r and not (isinstance(r[k], float) and np.isnan(r[k]))])
def clus(rs, k): return np.array([r["cl"] for r in rs if k in r and not (isinstance(r[k], float) and np.isnan(r[k]))])

# ============================================================ 1. inherent short a
print("\n=== 1. inherent a")
base = lambda q, wf: (lambda r: r["q"] == q and r["wr"] in ("short-open", "conjunct-follows") and not r["gl"] and not r["mark"] and not r["coda"] and r["wf"] == wf and not r["pf"])
cats = {}
for q in ("a", "i", "u", "ri"):
    for wf in (True, False):
        cats[(q, wf)] = base(q, wf)
tab = {}
for (q, wf), f in cats.items():
    for rel in (True, False):
        rs = sel(f, rel)
        if not rs: continue
        pres = np.mean([r["present"] for r in rs])
        d = arr(rs, "dur") * 1000
        tab[f"{q}|{'final' if wf else 'medial'}|{'rel' if rel else 'all'}"] = dict(n=len(rs), present=pres, med=float(np.median(d)), q25=float(np.percentile(d, 25)), q75=float(np.percentile(d, 75)), ge40=float(np.mean(d >= 40)))
        print(f"{q:2s} {'word-final' if wf else 'medial   '} {'reliable' if rel else 'all     '} n={len(rs):4d} present={pres*100:5.1f}% nucleus dur ms {C.med_iqr(d)} share>=40ms {np.mean(d>=40)*100:.1f}%")
R["inherent_tab"] = tab
# pada-final word-final a separately (ring / lengthening)
for pf in (True,):
    rs = sel(lambda r: r["q"] == "a" and r["wf"] and r["pf"] and not r["gl"] and not r["mark"] and not r["coda"])
    print("a word+pada-final (not group last) rel n=", len(rs), "present", np.mean([r["present"] for r in rs]) * 100 if rs else None, "dur", C.med_iqr(arr(rs, "dur") * 1000))
    R["a_padafinal"] = dict(n=len(rs), present=float(np.mean([r["present"] for r in rs])) if rs else None, dur=C.med_iqr(arr(rs, "dur") * 1000))
# bootstrap: final a vs medial a and final a vs final i/u (short-open only, to avoid cluster-weight confound)
def cmp(f1, f2, key="dur", label=""):
    g1 = sel(f1); g2 = sel(f2)
    st = lambda v: (np.median(v[0]) - np.median(v[1])) * 1000
    pt, lo, hi = C.boot(st, [(arr(g1, key), clus(g1, key)), (arr(g2, key), clus(g2, key))])
    print(f"{label}: median diff {pt:.0f} ms [{lo:.0f},{hi:.0f}] (n={len(g1)} vs {len(g2)})")
    return dict(n1=len(g1), n2=len(g2), diff=pt, lo=lo, hi=hi)
so = lambda q, wf: (lambda r: r["q"] == q and r["wr"] == "short-open" and not r["gl"] and not r["mark"] and not r["coda"] and r["wf"] == wf and not r["pf"])
R["cmp_final_a_vs_medial_a"] = cmp(so("a", True), so("a", False), label="short-open a: word-final minus medial")
R["cmp_final_a_vs_final_iu"] = cmp(so("a", True), lambda r: r["q"] in ("i", "u") and so(r["q"], True)(r), label="short-open word-final: a minus (i,u)")
R["cmp_medial_a_vs_medial_iu"] = cmp(so("a", False), lambda r: r["q"] in ("i", "u") and so(r["q"], False)(r), label="short-open medial: a minus (i,u)")
# voiced-extent
for nm, f in (("final a", so("a", True)), ("medial a", so("a", False))):
    rs = sel(f); print(nm, "voiced share of aligned nucleus median", np.median(arr(rs, "vo_share")).round(3), "n", len(rs), "share with vo_share>=0.9:", np.mean(arr(rs, "vo_share") >= .9).round(3))

# ============================================================ formant validation
print("\n=== formant validation (a/i/u short open medial, reliable, nucleus>=80ms)")
vs = sel(lambda r: r["q"] in ("a", "i", "u") and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and r["dur"] >= .08 and "F2" in r)
X = np.array([[r["F1"], r["F2"]] for r in vs]); y = np.array([r["q"] for r in vs]); g = np.array([r["cl"] for r in vs])
def cv(Xs):
    acc = []; pred = np.empty(len(y), object)
    for tr, te in GroupKFold(5).split(Xs, y, g):
        m = LDA().fit(Xs[tr], y[tr]); pred[te] = m.predict(Xs[te])
    return np.mean(pred == y), pred
a2, pred = cv(X[:, 1:2]); a12, pred12 = cv(X); a1, _ = cv(X[:, 0:1])
prior = max(Counter(y).values()) / len(y)
print(f"n={len(y)} {dict(Counter(y))}; grouped 5-fold LDA accuracy: F2 only {a2:.3f}, F1 only {a1:.3f}, F1+F2 {a12:.3f}; majority-class baseline {prior:.3f}")
for q in "aiu":
    m = y == q
    print(q, "F1 med", np.median(X[m, 0]).round(0), "F2 med", np.median(X[m, 1]).round(0))
cm = Counter(zip(y, pred12)); print("confusion (true,pred):", dict(cm))
R["formant_val"] = dict(n=len(y), classes=dict(Counter(y)), acc_F2=a2, acc_F1=a1, acc_F1F2=a12, baseline=prior, confusion={f"{k[0]}>{k[1]}": v for k, v in cm.items()},
                        F1={q: float(np.median(X[y == q, 0])) for q in "aiu"}, F2={q: float(np.median(X[y == q, 1])) for q in "aiu"})
# harmonic capture check for F1: share of F1 values within 40 Hz of a multiple of the voice F0
f0m = []
for r in vs:
    pass
lda_all = LDA().fit(X, y)   # trained on the validation set, reused below for echo vowel quality
# pitch-matched check of F1 near k*F0
cap = []
for r in vs:
    s = A[r["ri"]]["nucleusStartS"]; e = A[r["ri"]]["nucleusEndS"]
    sl = T.sl(s + .25 * (e - s), s + .75 * (e - s)); v = T.f0[sl][T.vo[sl]]
    if len(v) >= 2 and "F1" in r:
        f0v = np.median(v); k = r["F1"] / f0v; cap.append((r["q"], f0v, r["F1"], abs(k - round(k)) * f0v))
cap = np.array([(c[1], c[2], c[3]) for c in cap]); print("F0 median", np.median(cap[:, 0]).round(0), "; share of F1 within 40 Hz of an integer multiple of F0:", np.mean(cap[:, 2] < 40).round(3), "(random expectation about", round(80 / np.median(cap[:, 0]), 3), ")")
R["f1_harmonic_capture"] = dict(f0=float(np.median(cap[:, 0])), share_within40=float(np.mean(cap[:, 2] < 40)), chance=float(80 / np.median(cap[:, 0])))

# ============================================================ 2. vowel length
print("\n=== 2. vowel length (open syllables, not group-last, not pada-final)")
pairs = (("a", "aa"), ("i", "ii"), ("u", "uu"))
len_res = {}
for rel in (True, False):
    for s_, l_ in pairs:
        fs = lambda r: r["q"] == s_ and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]
        fl = lambda r: r["q"] == l_ and r["wr"] == "long-vowel" and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]
        gs = sel(fs, rel); gl_ = sel(fl, rel)
        if len(gs) < 5 or len(gl_) < 5: continue
        st = lambda v: np.median(v[1]) / np.median(v[0])
        pt, lo, hi = C.boot(st, [(arr(gs, "dur"), clus(gs, "dur")), (arr(gl_, "dur"), clus(gl_, "dur"))])
        # vowel inter-onset interval (independent of how clusters are split)
        key = "ioi"
        gs2 = [r for r in gs if r["ioi"] is not None]; gl2 = [r for r in gl_ if r["ioi"] is not None]
        pt2, lo2, hi2 = C.boot(st, [(arr(gs2, "ioi"), clus(gs2, "ioi")), (arr(gl2, "ioi"), clus(gl2, "ioi"))])
        # voiced-frame count measure
        pt3, lo3, hi3 = C.boot(st, [(arr(gs, "nvo") + 0.0, clus(gs, "nvo")), (arr(gl_, "nvo") + 0.0, clus(gl_, "nvo"))])
        ptm, lom, him = C.boot(lambda v: np.mean(v[1]) / np.mean(v[0]), [(arr(gs, "dur"), clus(gs, "dur")), (arr(gl_, "dur"), clus(gl_, "dur"))])
        tag = f"{l_}/{s_} {'reliable' if rel else 'all'}"
        print(f"   mean-based ratio {ptm:.2f} [{lom:.2f},{him:.2f}] (means {np.mean(arr(gs,'dur'))*1000:.0f} vs {np.mean(arr(gl_,'dur'))*1000:.0f} ms)")
        print(f"{tag:14s} n={len(gs)}/{len(gl_)} median dur ms {np.median(arr(gs,'dur'))*1000:.0f} vs {np.median(arr(gl_,'dur'))*1000:.0f}  ratio nucleus {pt:.2f} [{lo:.2f},{hi:.2f}]  ratio IOI {pt2:.2f} [{lo2:.2f},{hi2:.2f}]  ratio voiced-frames {pt3:.2f} [{lo3:.2f},{hi3:.2f}]")
        len_res[tag] = dict(n_short=len(gs), n_long=len(gl_), med_short=float(np.median(arr(gs, 'dur')) * 1000), med_long=float(np.median(arr(gl_, 'dur')) * 1000),
                            ratio=pt, lo=lo, hi=hi, ratio_ioi=pt2, lo_ioi=lo2, hi_ioi=hi2, ratio_nvo=pt3, lo_nvo=lo3, hi_nvo=hi3, ratio_mean=ptm, lo_mean=lom, hi_mean=him)
R["length"] = len_res
# all short vs all long open
fs = lambda r: r["wr"] == "short-open" and r["q"] in ("a", "i", "u") and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]
fl = lambda r: r["wr"] == "long-vowel" and r["q"] in ("aa", "ii", "uu") and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]
gs = sel(fs); gl_ = sel(fl)
pt, lo, hi = C.boot(lambda v: np.median(v[1]) / np.median(v[0]), [(arr(gs, "dur"), clus(gs, "dur")), (arr(gl_, "dur"), clus(gl_, "dur"))])
print(f"pooled long(aa,ii,uu)/short(a,i,u): ratio {pt:.2f} [{lo:.2f},{hi:.2f}] n={len(gs)}/{len(gl_)}")
R["length_pooled"] = dict(ratio=pt, lo=lo, hi=hi, n_short=len(gs), n_long=len(gl_))
# next-onset stratified (a vs aa): next akshara onset class
def nxt_class(ri):
    if ri + 1 >= len(A): return None
    n = A[ri + 1]
    if n["isGroupFirst"]: return None
    c = n["onset"][:1]
    if c in C.STOP_PLACE and c not in "बभ" or c in "बभ": return "stop"
    if c in C.NASAL_ONSET: return "nasal"
    if c in C.SIB or c == "ह": return "sib/h"
    if c in "यरलव": return "semivowel"
    if c == "": return "vowel"
    return "other"
for cl_ in ("stop", "nasal", "sib/h", "semivowel"):
    ra = [r for r in sel(lambda r: r["q"] == "a" and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]) if nxt_class(r["ri"]) == cl_]
    rb = [r for r in sel(lambda r: r["q"] == "aa" and r["wr"] == "long-vowel" and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"]) if nxt_class(r["ri"]) == cl_]
    if len(ra) >= 5 and len(rb) >= 5:
        print(f"  next onset {cl_:9s} a n={len(ra)} median {np.median(arr(ra,'dur'))*1000:.0f}  aa n={len(rb)} median {np.median(arr(rb,'dur'))*1000:.0f} ratio {np.median(arr(rb,'dur'))/np.median(arr(ra,'dur')):.2f}")
        R.setdefault("length_by_next", {})[cl_] = dict(na=len(ra), nb=len(rb), a=float(np.median(arr(ra, 'dur')) * 1000), aa=float(np.median(arr(rb, 'dur')) * 1000))
# e o ai au
print("e/o/ai/au (long by definition), open, not group-last/pada-final, reliable:")
for q in ("e", "o", "ai", "au", "aa"):
    rs = sel(lambda r: r["q"] == q and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"] and r["wr"] in ("long-vowel",))
    print(f"  {q:3s} {C.med_iqr(arr(rs,'dur')*1000)} ")
    R.setdefault("eoaiau", {})[q] = C.med_iqr(arr(rs, "dur") * 1000)
# pada-final control: compare a short word-medial vs the same at pada-final
for q in ("a", "aa"):
    r1 = sel(lambda r: r["q"] == q and not r["gl"] and not r["pf"] and not r["mark"] and not r["coda"] and r["wr"] in ("short-open", "long-vowel"))
    r2 = sel(lambda r: r["q"] == q and not r["gl"] and r["pf"] and not r["mark"] and not r["coda"] and r["wr"] in ("short-open", "long-vowel"))
    print(f"  pada-final control {q}: non-final {C.med_iqr(arr(r1,'dur')*1000)}  pada-final(not group-last) {C.med_iqr(arr(r2,'dur')*1000)}")

# quality a vs aa (F1,F2)
print("quality: a vs aa, i vs ii, u vs uu (F1,F2 medians; open, reliable, nucleus>=80ms)")
qual = {}
for s_, l_ in pairs:
    gs = sel(lambda r: r["q"] == s_ and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and r["dur"] >= .08 and "F2" in r)
    gl_ = sel(lambda r: r["q"] == l_ and r["wr"] == "long-vowel" and not r["gl"] and not r["pf"] and r["dur"] >= .08 and "F2" in r)
    if len(gs) < 5 or len(gl_) < 5: continue
    o = {}
    for k in ("F1", "F2"):
        pt, lo, hi = C.boot(lambda v: np.median(v[1]) - np.median(v[0]), [(arr(gs, k), clus(gs, k)), (arr(gl_, k), clus(gl_, k))])
        o[k] = dict(short=float(np.median(arr(gs, k))), long=float(np.median(arr(gl_, k))), diff=pt, lo=lo, hi=hi)
        print(f"  {l_}-{s_} {k}: {np.median(arr(gs,k)):.0f} -> {np.median(arr(gl_,k)):.0f}  diff {pt:.0f} Hz [{lo:.0f},{hi:.0f}] n={len(gs)}/{len(gl_)}")
    qual[f"{l_}-{s_}"] = o
R["quality"] = qual
for q in ("e", "o", "ai", "au", "ri"):
    rs = sel(lambda r: r["q"] == q and not r["gl"] and r["dur"] >= .08 and "F2" in r)
    if rs: print(f"  {q}: F1 {np.median(arr(rs,'F1')):.0f} F2 {np.median(arr(rs,'F2')):.0f} F3 {np.median(arr(rs,'F3')):.0f} n={len(rs)}")

# ============================================================ 5. vocalic r
print("\n=== 5. vocalic r (ऋ)")
Rs = [x for x in A if x["vowel"] == "ऋ" and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .08]
print("n reliable, nucleus>=80ms, not group-last:", len(Rs), "of", sum(1 for x in A if x['vowel'] == 'ऋ'), "ऋ aksharas;  onset-class counts", Counter(x["onset"][-1:] for x in Rs).most_common(5))
tr = np.array([np.concatenate(C.thirds(T, x["nucleusStartS"], x["nucleusEndS"])) for x in Rs])
names = ["first third", "last third"]
ri_res = {}
for j, nm in enumerate(names):
    ri_res[nm] = [float(np.nanmedian(tr[:, 3 * j + k])) for k in range(3)]
    print(f"  ऋ {nm}: F1 {ri_res[nm][0]:.0f} F2 {ri_res[nm][1]:.0f} F3 {ri_res[nm][2]:.0f}")
# reference vowels, same procedure
ref = {}
for q in ("a", "i", "u", "e", "o"):
    rs = [x for x in A if C.VQ.get(x["vowel"]) == q and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .08 and x["weightReason"] in ("short-open", "long-vowel")]
    t3 = np.array([np.concatenate(C.thirds(T, x["nucleusStartS"], x["nucleusEndS"])) for x in rs])
    ref[q] = dict(n=len(rs), first=[float(np.nanmedian(t3[:, k])) for k in range(3)], last=[float(np.nanmedian(t3[:, 3 + k])) for k in range(3)])
    print(f"  ref {q} n={len(rs)} first third F1/F2/F3 {np.round(ref[q]['first'],0)} last third {np.round(ref[q]['last'],0)}")
# F3 validation: single-onset र spans vs the following vowel (paired)
rr = [x for x in A if x["onset"] == "र" and x["nucleusOk"] and x["durationReliable"] and x["nucleusStartS"] - x["startS"] >= .04 and x["nucleusEndS"] - x["nucleusStartS"] >= .08 and not x["isGroupLast"]]
d3 = []
for x in rr:
    on = C.feat(T, x["startS"], x["nucleusStartS"], core=(0.0, 1.0)); nu = C.feat(T, x["nucleusStartS"], x["nucleusEndS"])
    if "F3" in on and "F3" in nu: d3.append((on["F3"], nu["F3"], on["F2"], nu["F2"], x["lineInstance"]))
d3 = np.array(d3)
print(f"  F3 validation on consonant र (onset span vs following vowel nucleus): n={len(d3)} F3 onset {np.median(d3[:,0]):.0f} vs nucleus {np.median(d3[:,1]):.0f}; share with lower F3 in onset {np.mean(d3[:,0]<d3[:,1]):.2f}")
R["vocalic_r"] = dict(n=len(Rs), n_all=sum(1 for x in A if x['vowel'] == 'ऋ'), r_first=ri_res["first third"], r_last=ri_res["last third"], ref=ref,
                      r_onset_val=dict(n=int(len(d3)), F3_onset=float(np.median(d3[:, 0])), F3_nuc=float(np.median(d3[:, 1])), share_lower=float(np.mean(d3[:, 0] < d3[:, 1]))))
# nearest vowel quality by F2 for r (trained on a/i/u validation set)
Xr = np.array([[ri_res['first third'][0], ri_res['first third'][1]]]); print("  LDA class of median ऋ first third (F1,F2):", lda_all.predict(Xr)[0])
# per-token classification
Xt = np.array([[t[0], t[1]] for t in tr if not np.isnan(t[:2]).any()])
pc = Counter(lda_all.predict(Xt)); print("  per-token LDA class (a/i/u trained):", dict(pc), "n", len(Xt))
R["vocalic_r"]["token_class"] = dict(pc)

# ============================================================ 6. diphthongs
print("\n=== 6. diphthongs ai, au: F2/F1 movement first third -> last third (voiced frames), reliable")
mv = {}
for q, vch in (("ai", "ऐ"), ("au", "औ"), ("e", "ए"), ("o", "ओ"), ("aa", "आ"), ("a", "अ"), ("ii", "ई"), ("uu", "ऊ")):
    rs = [x for x in A if x["vowel"] == vch and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .10 and x["mark"] == "" and x["coda"] == ""]
    d = []
    for x in rs:
        f, l = C.thirds(T, x["nucleusStartS"], x["nucleusEndS"])
        if not np.isnan(f[:2]).any() and not np.isnan(l[:2]).any(): d.append((l[0] - f[0], l[1] - f[1]))
    d = np.array(d)
    if len(d) < 3: print(q, "n<3"); continue
    mv[q] = dict(n=int(len(d)), dF1=float(np.median(d[:, 0])), dF2=float(np.median(d[:, 1])), absdF2_med=float(np.median(np.abs(d[:, 1]))), absdF2_p90=float(np.percentile(np.abs(d[:, 1]), 90)))
    print(f"  {q:3s} n={len(d):4d} median change F1 {np.median(d[:,0]):+.0f} Hz, F2 {np.median(d[:,1]):+.0f} Hz; |dF2| median {np.median(np.abs(d[:,1])):.0f}, p90 {np.percentile(np.abs(d[:,1]),90):.0f}")
R["diphthong"] = mv

# ============================================================ extra: quality of word-final vs medial a; spectral-shape validation
print("\n=== extra: word-final a vs medial a (short-open, reliable, nucleus>=80ms): level and formants")
fa = sel(lambda r: so("a", True)(r) and r["dur"] >= .08 and "F2" in r); ma = sel(lambda r: so("a", False)(r) and r["dur"] >= .08 and "F2" in r)
extra_res = {}
for k in ("F1", "F2", "lvl_tot", "vo_share"):
    pt, lo, hi = C.boot(lambda v: np.median(v[0]) - np.median(v[1]), [(arr(fa, k), clus(fa, k)), (arr(ma, k), clus(ma, k))])
    print(f"  {k}: final {np.median(arr(fa,k)):.2f} medial {np.median(arr(ma,k)):.2f} diff {pt:.2f} [{lo:.2f},{hi:.2f}] n={len(fa)}/{len(ma)}")
    extra_res[k] = dict(final=float(np.median(arr(fa, k))), medial=float(np.median(arr(ma, k))), diff=pt, lo=lo, hi=hi, n_final=len(fa), n_medial=len(ma))
pt, lo, hi = C.boot(lambda v: np.mean(v[0]) - np.mean(v[1]), [(arr(fa, "dur") * 1000, clus(fa, "dur")), (arr(ma, "dur") * 1000, clus(ma, "dur"))])
print(f"  mean aligned duration ms: final {np.mean(arr(fa,'dur'))*1000:.1f} medial {np.mean(arr(ma,'dur'))*1000:.1f} diff {pt:.1f} [{lo:.1f},{hi:.1f}]")
extra_res["dur_mean"] = dict(final=float(np.mean(arr(fa, 'dur')) * 1000), medial=float(np.mean(arr(ma, 'dur')) * 1000), diff=pt, lo=lo, hi=hi)
R["final_vs_medial_a"] = extra_res

print("\n=== extra: spectral-shape (11 bands, level removed) classifier as an alternative to Praat formants")
vs2 = sel(lambda r: r["q"] in ("a", "i", "u") and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and r["dur"] >= .08)
Xs, ys, gs_ = [], [], []
for r in vs2:
    x = A[r["ri"]]; sh = C.spectral_shape(x["nucleusStartS"] + .25 * (x["nucleusEndS"] - x["nucleusStartS"]), x["nucleusStartS"] + .75 * (x["nucleusEndS"] - x["nucleusStartS"]))
    if sh is not None: Xs.append(sh); ys.append(r["q"]); gs_.append(r["cl"])
Xs = np.array(Xs); ys = np.array(ys); gs_ = np.array(gs_)
pr = np.empty(len(ys), object)
for tr_, te_ in GroupKFold(5).split(Xs, ys, gs_):
    pr[te_] = LDA().fit(Xs[tr_], ys[tr_]).predict(Xs[te_])
acc_sh = float(np.mean(pr == ys)); print(f"  a/i/u by spectral shape, grouped 5-fold LDA: acc {acc_sh:.3f} n={len(ys)} baseline {max(Counter(ys).values())/len(ys):.3f}; confusion {dict(Counter(zip(ys,pr)))}")
R["shape_val"] = dict(n=int(len(ys)), acc=acc_sh, baseline=max(Counter(ys).values()) / len(ys), confusion={f"{k[0]}>{k[1]}": v for k, v in Counter(zip(ys, pr)).items()})
# a vs aa distinguishable by spectral shape? balanced subsample
rng = np.random.default_rng(3)
ga = sel(lambda r: r["q"] == "a" and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and r["dur"] >= .08)
gaa = sel(lambda r: r["q"] == "aa" and r["wr"] == "long-vowel" and not r["gl"] and not r["pf"] and r["dur"] >= .08)
def shp(rs):
    o = []; c = []
    for r in rs:
        x = A[r["ri"]]; sh = C.spectral_shape(x["nucleusStartS"] + .25 * (x["nucleusEndS"] - x["nucleusStartS"]), x["nucleusStartS"] + .75 * (x["nucleusEndS"] - x["nucleusStartS"]))
        if sh is not None: o.append(sh); c.append(r["cl"])
    return np.array(o), np.array(c)
Xa, ca = shp(ga); Xaa, caa = shp(gaa)
n = min(len(Xa), len(Xaa)); ia = rng.choice(len(Xa), n, replace=False); iaa = rng.choice(len(Xaa), n, replace=False)
Xb = np.vstack([Xa[ia], Xaa[iaa]]); yb = np.array([0] * n + [1] * n); gb = np.concatenate([ca[ia], caa[iaa]])
pb = np.zeros(len(yb))
for tr_, te_ in GroupKFold(5).split(Xb, yb, gb): pb[te_] = LDA().fit(Xb[tr_], yb[tr_]).predict(Xb[te_])
acc_aa = float(np.mean(pb == yb)); print(f"  short a vs long aa by spectral shape (balanced n={n} each): grouped CV accuracy {acc_aa:.3f} (chance 0.5)")
# control: split a randomly into two halves -> chance
R["a_vs_aa_shape"] = dict(n_each=int(n), acc=acc_aa)

print("\n=== extra: diphthong trajectories vs steady vowels (first third / last third F1,F2)")
dd = {}
for q, vch in (("ai", "ऐ"), ("au", "औ"), ("a", "अ"), ("aa", "आ"), ("e", "ए"), ("o", "ओ")):
    rs = [x for x in A if x["vowel"] == vch and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .10 and x["mark"] == "" and x["coda"] == ""]
    t3 = np.array([np.concatenate(C.thirds(T, x["nucleusStartS"], x["nucleusEndS"])) for x in rs])
    t3 = t3[~np.isnan(t3).any(axis=1)]
    dd[q] = t3
    print(f"  {q:3s} n={len(t3)} first third F1/F2 {np.median(t3[:,0]):.0f}/{np.median(t3[:,1]):.0f}  last third {np.median(t3[:,3]):.0f}/{np.median(t3[:,4]):.0f}")
from scipy.stats import mannwhitneyu
dres = {}
for q, ref_ in (("ai", "a"), ("ai", "aa"), ("ai", "e"), ("au", "a"), ("au", "aa"), ("au", "o")):
    x1 = dd[q][:, 4] - dd[q][:, 1]; x2 = dd[ref_][:, 4] - dd[ref_][:, 1]
    u = mannwhitneyu(x1, x2); a_ = C.auc(x1, x2)
    print(f"  signed dF2 {q} (n={len(x1)}, median {np.median(x1):+.0f}) vs {ref_} (n={len(x2)}, median {np.median(x2):+.0f}): AUC {a_:.2f}, MWU p={u.pvalue:.3g}")
    dres[f"{q}_vs_{ref_}"] = dict(n1=len(x1), n2=len(x2), med1=float(np.median(x1)), med2=float(np.median(x2)), auc=float(a_), p=float(u.pvalue))
R["diph_tests"] = dres
R["diph_thirds"] = {q: dict(n=int(len(v)), first=[float(np.median(v[:, 0])), float(np.median(v[:, 1]))], last=[float(np.median(v[:, 3])), float(np.median(v[:, 4]))]) for q, v in dd.items()}

print("\n=== extra: spectral shape of word-final a classified by a/i/u model trained on word-medial vowels")
trn = sel(lambda r: r["q"] in ("a", "i", "u") and r["wr"] == "short-open" and not r["gl"] and not r["pf"] and not r["wf"] and r["dur"] >= .08)
Xt_, yt_ = [], []
for r in trn:
    x = A[r["ri"]]; sh = C.spectral_shape(x["nucleusStartS"] + .25 * (x["nucleusEndS"] - x["nucleusStartS"]), x["nucleusStartS"] + .75 * (x["nucleusEndS"] - x["nucleusStartS"]))
    if sh is not None: Xt_.append(sh); yt_.append(r["q"])
mdl = LDA().fit(np.array(Xt_), np.array(yt_))
for nm, rs in (("word-final a", sel(lambda r: so("a", True)(r) and r["dur"] >= .08)), ("word-final i", sel(lambda r: so("i", True)(r) and r["dur"] >= .08))):
    Xf, _ = shp(rs); pf_ = Counter(mdl.predict(Xf))
    print(f"  {nm}: n={len(Xf)} predicted {dict(pf_)}")
    R.setdefault("final_shape_class", {})[nm] = dict(n=int(len(Xf)), pred={str(k): v for k, v in pf_.items()})
json.dump(R, open(C.OUTDIR + "/res_02.json", "w"), indent=1, default=float)
print("saved res_02.json")
