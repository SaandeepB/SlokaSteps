"""Stage V: visarga, anusvara, word-final m / t before a pause, decode-difference hints.
Run: source ~/SlokaSteps/ml/env.sh && python vowel_03_visarga_anusvara.py  -> prints all quoted numbers, writes analysis/vowels/res_03.json"""
import json, warnings, numpy as np
from collections import Counter
import vowel_common as C
from scipy.stats import mannwhitneyu
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis as LDA
from sklearn.model_selection import GroupKFold
warnings.filterwarnings("ignore")
T = C.Tracks(); A = C.load_align(); R = {}
def markstart(x):
    m = [c[2] for c in x["chars"] if c[1] == "mark"]; return m[0] if m else None
def codastart(x):
    m = [c[2] for c in x["chars"] if c[1] == "coda"]; return m[0] if m else None
def ncls(ri):
    """class of the next akshara's first onset consonant"""
    if ri + 1 >= len(A) or A[ri]["isGroupLast"]: return None
    n = A[ri + 1]
    if n["isGroupFirst"]: return None
    c = n["onset"][:1]
    if c in C.KK: return "k/kh"
    if c in C.PP: return "p/ph"
    if c in C.SIB: return "sibilant"
    if c in C.STOP_PLACE: return "stop-" + C.STOP_PLACE[c]
    if c in C.NASAL_ONSET: return "nasal"
    if c == "ह": return "h"
    if c in "यरलव": return "semivowel"
    return "other"
def bootd(f, a, b, ca, cb, nrep=1000):
    return C.boot(lambda v: f(v[0]) - f(v[1]), [(np.asarray(a, float), np.asarray(ca)), (np.asarray(b, float), np.asarray(cb))], nrep=nrep)
def mw(a, b):
    return C.auc(a, b), mannwhitneyu(a, b).pvalue

# ------------------------------------------------------------------ validation of breathiness and nasal-murmur measures
print("=== VALIDATION of measures on known contrasts (same recording)")
def span_feat_ok(x, s, e, trim=0.01, minlen=0.06):
    if e - s < minlen: return None
    return C.feat(T, s + trim, e - trim, core=(0, 1))
# nasal murmur measure lfm: nasal consonant onsets vs vowels vs voiced stops vs semivowels
def onset_feats(chars):
    out = []
    for x in A:
        if x["nucleusOk"] and x["durationReliable"] and len(x["onset"]) == 1 and x["onset"] in chars and not x["isGroupFirst"] and not x["isGroupLast"]:
            f = span_feat_ok(x, x["startS"], x["nucleusStartS"])
            if f: out.append((f, x))
    return out
nas = onset_feats("नम"); vst = onset_feats("गजडदब"); sem = onset_feats("यलव"); hh = onset_feats("ह")
vow = []
for x in A:
    if x["nucleusOk"] and x["durationReliable"] and x["weightReason"] in ("short-open", "long-vowel") and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .08:
        vow.append(C.feat(T, x["nucleusStartS"] + .01, x["nucleusEndS"] - .01, core=(0, 1)))
vv = [d["lfm"] for d in vow if "lfm" in d]
V = {}
for nm, grp in (("nasal consonants (m,n)", nas), ("voiced stops (g j d D b)", vst), ("semivowels (y l v)", sem)):
    v = [f["lfm"] for f, _ in grp if "lfm" in f]
    a_ = C.auc(v, vv); V[nm] = dict(n=len(v), med=float(np.median(v)), auc_vs_vowels=a_)
    print(f"  murmur measure lfm (250-500 Hz minus 700-1200 Hz level, dB): {nm} n={len(v)} median {np.median(v):.1f}; AUC vs vowel nuclei (n={len(vv)}, median {np.median(vv):.1f}) = {a_:.2f}")
vn_ = [f["lfm"] for f, _ in nas if "lfm" in f]
for nm, grp in (("voiced stops", vst), ("semivowels", sem)):
    v = [f["lfm"] for f, _ in grp if "lfm" in f]
    a_ = C.auc(vn_, v); V["nasal_vs_" + nm] = a_
    print(f"  nasal consonant vs {nm}: AUC {a_:.2f}")
R["val_lfm"] = V
# breathiness: delta hfm (onset minus own vowel) for h-onsets vs voiced sonorant onsets
def dh(grp):
    o = []
    for f, x in grp:
        nu = C.feat(T, x["nucleusStartS"] + .01, x["nucleusEndS"] - .01, core=(0, 1))
        if "hfm" in f and "hfm" in nu: o.append(f["hfm"] - nu["hfm"])
    return o
dh_h = dh(hh); dh_s = dh(nas + sem + vst)
a_ = C.auc(dh_h, dh_s)
print(f"  breathiness delta-hfm (5-8 kHz minus 0.6-3 kHz level, onset span minus own vowel): h-onsets n={len(dh_h)} median {np.median(dh_h):+.1f} dB; voiced non-fricative onsets n={len(dh_s)} median {np.median(dh_s):+.1f}; AUC {a_:.2f}")
vh = [f["vo_share"] for f, _ in hh]
print(f"  h-onset spans pitch-voiced share median {np.median(vh):.2f} (n={len(vh)})")
sibs = onset_feats("शषस")
dh_sib = dh(sibs); print(f"  sibilant onsets delta-hfm median {np.median(dh_sib):+.1f} dB (n={len(dh_sib)}); AUC sibilant vs voiced non-fricative {C.auc(dh_sib, dh_s):.2f}")
R["val_breath"] = dict(h_n=len(dh_h), h_med=float(np.median(dh_h)), other_med=float(np.median(dh_s)), auc_h=a_, h_voiced_share=float(np.median(vh)), sib_med=float(np.median(dh_sib)), auc_sib=float(C.auc(dh_sib, dh_s)))

