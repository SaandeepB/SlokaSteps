"""Stage V: om / harih om, avagraha (elided a), word-final t/m detail, and a stratified decode-hint check.
Run: source ~/SlokaSteps/ml/env.sh && python vowel_04_om_avagraha_finals.py -> analysis/vowels/res_04.json"""
import json, numpy as np
from collections import Counter
import vowel_common as C
from scipy.stats import mannwhitneyu
T = C.Tracks(); A = C.load_align(); R = {}
ref = json.load(open(C.MSV + "/text/reference.json")); rl = {}
for s in ref["sections"]:
    for v in s["verses"]:
        for l in v["lines"]: rl[l["id"]] = l
rec = json.load(open(C.MSV + "/align/as_recited.json"))

# ------------------------------------------------------------------ 9. om
print("=== 9. om (aksharas with the OM sign)")
oms = [x for x in A if "om" in x["weightReason"]]
ctx = {k: v for k, v in ((l["lineId"], l) for l in rec["lines"])}
rows = []
for x in oms:
    ch = {c[1]: c[2] for c in x["chars"]}
    o0 = x["chars"][0][2]; n0 = [c[2] for c in x["chars"] if c[1] == "coda"]
    end = x["voiceEndS"] if x["isGroupLast"] else x["endS"]
    vend = n0[0] if n0 else end
    vw = C.feat(T, o0 + .01, vend - .005, core=(0, 1)) if vend - o0 > .03 else {}
    nz = C.feat(T, n0[0] + .005, end - .005, core=(0, 1)) if n0 and end - n0[0] > .03 else {}
    sp = C.spectral_shape(n0[0] if n0 else end, end) if n0 and end - n0[0] > .045 else None
    rows.append(dict(line=x["lineId"], t=o0, v_ms=(vend - o0) * 1000, n_ms=(end - n0[0]) * 1000 if n0 else None, vo_v=vw.get("vo_share"), vo_n=nz.get("vo_share"), lfm_v=vw.get("lfm"), lfm_n=nz.get("lfm"), reliable=x["reliable"], roman=x["roman"], gf=x["isGroupFirst"], gl=x["isGroupLast"]))
    print(f"  {x['lineId']:12s} t={o0:8.2f} o-part {rows[-1]['v_ms']:.0f} ms, n-part {rows[-1]['n_ms'] if rows[-1]['n_ms'] is None else round(rows[-1]['n_ms'])} ms, voiced o/n {rows[-1]['vo_v']}/{rows[-1]['vo_n']}, lfm o/n {rows[-1]['lfm_v'] and round(rows[-1]['lfm_v'],1)}/{rows[-1]['lfm_n'] and round(rows[-1]['lfm_n'],1)} reliable={x['reliable']} spelled '{x['roman']}'")
vs = np.array([r["v_ms"] for r in rows]); ns = np.array([r["n_ms"] for r in rows if r["n_ms"] is not None])
print(f"  sites n={len(rows)}; o-part median {np.median(vs):.0f} ms (range {vs.min():.0f}-{vs.max():.0f}); n-part n={len(ns)} median {np.median(ns):.0f} ms (range {ns.min():.0f}-{ns.max():.0f}); none is flagged reliable: {not any(r['reliable'] for r in rows)}")
R["om"] = dict(n=len(rows), v_med=float(np.median(vs)), v_rng=[float(vs.min()), float(vs.max())], n_n=len(ns), n_med=float(np.median(ns)), n_rng=[float(ns.min()), float(ns.max())], sites=[{k: (v if not isinstance(v, np.generic) else v.item()) for k, v in r.items()} for r in rows])
# OM in reference lines that contain 'हरिः ॐ'
hh = [(l["lineId"], l["text"]) for l in rec["lines"] if "हरिः" in l["text"] and "ॐ" in l["text"]]
print("  recited lines containing 'हरिः ॐ':", hh[:3], "; lines whose text starts with ॐ:", [(l["lineId"], l["text"][:20]) for l in rec["lines"] if l["text"].startswith("ॐ")][:8])
R["om"]["harih_om_lines"] = [h[0] for h in hh]
# comparison: ordinary long o with a closing nasal (anusvara) and plain o
plain_o = [x for x in A if x["vowel"] == "ओ" and x["weightReason"] == "long-vowel" and x["durationReliable"] and not x["isGroupLast"] and x["nucleusOk"]]
print("  reference: ordinary long ओ (open, reliable) nucleus ms", C.med_iqr([(x['nucleusEndS'] - x['nucleusStartS']) * 1000 for x in plain_o]))

