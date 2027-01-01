"""
rhythm_01_tempo.py -- tempo of the MSV recording in aksharas/s and matras/s, in the SAME units as
research/pronunciation-ai/scripts/tune/vg_measure.py (read it: rate = n_aksharas / clip_duration for "overall";
n_aksharas / (clip_duration - sum of inner silent runs >= 0.25 s - lead - trail) for "excluding pauses").

Here (one 30-minute chant, not a clip):
  span            = first akshara startS of the stretch  ->  voiceEndS of its last akshara
  incl. pauses    = n_aksharas / span
  excl. pauses    = n_aksharas / (span - sum of alignment majorPauses (>=0.30 s) lying inside the span)
  excl. (vg 0.25) = additionally subtract shortPauses of 0.25-0.30 s inside the span (vg_measure's threshold)
  cross-check     = n_aksharas / sum over breath groups of (voiceEndS - first akshara startS)
Also: per part, per metre, per kind, per line (distribution), drift over the recording, the Shukla verse,
and vg_measure.find_pauses() run on the Shukla excerpt to show what its own silence detector does on a drone.

Run:  source ~/SlokaSteps/ml/env.sh && python rhythm_01_tempo.py
Output: ~/SlokaSteps/ml/msv/analysis/rhythm/tempo.json  (aggregates only; no audio)
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rhythm_common as R  # noqa: E402

ak, groups, majors, shorts, lines = R.load()
short25 = [s for s in shorts if s["durationS"] >= 0.25]


def stretch_stats(xs, label):
    """xs = aksharas of ONE contiguous stretch in recited order."""
    t0 = xs[0]["startS"]
    t1 = xs[-1]["voiceEndS"]
    span = t1 - t0
    inner = [p for p in majors if p["startS"] >= t0 - 1e-6 and p["endS"] <= t1 + 1e-6]
    pz = sum(p["durationS"] for p in inner)
    pz25 = pz + sum(s["durationS"] for s in short25 if s["startS"] >= t0 and s["endS"] <= t1)
    gids = sorted({x["g"] for x in xs})
    gsum = sum(groups[g][-1]["voiceEndS"] - groups[g][0]["startS"] for g in gids)
    n = len(xs)
    mat = sum(x["matra"] for x in xs)
    return {"label": label, "n_aksharas": n, "n_matras": mat, "span_s": round(span, 3), "t0": round(t0, 3), "t1": round(t1, 3),
            "n_major_pauses_inside": len(inner), "major_pause_total_s": round(pz, 3),
            "ak_per_s_incl_pauses": round(n / span, 3), "ak_per_s_excl_pauses": round(n / (span - pz), 3),
            "ak_per_s_excl_pauses_vg025": round(n / (span - pz25), 3),
            "ak_per_s_groupsum_crosscheck": round(n / gsum, 3),
            "matra_per_s_incl": round(mat / span, 3), "matra_per_s_excl": round(mat / (span - pz), 3),
            "mean_matra_per_akshara": round(mat / n, 3)}


def runs_by(key):
    """contiguous runs of equal key in recited order -> dict key -> list of runs"""
    out, prev, cur = {}, object(), None
    for x in ak:
        k = key(x)
        if k != prev:
            cur = []
            out.setdefault(k, []).append(cur)
            prev = k
        cur.append(x)
    return out


def combine(stats_list, label):
    n = sum(s["n_aksharas"] for s in stats_list)
    span = sum(s["span_s"] for s in stats_list)
    pz = sum(s["major_pause_total_s"] for s in stats_list)
    pz25 = sum(s["span_s"] - s["n_aksharas"] / s["ak_per_s_excl_pauses_vg025"] for s in stats_list)
    mat = sum(s["n_matras"] for s in stats_list)
    return {"label": label, "n_aksharas": n, "n_matras": mat, "span_s": round(span, 2), "major_pause_total_s": round(pz, 2),
            "ak_per_s_incl_pauses": round(n / span, 3), "ak_per_s_excl_pauses": round(n / (span - pz), 3),
            "ak_per_s_excl_pauses_vg025": round(n / (span - pz25), 3),
            "matra_per_s_incl": round(mat / span, 3), "matra_per_s_excl": round(mat / (span - pz), 3),
            "n_runs": len(stats_list)}


res = {"definition": __doc__}
# ---------------------------------------------------------------- whole recording (aligned stretch) and per part
whole_runs = runs_by(lambda x: "all")["all"]
res["overall_aligned_text_only"] = stretch_stats(whole_runs[0], "first aligned akshara -> last voice end (includes the 2.58 s unreferenced stretch inside the span)")
# remove the unreferenced voiced stretch that lies inside the span from BOTH numerator-free parts: report variant
unref = [(3.647, 6.147), (402.928, 405.507)]
inside = [(a, b) for a, b in unref if a >= whole_runs[0][0]["startS"]]
extra = sum(b - a for a, b in inside)
o = res["overall_aligned_text_only"]
o["unreferenced_voiced_inside_span_s"] = round(extra, 3)
o["ak_per_s_incl_pauses_without_unreferenced"] = round(o["n_aksharas"] / (o["span_s"] - extra), 3)
# the unreferenced stretch is bordered by two majorPauses that were already subtracted; time of voice with no text is dropped from "excl":
o["ak_per_s_excl_pauses_without_unreferenced"] = round(o["n_aksharas"] / (o["span_s"] - o["major_pause_total_s"] - extra), 3)

per_part = {}
for part, rs in runs_by(lambda x: x["part"]).items():
    st = [stretch_stats(r, f"{part}#{i}") for i, r in enumerate(rs)]
    per_part[part] = combine(st, part)
res["per_part"] = per_part

per_metre = {}
for met, rs in runs_by(lambda x: x["metre"]).items():
    st = [stretch_stats(r, f"{met}#{i}") for i, r in enumerate(rs)]
    per_metre[met] = combine(st, met)
res["per_metre_contiguous_runs"] = per_metre

per_kind = {}
for k, rs in runs_by(lambda x: x["kind"]).items():
    st = [stretch_stats(r, f"{k}#{i}") for i, r in enumerate(rs)]
    per_kind[k] = combine(st, k)
res["per_kind_contiguous_runs"] = per_kind

# ---------------------------------------------------------------- per breath group (the natural unit)
def group_rows(filt=lambda g: True):
    rows = []
    for gid, xs in groups.items():
        if not filt(xs):
            continue
        span = xs[-1]["voiceEndS"] - xs[0]["startS"]
        rows.append({"g": gid, "part": xs[0]["part"], "kind": xs[0]["kind"], "metre": xs[0]["metre"], "n": len(xs),
                     "matras": sum(x["matra"] for x in xs), "span": span, "t": xs[0]["startS"],
                     "lineId": xs[0]["lineId"], "supported": xs[0]["groupSupportedBy"], "patched": xs[0]["groupPatched"],
                     "firstReliable": xs[0]["reliable"], "allReliable": all(x["reliable"] for x in xs)})
    return rows


rows_all = group_rows()
rows_good = [r for r in rows_all if r["supported"] == "both" and not r["patched"] and r["firstReliable"]]
res["groups"] = {"n_all": len(rows_all), "n_headline(support both, not patched, first akshara reliable)": len(rows_good)}


def tempo_dist(rows, label, min_n=12):
    rr = [r for r in rows if r["n"] >= min_n]
    if not rr:
        return None
    v = np.array([r["n"] / r["span"] for r in rr])
    vm = np.array([r["matras"] / r["span"] for r in rr])
    pt = R.boot_ci([[x] for x in v], np.mean)
    return {"label": label, "n_groups": len(rr), "ak_per_s_mean": round(float(v.mean()), 3), "mean_ci95": [round(pt[1], 3), round(pt[2], 3)],
            "ak_per_s_pctiles": R.pct(v, (5, 10, 25, 50, 75, 90, 95)), "sd": round(float(v.std()), 3),
            "matra_per_s_mean": round(float(vm.mean()), 3), "matra_per_s_pctiles": R.pct(vm, (10, 50, 90))}


res["group_tempo_headline"] = {}
res["group_tempo_all"] = {}
for part in ["invocation", "purva-pithika", "nyasa", "dhyana", "nama", "uttara-pithika"]:
    res["group_tempo_headline"][part] = tempo_dist([r for r in rows_good if r["part"] == part], part)
    res["group_tempo_all"][part] = tempo_dist([r for r in rows_all if r["part"] == part], part)
res["group_tempo_headline"]["ALL (n>=12)"] = tempo_dist(rows_good, "all")
res["group_tempo_all"]["ALL (n>=12)"] = tempo_dist(rows_all, "all")
res["group_tempo_headline"]["anushtubh 16-akshara lines"] = tempo_dist([r for r in rows_good if r["metre"] == "anushtubh" and r["n"] == 16], "anushtubh16", 16)
res["group_tempo_all"]["anushtubh 16-akshara lines"] = tempo_dist([r for r in rows_all if r["metre"] == "anushtubh" and r["n"] == 16], "anushtubh16", 16)
res["group_tempo_headline"]["prose groups"] = tempo_dist([r for r in rows_good if r["kind"] == "prose"], "prose", 8)
res["group_tempo_all"]["prose groups"] = tempo_dist([r for r in rows_all if r["kind"] == "prose"], "prose", 8)
for met in ["sragdhara", "upajati", "mandakranta", "vamshastha", "shalini", "jagati-unidentified"]:
    res["group_tempo_all"][met] = tempo_dist([r for r in rows_all if r["metre"] == met], met, 8)
    res["group_tempo_headline"][met] = tempo_dist([r for r in rows_good if r["metre"] == met], met, 8)


# ---------------------------------------------------------------- per-line distribution for the generator target (all 310 anushtubh 16-akshara breath groups)
pa = {p["afterRi"]: p for p in majors if p["afterRi"] is not None}
ex, inc = [], []
for gid, xs in groups.items():
    if len(xs) == 16 and xs[0]["metre"] == "anushtubh":
        voiced = xs[-1]["voiceEndS"] - xs[0]["startS"]
        ex.append(16 / voiced)
        p = pa.get(xs[-1]["ri"])
        if p and p["alignedGapS"]:
            inc.append(16 / (voiced + p["alignedGapS"]))
ex, inc = np.array(ex), np.array(inc)
res["anushtubh16_lines"] = {
    "n_lines": len(ex), "excl_pauses_ak_per_s": {**R.pct(ex, (5, 10, 25, 50, 75, 90, 95)), "min": round(float(ex.min()), 3), "max": round(float(ex.max()), 3)},
    "lines_below_3.0": int((ex < 3.0).sum()), "lines_below_3.3": int((ex < 3.3).sum()), "lines_below_3.5": int((ex < 3.5).sum()),
    "n_lines_with_following_pause": len(inc),
    "incl_following_pause_ak_per_s": {**R.pct(inc, (5, 10, 25, 50, 75, 90, 95)), "note": "16 aksharas / (voiced span + the aligned gap to the next group's first akshara)"}}

# ---------------------------------------------------------------- drift (nama anushtubh 16-akshara lines)
nama = [r for r in rows_good if r["part"] == "nama" and r["n"] == 16 and r["metre"] == "anushtubh"]
t = np.array([r["t"] for r in nama])
v = np.array([r["n"] / r["span"] for r in nama])
slope, icpt = np.polyfit(t / 60.0, v, 1)
rng = np.random.default_rng(R.SEED)
sl = []
for _ in range(2000):
    i = rng.integers(0, len(t), len(t))
    sl.append(np.polyfit(t[i] / 60.0, v[i], 1)[0])
bins = [(406, 600), (600, 800), (800, 1000), (1000, 1200), (1200, 1403)]
res["drift_nama_anushtubh_lines"] = {
    "n_lines": len(nama), "slope_ak_per_s_per_minute": round(float(slope), 4),
    "slope_ci95": [round(float(np.percentile(sl, 2.5)), 4), round(float(np.percentile(sl, 97.5)), 4)],
    "pearson_r": round(float(np.corrcoef(t, v)[0, 1]), 3), "intercept_at_t0": round(float(icpt), 3),
    "by_time_bin": [{"bin_s": [a, b], "n": int(((t >= a) & (t < b)).sum()), "mean_ak_per_s": round(float(v[(t >= a) & (t < b)].mean()), 3)} for a, b in bins]}
# all-sections drift on 5-minute windows using all aligned groups: ak / voiced span, pooled
win = []
for a in range(0, 1800, 300):
    rr = [r for r in rows_all if a <= r["t"] < a + 300]
    if rr:
        win.append({"window_s": [a, a + 300], "n_groups": len(rr), "ak_per_s_pooled_excl_pauses": round(sum(r["n"] for r in rr) / sum(r["span"] for r in rr), 3),
                    "parts": sorted({r["part"] for r in rr})})
res["drift_5min_windows_all_groups"] = win

# ---------------------------------------------------------------- Shukla verse
sh = [x for x in ak if x["lineId"].startswith("inv-v001")]
res["shukla"] = stretch_stats(sh, "inv-v001 (6.94-15.65 s)")
for ln in ("inv-v001.1", "inv-v001.2"):
    xs = [x for x in sh if x["lineId"] == ln]
    res["shukla_" + ln] = stretch_stats(xs, ln)
    res["shukla_" + ln]["voiced_only_ak_per_s"] = round(len(xs) / (xs[-1]["voiceEndS"] - xs[0]["startS"]), 3)
res["shukla"]["gap_between_lines_majorPause"] = [p for p in majors if p["afterLineId"] == "inv-v001.1"]
# same stretch with excl. the start-of-line to start-of-line difference: first line start -> second line start, 32 aksharas
res["shukla"]["matras"] = sum(x["matra"] for x in sh)
# an akshara-count-only variant: onset of first akshara to onset of LAST akshara (excludes the dying-away of the final syllable)
res["shukla"]["ak_per_s_first_to_last_onset_excl_pause"] = round((len(sh) - 1) / ((sh[-1]["startS"] - sh[0]["startS"]) - sum(p["durationS"] for p in res["shukla"]["gap_between_lines_majorPause"])), 3)

# ---------------------------------------------------------------- vg_measure.find_pauses on the excerpt (drone)
try:
    tune = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts", "tune")
    sys.path.insert(0, tune)
    import soundfile as sf
    import vg_measure as VG  # noqa: E402  (read-only import; its heavy imports are inside functions)
    x, sr = sf.read(os.path.join(R.MSV, "audio", "msv_16k_mono.wav"), dtype="float32")
    clip = x[int(6.94 * sr): int(15.65 * sr)]
    pz = VG.find_pauses(clip, sr)
    dur = len(clip) / sr
    speaking = dur - pz["pause_total_s"] - pz["lead_silence_s"] - pz["trail_silence_s"]
    res["vg_measure_find_pauses_on_shukla_excerpt"] = {
        "clip_s": round(dur, 3), "threshold_db": pz["threshold_db"], "pauses_found": pz["pauses"], "short_silences": pz["short_silences_120_250ms"],
        "lead": pz["lead_silence_s"], "trail": pz["trail_silence_s"],
        "vg_formula_overall": round(32 / dur, 2), "vg_formula_excluding_pauses": round(32 / speaking, 2),
        "note": "the 6.94-15.65 s excerpt cut by the alignment's own times; vg_measure's detector is a level threshold 35 dB under the clip's 95th percentile"}
except Exception as e:  # report, do not hide
    res["vg_measure_find_pauses_on_shukla_excerpt"] = {"error": f"{type(e).__name__}: {e}"}

R.dump(res, "tempo.json")

# ---------------------------------------------------------------- print
def p(s):
    keys = ["n_aksharas", "span_s", "major_pause_total_s", "ak_per_s_incl_pauses", "ak_per_s_excl_pauses", "ak_per_s_excl_pauses_vg025", "matra_per_s_incl", "matra_per_s_excl"]
    print(f"{s['label'][:60]:<60}", *[f"{k.split('_')[0] if False else k}={s.get(k)}" for k in keys])

print("\n== overall"); print(res["overall_aligned_text_only"])
print("\n== per part"); [p(s) for s in per_part.values()]
print("\n== per metre"); [p(s) for s in per_metre.values()]
print("\n== per kind"); [p(s) for s in per_kind.values()]
print("\n== group tempo headline"); [print(k, v) for k, v in res["group_tempo_headline"].items()]
print("\n== group tempo all"); [print(k, v) for k, v in res["group_tempo_all"].items()]
print("\n== anushtubh16", res["anushtubh16_lines"])
print("\n== drift", res["drift_nama_anushtubh_lines"]); [print(w) for w in win]
print("\n== shukla"); [print(k, res[k]) for k in res if k.startswith("shukla")]
print("\n== vg find_pauses", res["vg_measure_find_pauses_on_shukla_excerpt"])