# ------------------------------------------------------------------ spectral-shape vowel class model
Xs, ys = [], []
for x in A:
    q = C.VQ.get(x["vowel"])
    if q in C.CLASS3 and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and x["weightReason"] in ("short-open", "long-vowel") and x["nucleusEndS"] - x["nucleusStartS"] >= .08:
        s, e = x["nucleusStartS"], x["nucleusEndS"]
        sh = C.spectral_shape(s + .25 * (e - s), s + .75 * (e - s))
        if sh is not None: Xs.append(sh); ys.append(C.CLASS3[q])
vmodel = LDA().fit(np.array(Xs), np.array(ys)); print("  vowel-class model (A/I/U by spectral shape) trained on", len(ys), dict(Counter(ys)))

# ------------------------------------------------------------------ 3. VISARGA
print("\n=== 3a. visarga at group end (before a pause)")
vf = [x for x in A if x["mark"] == "visarga" and x["isGroupLast"] and markstart(x) is not None and x["nucleusOk"]]
ctl = [x for x in A if x["isGroupLast"] and x["mark"] == "" and x["coda"] == "" and x["weightReason"] in ("short-open", "long-vowel") and x["nucleusOk"] and x["reliable"]]
print("visarga-final n =", len(vf), "(reliable:", sum(x["reliable"] for x in vf), "); open-vowel-final controls n =", len(ctl))
OFF = float(np.median([markstart(x) - x["nucleusStartS"] for x in vf])); print("median vowel part (nucleus start to visarga onset spike) ms:", round(OFF * 1000))
def echo_stats(grp, use_mark):
    rows = []
    for x in grp:
        ns = x["nucleusStartS"]; ve = x["voiceEndS"]
        m0 = markstart(x) if use_mark else ns + OFF
        if ve - m0 < 0.06: continue
        vw = C.feat(T, ns + .01, m0 - .01, core=(0, 1)); ec = C.feat(T, m0 + .02, ve - .02, core=(0.1, 0.9))
        sh_v = C.spectral_shape(ns + .01, m0); sh_e = C.spectral_shape(m0 + .03, ve - .02)
        d = dict(cl=x["lineInstance"], echo_dur=ve - m0, total=ve - ns, vo=ec.get("vo_share", np.nan), d_lvl=ec.get("lvl_tot", np.nan) - vw.get("lvl_tot", np.nan),
                 d_hfm=ec.get("hfm", np.nan) - vw.get("hfm", np.nan), q=C.VQ[x["vowel"]], rel=x["reliable"], unreliable_why=x["unreliableBecause"])
        if sh_v is not None and sh_e is not None:
            d["shape_dist"] = float(np.linalg.norm(sh_v - sh_e))
            cq = C.CLASS3.get(d["q"])
            if cq: d["match"] = bool(vmodel.predict([sh_e])[0] == cq); d["vmatch"] = bool(vmodel.predict([sh_v])[0] == cq); d["cq"] = cq
        d["asr"] = x["asrText"]; d["text"] = x["text"]; d["decodeMatch"] = x["decodeMatch"]
        rows.append(d)
    return rows
ev = echo_stats(vf, True); ec_ = echo_stats(ctl, False)
def col(rs, k): return np.array([r[k] for r in rs if k in r and not np.isnan(r[k]) ]) if rs and not isinstance(rs[0].get(k, 0.0), bool) else np.array([r[k] for r in rs if k in r])
out3 = {}
for k, lab in (("echo_dur", "duration after visarga onset spike to voice end (s)"), ("vo", "pitch-voiced share of that span"), ("d_lvl", "level change vs vowel part (dB)"), ("d_hfm", "breathiness delta-hfm vs vowel part (dB)"), ("shape_dist", "spectral-shape distance vowel part vs echo")):
    a_ = col(ev, k); b_ = col(ec_, k)
    auc_, p_ = mw(a_, b_)
    print(f"  {lab}: visarga-final median {np.median(a_):.3f} [{np.percentile(a_,25):.3f}-{np.percentile(a_,75):.3f}] n={len(a_)}  |  open-vowel-final (same offset) median {np.median(b_):.3f} [{np.percentile(b_,25):.3f}-{np.percentile(b_,75):.3f}] n={len(b_)}  AUC {auc_:.2f} p={p_:.2g}")
    out3[k] = dict(vis_med=float(np.median(a_)), vis_q25=float(np.percentile(a_, 25)), vis_q75=float(np.percentile(a_, 75)), n_vis=len(a_), ctl_med=float(np.median(b_)), ctl_q25=float(np.percentile(b_, 25)), ctl_q75=float(np.percentile(b_, 75)), n_ctl=len(b_), auc=float(auc_), p=float(p_))