# ------------------------------------------------------------------ 8. avagraha
print("\n=== 8. avagraha: vowel before an elided a")
sites = []
for ln in rec["lines"]:
    L = rl.get(ln["lineId"])
    if not L or "ऽ" not in L["text"]: continue
    ak = [x for x in A if x["lineInstance"] == ln["k"]]
    if not ak: continue
    # char offset of each avagraha inside its word in the ORIGINAL (reference) text with spaces removed
    words = L["text"].replace("।", " ").replace("॥", " ").split()
    plain = "".join(w.replace("ऽ", "") for w in words)
    pos = []; off = 0
    for w in words:
        for j, ch in enumerate(w):
            if ch == "ऽ": pos.append(off + len(w[:j].replace("ऽ", "")))
        off += len(w.replace("ऽ", ""))
    acc = 0; ends = {}
    for x in ak:
        acc += len(x["text"]); ends[acc] = x
    for p in pos:
        if p in ends: sites.append((ln["lineId"], ends[p]))
print("  avagraha sites in recited lines:", len(sites), "matched to a preceding akshara by character offset")
bef = [x for _, x in sites if x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"]]
print("  preceding vowel counts:", Counter(C.VQ.get(x["vowel"]) for _, x in sites))
ctrl_o = [x for x in A if x["vowel"] == "ओ" and x["weightReason"] == "long-vowel" and x["nucleusOk"] and x["durationReliable"] and not x["isGroupLast"] and not x["mark"] and not x["coda"] and not x["isPadaFinal"]]
b_o = [x for x in bef if x["vowel"] == "ओ" and x["weightReason"] == "long-vowel" and not x["isPadaFinal"]]
def d(x): return (x["nucleusEndS"] - x["nucleusStartS"]) * 1000
def ioi(x): return x["vowelIoiS"] * 1000 if x["vowelIoiS"] is not None else np.nan
a_ = np.array([d(x) for x in b_o]); c_ = np.array([d(x) for x in ctrl_o])
ca = np.array([x["lineInstance"] for x in b_o]); cc = np.array([x["lineInstance"] for x in ctrl_o])
pt, lo, hi = C.boot(lambda v: np.mean(v[0]) - np.mean(v[1]), [(a_, ca), (c_, cc)])
print(f"  long o before avagraha (open, reliable, not pada-final) n={len(a_)}: nucleus mean {a_.mean():.0f} ms; other open long o n={len(c_)}: {c_.mean():.0f} ms; diff {pt:.0f} [{lo:.0f},{hi:.0f}]")
a2 = np.array([ioi(x) for x in b_o]); c2 = np.array([ioi(x) for x in ctrl_o]); m1 = ~np.isnan(a2); m2 = ~np.isnan(c2)
pt2, lo2, hi2 = C.boot(lambda v: np.mean(v[0]) - np.mean(v[1]), [(a2[m1], ca[m1]), (c2[m2], cc[m2])])
print(f"  vowel-onset-to-next-vowel-onset interval: before avagraha {a2[m1].mean():.0f} ms vs other {c2[m2].mean():.0f} ms; diff {pt2:.0f} [{lo2:.0f},{hi2:.0f}]  (an extra full short a would add about {np.median([d(x) for x in A if x['vowel']=='अ' and x['weightReason']=='short-open' and x['durationReliable'] and not x['isGroupLast'] and x['nucleusOk']]):.0f} ms plus its onset)")
# the akshara after the avagraha: starts with the next word's first consonant or vowel; is a vowel akshara
nxt = [A[x["ri"] + 1] for x in bef if x["ri"] + 1 < len(A)]
print("  next akshara onset after avagraha site:", Counter(n['onset'][:1] or 'vowel-initial' for n in nxt).most_common(6))
R["avagraha"] = dict(sites=len(sites), reliable_used=len(bef), long_o_before=len(a_), mean_before=float(a_.mean()), mean_ctrl=float(c_.mean()), n_ctrl=len(c_), diff=pt, lo=lo, hi=hi, ioi_before=float(a2[m1].mean()), ioi_ctrl=float(c2[m2].mean()), ioi_diff=pt2, ioi_lo=lo2, ioi_hi=hi2, vowels=dict(Counter(C.VQ.get(x['vowel']) for _, x in sites)))

# ------------------------------------------------------------------ 7. final t, m: detail of voicing around the coda onset spike
print("\n=== 7. word-final t / m before a pause: voicing around the coda onset spike")
def cs(x): 
    m = [c[2] for c in x["chars"] if c[1] == "coda"]; return m[0] if m else None
for ch in ("त्", "म्"):
    g = [x for x in A if x["coda"] == ch and x["isGroupLast"] and x["nucleusOk"] and cs(x) is not None]
    pre = []; post1 = []; post2 = []; lv = []
    for x in g:
        c0 = cs(x); ve = x["voiceEndS"]
        pre.append(T.vo[T.sl(c0 - .05, c0)].mean()); post1.append(T.vo[T.sl(c0, c0 + .05)].mean()); post2.append(T.vo[T.sl(c0 + .05, ve)].mean() if ve > c0 + .06 else np.nan)
        # level contour: b_tot at c0-50ms, c0, c0+100ms, voice end - 50 ms relative to vowel level
        base = np.median(T.band["b_tot_100_8000"][T.sl(x["nucleusStartS"] + .02, c0 - .01)])
        lv.append([np.median(T.band["b_tot_100_8000"][T.sl(a, b)]) - base for a, b in ((c0 - .03, c0), (c0, c0 + .05), (c0 + .05, c0 + .15), (max(c0 + .15, ve - .06), ve))])
    lv = np.array(lv)
    print(f"  {ch} n={len(g)}: voiced share 50 ms before the spike {np.nanmedian(pre):.2f}, first 50 ms after {np.nanmedian(post1):.2f}, rest to voice end {np.nanmedian(post2):.2f}; level re vowel (dB) at -30..0, 0..50, 50..150 ms, last 60 ms: {np.round(np.nanmedian(lv,axis=0),1)}")
    R.setdefault("final_detail", {})[ch] = dict(n=len(g), vo_pre=float(np.nanmedian(pre)), vo_post1=float(np.nanmedian(post1)), vo_post2=float(np.nanmedian(post2)), lvl=[float(v) for v in np.nanmedian(lv, axis=0)])
# whether t-final aksharas are followed in text by anything: counts of all virama finals in the whole recording
print("  all coda counts:", Counter((x["coda"], x["isGroupLast"]) for x in A if x["coda"]))

# ------------------------------------------------------------------ 10. stratified decode hint (inline visarga before sibilant only)
print("\n=== 10b. decode hint, stratified: inline visarga before a sibilant only")
def ncls(ri):
    if ri + 1 >= len(A) or A[ri]["isGroupLast"]: return None
    n = A[ri + 1]; c = n["onset"][:1]
    return "sib" if c in C.SIB and not n["isGroupFirst"] else ("p/k" if c in "पफकख" else "other")
inl = [x for x in A if x["mark"] == "visarga" and not x["isGroupLast"] and x["nucleusOk"] and x["durationReliable"] and ncls(x["ri"]) == "sib"]
dr = [x for x in inl if "ः" not in x["asrText"]]; kp = [x for x in inl if "ः" in x["asrText"]]
def vl(x):
    s_, e_ = x["nucleusStartS"], x["nucleusEndS"]; sl = T.sl(s_, e_); vo = T.vo[sl]
    return (e_ - (T.t[sl.start + np.where(vo)[0].max()] + .005)) * 1000 if vo.sum() else np.nan
out = dict(n=len(inl), dropped=len(dr), kept=len(kp))
for lab, f in (("nucleus ms", d), ("voiceless stretch before the next onset (ms)", vl)):
    a_ = np.array([f(x) for x in dr]); b_ = np.array([f(x) for x in kp]); a_ = a_[~np.isnan(a_)]; b_ = b_[~np.isnan(b_)]
    print(f"  {lab}: decode lacks visarga median {np.median(a_):.0f} (n={len(a_)}) vs decode has it {np.median(b_):.0f} (n={len(b_)}); AUC {C.auc(a_, b_):.2f}, p={mannwhitneyu(a_, b_).pvalue:.2g}")
    out[lab] = dict(dropped=float(np.median(a_)), kept=float(np.median(b_)), auc=float(C.auc(a_, b_)), p=float(mannwhitneyu(a_, b_).pvalue))
R["decode_hint_sib"] = out
json.dump(R, open(C.OUTDIR + "/res_04.json", "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
