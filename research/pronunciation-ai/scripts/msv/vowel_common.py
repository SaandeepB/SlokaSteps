"""Shared helpers for the vowel / nasal / visarga analysis (stage V). Data stays under ~/SlokaSteps/ml/msv."""
import json, numpy as np
MSV = "/Users/bodas/SlokaSteps/ml/msv"
OUTDIR = MSV + "/analysis/vowels"
RNG = np.random.default_rng(20261221)

SIB = set("शषस")
KK = set("कख"); PP = set("पफ")
STOP_PLACE = {}
for pl, cs in {"velar": "कखगघ", "palatal": "चछजझ", "retroflex": "टठडढ", "dental": "तथदध", "labial": "पफबभ"}.items():
    for c in cs: STOP_PLACE[c] = pl
NASAL_ONSET = set("नमणञङ")


class Tracks:
    """All frame tracks resampled to the Praat pitch grid (10 ms)."""
    def __init__(self):
        F = np.load(OUTDIR + "/frames.npz")
        self.t = F["tp"]
        self.vo = F["f0"] > 0
        self.f0 = F["f0"]
        def nearest(tsrc):
            i = np.clip(np.searchsorted(tsrc, self.t), 1, len(tsrc) - 1)
            return np.where(np.abs(tsrc[i - 1] - self.t) <= np.abs(tsrc[i] - self.t), i - 1, i)
        fi = nearest(F["tf"]); si = nearest(F["tt"])
        self.F = F["F"][fi]; self.B = F["B"][fi]
        self.band = {k: F[k][si] for k in F.files if k.startswith("b") or k.startswith("n_")}
        self.cen_hi = F["cen_hi"][si]
        self.hf_minus_mid = self.band["b3_5000_8000"] - self.band["b1_600_3000"]
        self.lf_minus_f1 = self.band["n_250_500"] - self.band["n_700_1200"]

    def sl(self, s, e):
        i = int(np.searchsorted(self.t, s)); j = int(np.searchsorted(self.t, e))
        return slice(i, max(j, i))


def load_align():
    a = json.load(open(MSV + "/align/alignment.json"))["aksharas"]
    return a


def boot(stat, groups, nrep=1000, seed=7):
    """Cluster bootstrap. groups = list of (values ndarray, cluster ids ndarray); stat(list_of_value_arrays)->float.
    Clusters (recited line instances) are resampled with replacement and shared across groups.
    Returns (point, lo, hi) with a 95 percent percentile interval."""
    rng = np.random.default_rng(seed)
    allc = np.unique(np.concatenate([c for _, c in groups]))
    idx = [{c: np.where(cc == c)[0] for c in np.unique(cc)} for _, cc in groups]
    pt = stat([v for v, _ in groups])
    out = []
    for _ in range(nrep):
        draw = rng.choice(allc, size=len(allc), replace=True)
        vs = []
        for (v, _), ix in zip(groups, idx):
            sel = [ix[c] for c in draw if c in ix]
            vs.append(v[np.concatenate(sel)] if sel else v[:0])
        if all(len(x) for x in vs):
            out.append(stat(vs))
    out = np.array(out)
    return float(pt), float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))


def med_iqr(v):
    v = np.asarray(v, float)
    if len(v) == 0: return "n=0"
    return f"{np.median(v):.0f} [{np.percentile(v,25):.0f}-{np.percentile(v,75):.0f}] n={len(v)}"


def auc(pos, neg):
    """Mann-Whitney AUC: probability that a random positive value exceeds a random negative one."""
    pos = np.asarray(pos, float); neg = np.asarray(neg, float)
    allv = np.concatenate([pos, neg])
    r = allv.argsort().argsort() + 1.0
    # average ranks for ties
    from scipy.stats import rankdata
    r = rankdata(allv)
    return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


# ---------------------------------------------------------------- per-span features
VQ = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ri", "ऌ": "li",
      "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au"}
CLASS3 = {"a": "A", "aa": "A", "i": "I", "ii": "I", "u": "U", "uu": "U"}

_audio = {}
def audio():
    if "y" not in _audio:
        import soundfile as sf
        y, sr = sf.read(MSV + "/audio/msv_48k_mono.wav", dtype="float32")
        _audio["y"] = y; _audio["sr"] = sr
    return _audio["y"], _audio["sr"]

BAND_EDGES = [250, 400, 600, 800, 1000, 1300, 1700, 2200, 2800, 3500, 4500, 6000]
def spectral_shape(s, e):
    """Mean log-power in 11 bands between 250 Hz and 6 kHz over the span (1024-point frames, 10 ms hop),
    minus the mean over bands (spectral SHAPE, level removed). None if the span is shorter than 3 frames."""
    y, sr = audio()
    i0 = int(s * sr); i1 = int(e * sr)
    hop = int(0.01 * sr); n = 1024
    if i1 - i0 < n + 2 * hop: return None
    w = np.hanning(n)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    P = []
    for i in range(i0, i1 - n, hop):
        P.append(np.abs(np.fft.rfft(y[i:i + n] * w)) ** 2)
    P = np.mean(P, axis=0)
    out = []
    for lo, hi in zip(BAND_EDGES[:-1], BAND_EDGES[1:]):
        m = (freqs >= lo) & (freqs < hi)
        out.append(10 * np.log10(P[m].sum() + 1e-14))
    out = np.array(out)
    return out - out.mean()


def feat(T, s, e, core=(0.25, 0.75)):
    """Acoustic features of a span [s,e). All times in seconds."""
    sl = T.sl(s, e)
    n = sl.stop - sl.start
    d = {"dur": e - s, "nfr": n}
    if n <= 0:
        return d
    vo = T.vo[sl]
    d["nvo"] = int(vo.sum()); d["vo_share"] = float(vo.mean())
    d["lvl_mid"] = float(np.median(T.band["b1_600_3000"][sl]))
    d["lvl_tot"] = float(np.median(T.band["b_tot_100_8000"][sl]))
    d["hfm"] = float(np.median(T.hf_minus_mid[sl]))
    d["lfm"] = float(np.median(T.lf_minus_f1[sl]))
    cs = T.sl(s + core[0] * (e - s), s + core[1] * (e - s))
    cvo = T.vo[cs]
    if cvo.sum() >= 2:
        Fm = T.F[cs][cvo]
        d["F1"], d["F2"], d["F3"] = [float(v) for v in np.nanmedian(Fm, axis=0)]
    return d


def thirds(T, s, e):
    """F1,F2,F3 medians of the first and last third (voiced frames only) of a span."""
    out = []
    for a, b in ((0.1, 0.4), (0.6, 0.9)):
        cs = T.sl(s + a * (e - s), s + b * (e - s)); cvo = T.vo[cs]
        out.append(np.nanmedian(T.F[cs][cvo], axis=0) if cvo.sum() >= 2 else np.full(3, np.nan))
    return out