# echo duration by reliable only
a_ = np.array([r["echo_dur"] for r in ev if r["rel"]]); print("  reliable-only visarga-final echo duration median", round(np.median(a_), 3), "n", len(a_))
out3["echo_dur_reliable"] = dict(med=float(np.median(a_)), n=len(a_))
# vowel-class match
m1 = [r["match"] for r in ev if "match" in r]; m2 = [r["match"] for r in ec_ if "match" in r]; m3 = [r["vmatch"] for r in ev if "vmatch" in r]
print(f"  echo classified (A/I/U, spectral shape) as the same class as the preceding vowel: visarga echo {np.mean(m1)*100:.1f}% (n={len(m1)}); open-vowel-final tail {np.mean(m2)*100:.1f}% (n={len(m2)}); the vowel part before the visarga {np.mean(m3)*100:.1f}% (n={len(m3)}). Class distribution of those vowels: {dict(Counter(r['cq'] for r in ev if 'cq' in r))}")
out3["echo_match"] = dict(vis=float(np.mean(m1)), n=len(m1), ctl=float(np.mean(m2)), n_ctl=len(m2), vowelpart=float(np.mean(m3)), classes=dict(Counter(r['cq'] for r in ev if 'cq' in r)))
# by vowel class
for cq in "AIU":
    rr_ = [r for r in ev if r.get("cq") == cq]
    if rr_: print(f"   preceding vowel class {cq}: n={len(rr_)} echo matches {np.mean([r['match'] for r in rr_])*100:.0f}%, echo dur median {np.median([r['echo_dur'] for r in rr_]):.2f}")
# decode-drop hint
dropped = [r for r in ev if "ः" not in r["asr"]]; kept = [r for r in ev if "ः" in r["asr"]]
print(f"  decode hint: of {len(ev)} group-final visarga aksharas, the Su-srota decode of the akshara lacks the visarga in {len(dropped)} and has it in {len(kept)}")
if len(dropped) >= 5 and len(kept) >= 5:
    for k in ("echo_dur", "d_lvl", "d_hfm", "vo"):
        a_ = [r[k] for r in dropped if not np.isnan(r[k])]; b_ = [r[k] for r in kept if not np.isnan(r[k])]
        auc_, p_ = mw(a_, b_); print(f"   {k}: dropped median {np.median(a_):.3f} (n={len(a_)}) vs kept {np.median(b_):.3f} (n={len(b_)}); AUC {auc_:.2f} p={p_:.2g}")
        out3.setdefault("drop_hint", {})[k] = dict(dropped=float(np.median(a_)), kept=float(np.median(b_)), n1=len(a_), n2=len(b_), auc=float(auc_), p=float(p_))
out3["drop_n"] = [len(dropped), len(kept)]
R["visarga_final"] = out3
# unreliable visarga-final share
print("  unreliability reasons among visarga-final:", dict(Counter(tuple(r["unreliable_why"]) for r in ev if not r["rel"]).most_common(4)))

print("\n=== 3b. visarga inside a line, by what follows (preceding vowel short a/i/u only; next onset a single consonant)")
ctxres = {}
def nuc_stats(x):
    s, e = x["nucleusStartS"], x["nucleusEndS"]
    d = {"cl": x["lineInstance"], "dur": e - s}
    head = C.feat(T, s + .01, s + .4 * (e - s), core=(0, 1)); tail = C.feat(T, s + .6 * (e - s), e - .005, core=(0, 1))
    if "hfm" in head and "hfm" in tail:
        d["tail_vo"] = tail["vo_share"]; d["d_hfm"] = tail["hfm"] - head["hfm"]; d["d_lvl"] = tail["lvl_tot"] - head["lvl_tot"]; d["d_lfm"] = tail["lfm"] - head["lfm"]
    nx = A[x["ri"] + 1]; d["next_onset_dur"] = nx["nucleusStartS"] - nx["startS"] if nx["nucleusOk"] else np.nan
    d["next_dur"] = nx["durationS"]
    return d
for cls in ("k/kh", "p/ph", "sibilant"):
    vis = [x for x in A if x["mark"] == "visarga" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) == cls and C.VQ.get(x["vowel"]) in ("a", "i", "u") and len(A[x["ri"] + 1]["onset"]) == 1 and A[x["ri"] + 1]["durationReliable"]]
    con = [x for x in A if x["mark"] == "" and x["coda"] == "" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) == cls and C.VQ.get(x["vowel"]) in ("a", "i", "u") and x["weightReason"] == "short-open" and len(A[x["ri"] + 1]["onset"]) == 1 and A[x["ri"] + 1]["durationReliable"]]
    sv = [nuc_stats(x) for x in vis]; sc = [nuc_stats(x) for x in con]
    print(f" next onset {cls}: visarga n={len(vis)} (word-final in {sum(x['isWordFinal'] for x in vis)}), control n={len(con)}")
    o = dict(n_vis=len(vis), n_ctl=len(con), vis_word_final=int(sum(x['isWordFinal'] for x in vis)))
    for k, lab in (("dur", "vowel-akshara nucleus (ms)"), ("tail_vo", "voiced share in last 40% of nucleus"), ("d_hfm", "tail minus head breathiness delta-hfm (dB)"), ("d_lvl", "tail minus head level (dB)"), ("next_onset_dur", "next akshara onset span (ms)")):
        a_ = np.array([r[k] for r in sv if k in r and not np.isnan(r[k])]); b_ = np.array([r[k] for r in sc if k in r and not np.isnan(r[k])])
        ca_ = np.array([r["cl"] for r in sv if k in r and not np.isnan(r[k])]); cb_ = np.array([r["cl"] for r in sc if k in r and not np.isnan(r[k])])
        sc_ = 1000 if k in ("dur", "next_onset_dur") else 1
        if len(a_) < 5 or len(b_) < 5: continue
        pt, lo, hi = bootd(np.mean, a_ * sc_, b_ * sc_, ca_, cb_)
        auc_, p_ = mw(a_, b_)
        print(f"   {lab}: visarga mean {np.mean(a_)*sc_:.1f} vs control {np.mean(b_)*sc_:.1f}; diff {pt:.1f} [{lo:.1f},{hi:.1f}]; AUC {auc_:.2f}")
        o[k] = dict(vis=float(np.mean(a_) * sc_), ctl=float(np.mean(b_) * sc_), diff=pt, lo=lo, hi=hi, auc=float(auc_))
    ctxres[cls] = o
other = Counter(ncls(x["ri"]) for x in A if x["mark"] == "visarga" and not x["isGroupLast"])
print(" all non-final visarga by next-onset class (all aksharas):", dict(other))
ctxres["counts"] = {str(k): v for k, v in other.items()}
R["visarga_inline"] = ctxres

# ------------------------------------------------------------------ 4. ANUSVARA
# In the alignment an anusvara akshara has its own 'm' mark character: nucleusEndS = start of that mark, and the nasal part is
# [mark start, endS) where endS is the next akshara's start. (Verified: nucleusEndS == mark start for all 210 usable anusvara aksharas.)
print("\n=== 4. anusvara: nasal part = [mark spike, next akshara start)")
anus = {}
cnt = Counter(ncls(x["ri"]) if not x["isGroupLast"] else "group-final" for x in A if x["mark"] == "anusvara")
print(" anusvara counts by next-onset class (all aksharas):", dict(cnt)); anus["counts"] = {str(k): v for k, v in cnt.items()}
def nasal_span(x):
    m0 = markstart(x)
    if m0 is None: return None
    return (m0, x["voiceEndS"] if x["isGroupLast"] else x["endS"])
def ctxname(c):
    if c is None: return "group-final"
    if c in ("k/kh",): return "stop-velar"
    if c in ("p/ph",): return "stop-labial"
    if c.startswith("stop-"): return c
    return c
# --- validation first: a nasal-likeness score from spectral shape, grouped CV
def span_shapes(items, trim=.01, minlen=.06):
    X, g = [], []
    for s_, e_, cl in items:
        if e_ - s_ >= minlen:
            sh = C.spectral_shape(s_ + trim, e_ - trim)
            if sh is not None: X.append(sh); g.append(cl)
    return np.array(X), np.array(g)
def onset_items(chars):
    return [(x["startS"], x["nucleusStartS"], x["lineInstance"]) for x in A if x["nucleusOk"] and x["durationReliable"] and len(x["onset"]) == 1 and x["onset"] in chars and not x["isGroupFirst"] and not x["isGroupLast"]]
Xn, gn = span_shapes(onset_items("नम")); Xv, gv = span_shapes(onset_items("गजडदब")); Xsv, gsv = span_shapes(onset_items("यलव"))
Xw, gw = span_shapes([(x["nucleusStartS"] + .15 * (x["nucleusEndS"] - x["nucleusStartS"]), x["nucleusEndS"] - .15 * (x["nucleusEndS"] - x["nucleusStartS"]), x["lineInstance"]) for x in A if x["nucleusOk"] and x["durationReliable"] and x["weightReason"] in ("short-open", "long-vowel") and not x["isGroupLast"]][::2], trim=0)
print(f"  training spans: nasal {len(Xn)}, voiced stop {len(Xv)}, semivowel {len(Xsv)}, vowel {len(Xw)}")
Xall = np.vstack([Xn, Xv, Xsv, Xw]); yall = np.array([1] * len(Xn) + [0] * (len(Xv) + len(Xsv) + len(Xw))); gall = np.concatenate([gn, gv, gsv, gw])
lab = np.array(["nasal"] * len(Xn) + ["vstop"] * len(Xv) + ["semiv"] * len(Xsv) + ["vowel"] * len(Xw))
prob = np.zeros(len(yall))
for tr, te in GroupKFold(5).split(Xall, yall, gall): prob[te] = LDA().fit(Xall[tr], yall[tr]).predict_proba(Xall[te])[:, 1]
nv = {}
for neg in ("vowel", "vstop", "semiv"):
    nv[neg] = float(C.auc(prob[lab == "nasal"], prob[lab == neg])); print(f"  grouped-CV AUC nasal consonant (m,n) vs {neg}: {nv[neg]:.2f}")
nv["med_nasal"] = float(np.median(prob[lab == "nasal"])); nv["med_vowel"] = float(np.median(prob[lab == "vowel"])); nv["med_vstop"] = float(np.median(prob[lab == "vstop"])); nv["med_semiv"] = float(np.median(prob[lab == "semiv"]))
print("  held-out nasal-probability medians:", {k: round(v, 2) for k, v in nv.items() if k.startswith("med")})
anus["nasal_shape_val"] = nv
nasal_model = LDA().fit(Xall, yall)
# the same lfm (murmur) measure for completeness
vv = [C.feat(T, x["nucleusStartS"] + .01, x["nucleusEndS"] - .01, core=(0, 1)).get("lfm") for x in A if x["nucleusOk"] and x["durationReliable"] and x["weightReason"] in ("short-open", "long-vowel") and not x["isGroupLast"] and x["nucleusEndS"] - x["nucleusStartS"] >= .08]
vn = [C.feat(T, x["startS"] + .01, x["nucleusStartS"] - .01, core=(0, 1)).get("lfm") for x in A if x["nucleusOk"] and x["durationReliable"] and len(x["onset"]) == 1 and x["onset"] in "नम" and x["nucleusStartS"] - x["startS"] >= .06 and not x["isGroupFirst"] and not x["isGroupLast"]]
vv = [v for v in vv if v is not None]; vn = [v for v in vn if v is not None]
anus["lfm_val"] = dict(auc_nasal_vs_vowel=float(C.auc(vn, vv)), n_nasal=len(vn), n_vowel=len(vv)); print(f"  simple low-frequency murmur measure lfm: nasal consonants vs vowels AUC {C.auc(vn, vv):.2f}")
# --- anusvara nasal parts by context
print("  anusvara nasal part (m mark to next akshara start): reliable aksharas; nasal-probability needs a part >= 45 ms")
allrows = {}
for rel in (True, False):
    rows = []
    for x in A:
        if x["mark"] != "anusvara" or not x["nucleusOk"] or (rel and not x["durationReliable"]): continue
        sp = nasal_span(x)
        if sp is None: continue
        c = ctxname(ncls(x["ri"]) if not x["isGroupLast"] else None)
        f = C.feat(T, sp[0] + .005, sp[1] - .005, core=(0, 1)) if sp[1] - sp[0] > .03 else {}
        pn = nasal_prob(sp[0], sp[1]) if False else None
        sh = C.spectral_shape(sp[0], sp[1]) if sp[1] - sp[0] >= .045 else None
        rows.append(dict(ctx=c, dur=(sp[1] - sp[0]) * 1000, vo=f.get("vo_share", np.nan), lvl=f.get("lvl_tot", np.nan), p_nasal=float(nasal_model.predict_proba([sh])[0, 1]) if sh is not None else np.nan, shape=sh, vlen=x["vowelLength"], cl=x["lineInstance"], vpart=(x["nucleusEndS"] - x["nucleusStartS"]) * 1000))
    allrows[rel] = rows
    groups_ = {"stop (velar/palatal/retroflex/dental/labial)": lambda c: c.startswith("stop"), "sibilant": lambda c: c == "sibilant", "h": lambda c: c == "h", "semivowel": lambda c: c == "semivowel", "nasal": lambda c: c == "nasal", "group-final": lambda c: c == "group-final"}
    print(f"  --- {'reliable only' if rel else 'ALL aksharas (sensitivity)'}")
    for gname, gf in groups_.items():
        rr = [r for r in rows if gf(r["ctx"])]
        if not rr: continue
        pn = [r["p_nasal"] for r in rr if not np.isnan(r["p_nasal"])]
        print(f"   {gname}: n={len(rr)}; nasal part {np.median([r['dur'] for r in rr]):.0f} ms [{np.percentile([r['dur'] for r in rr],25):.0f}-{np.percentile([r['dur'] for r in rr],75):.0f}]; pitch-voiced share {np.nanmedian([r['vo'] for r in rr]):.2f}; nasal-prob median {np.median(pn) if pn else float('nan'):.2f} (n={len(pn)}), AUC vs held-out vowels {C.auc(pn, prob[lab=='vowel']) if len(pn)>4 else float('nan'):.2f}, vs held-out nasal consonants {C.auc(pn, prob[lab=='nasal']) if len(pn)>4 else float('nan'):.2f}")
        anus.setdefault("parts_" + ("rel" if rel else "all"), {})[gname] = dict(n=len(rr), dur_med=float(np.median([r['dur'] for r in rr])), dur_q25=float(np.percentile([r['dur'] for r in rr], 25)), dur_q75=float(np.percentile([r['dur'] for r in rr], 75)), vo=float(np.nanmedian([r['vo'] for r in rr])), pn_n=len(pn), pn=float(np.median(pn)) if pn else None, auc_vowel=float(C.auc(pn, prob[lab == 'vowel'])) if len(pn) > 4 else None, auc_nasal=float(C.auc(pn, prob[lab == 'nasal'])) if len(pn) > 4 else None)
# vowel part of the anusvara akshara vs control short-open nucleus (control includes the next closure; anusvara vowel part excludes the nasal)
vp = np.array([r["vpart"] for r in allrows[True] if r["vlen"] == "short"]); cc_ = np.array([d_ for d_ in [(x["nucleusEndS"] - x["nucleusStartS"]) * 1000 for x in A if x["nucleusOk"] and x["durationReliable"] and x["weightReason"] == "short-open" and not x["isGroupLast"]]])
print(f"  vowel part of anusvara aksharas after a short vowel: median {np.median(vp):.0f} ms (n={len(vp)}); all short-open vowels (nucleus up to next onset): median {np.median(cc_):.0f} ms")
anus["vpart"] = dict(n=len(vp), med=float(np.median(vp)), ctl_med=float(np.median(cc_)))
# --- matched control: the last 120 ms of long-vowel open nuclei (no anusvara) followed by the same kind of onset
ctrl_tail = {}
for x in A:
    if x["mark"] == "" and x["coda"] == "" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and x["weightReason"] == "long-vowel" and x["nucleusEndS"] - x["nucleusStartS"] >= .16:
        c = ctxname(ncls(x["ri"]))
        sh = C.spectral_shape(x["nucleusEndS"] - .12, x["nucleusEndS"])
        if sh is not None: ctrl_tail.setdefault(c, []).append(float(nasal_model.predict_proba([sh])[0, 1]))
print("  matched control: last 120 ms of open long-vowel nuclei, by what follows (no anusvara)")
for gname, gf in (("stop", lambda c: c.startswith("stop")), ("sibilant", lambda c: c == "sibilant"), ("semivowel", lambda c: c == "semivowel"), ("nasal", lambda c: c == "nasal")):
    ct = [v for c, vs in ctrl_tail.items() if gf(c) for v in vs]
    an_ = [r["p_nasal"] for r in allrows[True] if gf(r["ctx"]) and not np.isnan(r["p_nasal"])]
    if len(ct) > 4 and len(an_) > 4:
        print(f"   {gname}: anusvara nasal part n={len(an_)} median {np.median(an_):.2f}; control tails n={len(ct)} median {np.median(ct):.2f}; AUC (anusvara > control) {C.auc(an_, ct):.2f}")
        anus.setdefault("vs_control_tail", {})[gname] = dict(n=len(an_), med=float(np.median(an_)), n_ctl=len(ct), med_ctl=float(np.median(ct)), auc=float(C.auc(an_, ct)))
# --- place: m-vs-n model on shape of the nasal part
def shp_set(chars, trim=.01, minlen=.06):
    X, y, g = [], [], []
    for x in A:
        if x["nucleusOk"] and x["durationReliable"] and len(x["onset"]) == 1 and x["onset"] in chars and not x["isGroupFirst"] and not x["isGroupLast"] and x["nucleusStartS"] - x["startS"] >= minlen:
            sh = C.spectral_shape(x["startS"] + trim, x["nucleusStartS"])
            if sh is not None: X.append(sh); y.append(x["onset"]); g.append(x["lineInstance"])
    return np.array(X), np.array(y), np.array(g)
Xm, ym, gm = shp_set("मन")
n_ = min(Counter(ym).values()); rng = np.random.default_rng(5)
idx = np.concatenate([rng.choice(np.where(ym == c)[0], n_, replace=False) for c in ("म", "न")])
pr = np.empty(len(idx), object)
for tr, te in GroupKFold(5).split(Xm[idx], ym[idx], gm[idx]): pr[te] = LDA().fit(Xm[idx][tr], ym[idx][tr]).predict(Xm[idx][te])
acc = float(np.mean(pr == ym[idx])); print(f"  place validation m (labial) vs n (dental) consonant onset spans, balanced {n_} each, grouped CV accuracy {acc:.3f} (chance 0.5)")
anus["place_val"] = dict(n_each=int(n_), acc=acc)
pm = LDA().fit(Xm, ym); ci = list(pm.classes_).index("म")
print("  P(labial m) of the anusvara nasal part (>=45 ms), reliable, by following stop place:")
for pl in ("velar", "palatal", "dental", "labial"):
    rr = [r for r in allrows[True] if r["ctx"] == "stop-" + pl and r["shape"] is not None]
    pp = [float(pm.predict_proba([r["shape"]])[0, ci]) for r in rr]
    if pp:
        print(f"   before {pl}: n={len(pp)} median P(m)={np.median(pp):.2f}")
        anus.setdefault("place_part", {})[pl] = dict(n=len(pp), med=float(np.median(pp)))
rr_l = [float(pm.predict_proba([r["shape"]])[0, ci]) for r in allrows[True] if r["ctx"] == "stop-labial" and r["shape"] is not None]
rr_o = [float(pm.predict_proba([r["shape"]])[0, ci]) for r in allrows[True] if r["ctx"] in ("stop-velar", "stop-palatal", "stop-dental") and r["shape"] is not None]
if len(rr_l) > 4 and len(rr_o) > 4:
    print(f"   labial vs non-labial following stop: AUC {C.auc(rr_l, rr_o):.2f} (n={len(rr_l)} vs {len(rr_o)})"); anus["place_auc"] = dict(auc=float(C.auc(rr_l, rr_o)), n1=len(rr_l), n2=len(rr_o))
for r in allrows[True] + allrows[False]: r.pop("shape", None)

# ---- inline visarga: is the voiceless stretch before a sibilant spectrally like that sibilant?
print("\n=== 3c. inline visarga before a sibilant: spectral shape of the voiceless stretch vs the following sibilant")
dd_, dr_ = [], []
sibtok = {}
for x in A:
    if x["nucleusOk"] and len(x["onset"]) == 1 and x["onset"] in C.SIB and not x["isGroupFirst"] and x["nucleusStartS"] - x["startS"] >= .06:
        sh = C.spectral_shape(x["startS"] + .01, x["nucleusStartS"])
        if sh is not None: sibtok.setdefault(x["onset"], []).append(sh)
rng = np.random.default_rng(11); nsel = 0; per_letter = Counter()
for x in A:
    if x["mark"] == "visarga" and not x["isGroupLast"] and x["nucleusOk"] and ncls(x["ri"]) == "sibilant" and len(A[x["ri"] + 1]["onset"]) == 1:
        nx = A[x["ri"] + 1]; s_, e_ = x["nucleusStartS"], x["nucleusEndS"]
        sl = T.sl(s_, e_); vo = T.vo[sl]
        if vo.sum() == 0 or len(vo) < 4: continue
        last_v = np.where(vo)[0].max(); t_unv = T.t[sl.start + last_v] + .005
        if e_ - t_unv < .045: continue
        sh = C.spectral_shape(t_unv, e_)
        if sh is None or nx["onset"] not in sibtok: continue
        own = None
        if nx["nucleusStartS"] - nx["startS"] >= .06: own = C.spectral_shape(nx["startS"] + .01, nx["nucleusStartS"])
        if own is None: continue
        rand = sibtok[nx["onset"]][rng.integers(len(sibtok[nx["onset"]]))]
        dd_.append(float(np.linalg.norm(sh - own))); dr_.append(float(np.linalg.norm(sh - rand))); per_letter[nx["onset"]] += 1
if dd_:
    print(f"  n={len(dd_)} {dict(per_letter)}; distance(voiceless stretch, the next sibilant) median {np.median(dd_):.1f} vs distance to a random other token of the same sibilant letter {np.median(dr_):.1f}; share closer to its own sibilant {np.mean(np.array(dd_) < np.array(dr_))*100:.0f}%")
    R["visarga_sib_shape"] = dict(n=len(dd_), own=float(np.median(dd_)), rand=float(np.median(dr_)), share_closer=float(np.mean(np.array(dd_) < np.array(dr_))))
# reference: shape distance between two different tokens of the same letter, and typical voiceless-tail duration
vl = []
for x in A:
    if x["mark"] == "visarga" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) == "sibilant":
        s_, e_ = x["nucleusStartS"], x["nucleusEndS"]; sl = T.sl(s_, e_); vo = T.vo[sl]
        if vo.sum(): vl.append(e_ - (T.t[sl.start + np.where(vo)[0].max()] + .005))
print(f"  voiceless stretch (last voiced frame to next onset spike) before sibilant, visarga n={len(vl)}: median {np.median(vl)*1000:.0f} ms [{np.percentile(vl,25)*1000:.0f}-{np.percentile(vl,75)*1000:.0f}]")
R["visarga_sib_voiceless_ms"] = dict(n=len(vl), med=float(np.median(vl) * 1000), q25=float(np.percentile(vl, 25) * 1000), q75=float(np.percentile(vl, 75) * 1000))
# control: same measure for vowel akshara before a sibilant without visarga
vlc = []
for x in A:
    if x["mark"] == "" and x["coda"] == "" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) == "sibilant" and x["weightReason"] == "short-open" and C.VQ.get(x["vowel"]) in ("a", "i", "u"):
        s_, e_ = x["nucleusStartS"], x["nucleusEndS"]; sl = T.sl(s_, e_); vo = T.vo[sl]
        if vo.sum(): vlc.append(e_ - (T.t[sl.start + np.where(vo)[0].max()] + .005))
print(f"  same measure, control vowel before a sibilant without visarga n={len(vlc)}: median {np.median(vlc)*1000:.0f} ms [{np.percentile(vlc,25)*1000:.0f}-{np.percentile(vlc,75)*1000:.0f}]")
R["visarga_sib_voiceless_ctl_ms"] = dict(n=len(vlc), med=float(np.median(vlc) * 1000))

# ---- decode-difference hint for inline visarga
print("\n=== 10. decode hint, inline visarga: decode lacks the visarga vs has it")
inl = [x for x in A if x["mark"] == "visarga" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) in ("k/kh", "p/ph", "sibilant")]
dr = [x for x in inl if "ः" not in x["asrText"]]; kp = [x for x in inl if "ः" in x["asrText"]]
print(f"  inline visarga (reliable, before k/p/sibilant): n={len(inl)}; decode lacks visarga in {len(dr)}, has it in {len(kp)}")
out10 = dict(n=len(inl), dropped=len(dr), kept=len(kp))
for k, lab in (("dur", "nucleus ms"), ("tail_vo", "tail voiced share"), ("d_hfm", "tail-head delta-hfm"), ("d_lvl", "tail-head level")):
    a_ = [nuc_stats(x)[k] * (1000 if k == "dur" else 1) for x in dr if k in nuc_stats(x)]; b_ = [nuc_stats(x)[k] * (1000 if k == "dur" else 1) for x in kp if k in nuc_stats(x)]
    if len(a_) >= 5 and len(b_) >= 5:
        print(f"   {lab}: dropped median {np.median(a_):.1f} (n={len(a_)}) vs kept {np.median(b_):.1f} (n={len(b_)}); AUC {C.auc(a_, b_):.2f}, p={mannwhitneyu(a_, b_).pvalue:.2g}")
        out10[k] = dict(dropped=float(np.median(a_)), kept=float(np.median(b_)), auc=float(C.auc(a_, b_)), p=float(mannwhitneyu(a_, b_).pvalue))
R["decode_hint_inline"] = out10

R["anusvara"] = anus

# word-final m / t before a pause
print("\n=== 4c/7. word-final consonant written with virama, before a pause (group end)")
fin = {}
for ch in ("म्", "त्"):
    g = [x for x in A if x["coda"] == ch and x["isGroupLast"] and x["nucleusOk"] and codastart(x) is not None]
    rows = []
    for x in g:
        c0 = codastart(x); ve = x["voiceEndS"]
        if ve - c0 < .05: continue
        vw = C.feat(T, x["nucleusStartS"] + .01, c0 - .005, core=(0, 1)); tl = C.feat(T, c0 + .01, ve - .01, core=(0, 1))
        # burst: max 10-ms rise of 5-8 kHz level within [c0-0.03, ve+0.05]
        sl = T.sl(c0 - .03, ve + .05); b3 = T.band["b3_5000_8000"][sl]; rise = np.max(np.diff(b3)) if len(b3) > 2 else np.nan
        rows.append(dict(cl=x["lineInstance"], dur=ve - c0, vo=tl.get("vo_share", np.nan), d_lfm=tl.get("lfm", np.nan) - vw.get("lfm", np.nan), d_lvl=tl.get("lvl_tot", np.nan) - vw.get("lvl_tot", np.nan), rise=rise, vow=x["vowel"], rel=x["reliable"]))
    print(f" {ch}: n={len(g)} used={len(rows)} (reliable {sum(r['rel'] for r in rows)}); duration from coda onset spike to voice end median {np.median([r['dur'] for r in rows]):.2f} s [{np.percentile([r['dur'] for r in rows],25):.2f}-{np.percentile([r['dur'] for r in rows],75):.2f}]; pitch-voiced share {np.median([r['vo'] for r in rows]):.2f}; level change vs vowel part {np.median([r['d_lvl'] for r in rows]):.1f} dB; lfm change {np.median([r['d_lfm'] for r in rows]):+.1f} dB; max 5-8 kHz rise {np.median([r['rise'] for r in rows]):.1f} dB/10ms")
    fin[ch] = dict(n=len(g), n_used=len(rows), dur_med=float(np.median([r['dur'] for r in rows])), dur_q=[float(np.percentile([r['dur'] for r in rows], 25)), float(np.percentile([r['dur'] for r in rows], 75))], vo=float(np.median([r['vo'] for r in rows])), d_lvl=float(np.median([r['d_lvl'] for r in rows])), d_lfm=float(np.median([r['d_lfm'] for r in rows])), rise=float(np.median([r['rise'] for r in rows])))
    fin[ch]["_rows"] = rows
# control: open-vowel final tails at same offset (median coda offset)
offc = float(np.median([codastart(x) - x["nucleusStartS"] for x in A if x["coda"] in ("म्", "त्") and x["isGroupLast"] and x["nucleusOk"] and codastart(x) is not None])); print(" median vowel part before coda onset spike (ms):", round(offc * 1000))
cr = []
for x in ctl:
    c0 = x["nucleusStartS"] + offc; ve = x["voiceEndS"]
    if ve - c0 < .05: continue
    vw = C.feat(T, x["nucleusStartS"] + .01, c0 - .005, core=(0, 1)); tl = C.feat(T, c0 + .01, ve - .01, core=(0, 1))
    sl = T.sl(c0 - .03, ve + .05); b3 = T.band["b3_5000_8000"][sl]
    cr.append(dict(dur=ve - c0, vo=tl.get("vo_share", np.nan), d_lfm=tl.get("lfm", np.nan) - vw.get("lfm", np.nan), d_lvl=tl.get("lvl_tot", np.nan) - vw.get("lvl_tot", np.nan), rise=np.max(np.diff(b3)) if len(b3) > 2 else np.nan))
print(f" control open-vowel finals (same offset), n={len(cr)}: tail dur {np.median([r['dur'] for r in cr]):.2f}; voiced {np.median([r['vo'] for r in cr]):.2f}; level change {np.median([r['d_lvl'] for r in cr]):.1f}; lfm change {np.median([r['d_lfm'] for r in cr]):+.1f}; max rise {np.median([r['rise'] for r in cr]):.1f}")
fin["control"] = dict(n=len(cr), dur=float(np.median([r['dur'] for r in cr])), vo=float(np.median([r['vo'] for r in cr])), d_lvl=float(np.median([r['d_lvl'] for r in cr])), d_lfm=float(np.median([r['d_lfm'] for r in cr])), rise=float(np.median([r['rise'] for r in cr])))
for ch in ("म्", "त्"):
    rr_ = fin[ch]["_rows"]
    for k in ("d_lfm", "d_lvl", "rise", "dur"):
        a_ = [r[k] for r in rr_ if not np.isnan(r[k])]; b_ = [r[k] for r in cr if not np.isnan(r[k])]
        print(f"   {ch} vs control {k}: AUC {C.auc(a_, b_):.2f}")
        fin[ch]["auc_" + k] = float(C.auc(a_, b_))
# burst validation: known released voiceless stops after a pause (group-first k t p onsets)
bur = []
for x in A:
    if x["isGroupFirst"] and len(x["onset"]) == 1 and x["onset"] in "कतपट" and x["nucleusOk"]:
        sl = T.sl(x["startS"] - .04, x["startS"] + .09); b3 = T.band["b3_5000_8000"][sl]
        if len(b3) > 3: bur.append(np.max(np.diff(b3)))
print(f" burst-rise validation: group-first voiceless stops (k t p T) n={len(bur)} median max 5-8 kHz rise {np.median(bur):.1f} dB/10 ms; control open-vowel finals {np.median([r['rise'] for r in cr]):.1f}; AUC {C.auc(bur, [r['rise'] for r in cr if not np.isnan(r['rise'])]):.2f}")
fin["burst_val"] = dict(n=len(bur), med=float(np.median(bur)), auc=float(C.auc(bur, [r['rise'] for r in cr if not np.isnan(r['rise'])])))
for ch in fin:
    if isinstance(fin[ch], dict): fin[ch].pop("_rows", None)
R["final_cons"] = fin
# anusvara group-final
ag = [x for x in A if x["mark"] == "anusvara" and x["isGroupLast"]]; print(" anusvara at group end n =", len(ag))
R["anusvara_group_final_n"] = len(ag)
json.dump(R, open(C.OUTDIR + "/res_03.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
print("saved res_03.json")
