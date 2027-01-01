"""
sv_metrics.py -- measurement functions for report 22 (import only; the runner is sv_02_measure.py).

Four measurements, the same code for every clip:
  (a) timing      : energy-based speech span and pauses, syllables per second;
  (b) inherent a  : torchaudio MMS_FA forced alignment to a romanisation that writes every inherent a;
                    per vowel site: slot length (token start -> next token start), the aligner's own
                    posterior for the vowel inside its slot, and the change in CTC log-likelihood when
                    that one vowel is removed from the transcript; a second opinion from the Su-srota
                    CTC emissions (transcript with a virama at the site vs without);
  (c) round trip  : Su-srota greedy transcript, akshara error rate against the expected text (asr-only evidence);
  (d) tune        : Praat F0 (parselmouth), range in semitones, share of voiced frames within 50 cents of the
                    best K levels (K = 3, 5) with the value a single-hump distribution of the same spread
                    would give, and the share of voiced frames inside steady stretches.

Models: MMS_FA weights are CC-BY-NC 4.0 and the Su-srota weights carry no licence: local measurement only.
Nothing here is a pronunciation score.
"""
from __future__ import annotations

import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sv_common as C  # noqa: E402

MMS_STRIDE_S = 0.02
HOP_S = 0.01
MIN_PAUSE_S = 0.15
SIL_DB_BELOW_P95 = 35.0


# ----------------------------------------------------------------------------- audio, energy, pauses

def load_audio(path: str) -> tuple[np.ndarray, int]:
    import soundfile as sf
    x, sr = sf.read(path, dtype="float32", always_2d=True)
    return x.mean(axis=1), sr


def frame_db(x: np.ndarray, sr: int, hop_s: float = HOP_S, win_s: float = 0.025) -> np.ndarray:
    hop, win = int(round(hop_s * sr)), int(round(win_s * sr))
    n = max(1, 1 + (len(x) - win) // hop) if len(x) >= win else 1
    out = np.empty(n)
    for i in range(n):
        seg = x[i * hop: i * hop + win]
        out[i] = 10 * np.log10(float(np.mean(seg * seg)) + 1e-12)
    return out


def timing(x: np.ndarray, sr: int) -> dict:
    db = frame_db(x, sr)
    ref = float(np.percentile(db, 95))
    sil = db < (ref - SIL_DB_BELOW_P95)
    idx = np.where(~sil)[0]
    if idx.size == 0:
        return {"speechStartS": 0.0, "speechEndS": 0.0, "pauses": [], "silMask": sil.tolist()}
    s0, s1 = int(idx[0]), int(idx[-1]) + 1
    pauses, i = [], s0
    while i < s1:
        if sil[i]:
            j = i
            while j < s1 and sil[j]:
                j += 1
            if (j - i) * HOP_S >= MIN_PAUSE_S:
                pauses.append({"startS": round(i * HOP_S, 3), "endS": round(j * HOP_S, 3), "durS": round((j - i) * HOP_S, 3)})
            i = j
        else:
            i += 1
    return {"fileDurationS": round(len(x) / sr, 3), "speechStartS": round(s0 * HOP_S, 3), "speechEndS": round(s1 * HOP_S, 3),
            "pauses": pauses, "refDb": round(ref, 1), "_sil": sil}


SEG_MIN_PAUSE_S = 0.30
SEG_MARGIN_S = 0.12


def speech_segments(tim: dict) -> list[tuple[float, float]]:
    """Stretches of speech between pauses of >= 0.30 s, each widened by 0.12 s. Both models are run on these
    stretches one at a time: on whole clips with long silences (slow, one-pada-per-line clips have 1-2 s
    pauses) both the aligner and the ASR dropped entire lines that are plainly present when the same audio
    is decoded stretch by stretch (found on tvameva, pace 0.6; see report 22, section 2)."""
    cuts = [p for p in tim["pauses"] if p["durS"] >= SEG_MIN_PAUSE_S]
    edges = [tim["speechStartS"]] + [t for p in cuts for t in (p["startS"], p["endS"])] + [tim["speechEndS"]]
    segs = []
    for k in range(0, len(edges), 2):
        a, b = edges[k], edges[k + 1]
        segs.append((max(0.0, a - SEG_MARGIN_S), b + SEG_MARGIN_S))
    return segs


# ----------------------------------------------------------------------------- MMS_FA

class MMS:
    def __init__(self):
        import torch
        import torchaudio
        self.torch, self.ta = torch, torchaudio
        bundle = torchaudio.pipelines.MMS_FA
        self.labels = list(bundle.get_labels(star=None))
        self.dict = bundle.get_dict(star=None)
        self.model = bundle.get_model(with_star=False).eval()   # CPU on purpose (another study uses the GPU)

    def emission(self, x: np.ndarray, sr: int, segs: list[tuple[float, float]] | None = None):
        """Log-probabilities [T, 28] and the time (s, in the clip) of every frame. With `segs`, each stretch
        is passed through the model on its own and the frames are concatenated in time order."""
        segs = segs or [(0.0, len(x) / sr)]
        ems, times = [], []
        for a, b in segs:
            seg = x[int(a * sr): int(b * sr)]
            t = self.torch.from_numpy(np.ascontiguousarray(seg)).unsqueeze(0)
            if sr != 16000:
                t = self.ta.functional.resample(t, sr, 16000)
            with self.torch.inference_mode():
                em, _ = self.model(t)
            ems.append(em[0])
            times.append(a + MMS_STRIDE_S * np.arange(em.shape[1]))
        return self.torch.cat(ems, dim=0), np.concatenate(times)

    def greedy(self, em) -> str:
        out, prev = [], -1
        for i in em.argmax(1).tolist():
            if i != prev and i != 0:
                out.append(self.labels[i])
            prev = i
        return "".join(out)

    def ids(self, chars: list[str]):
        return self.torch.tensor([[self.dict[c] for c in chars]], dtype=self.torch.int32)

    def loglik(self, em, chars: list[str]) -> float:
        F = self.torch.nn.functional
        tg = self.ids(chars).long()
        loss = F.ctc_loss(em.unsqueeze(1), tg, self.torch.tensor([em.shape[0]]), self.torch.tensor([tg.shape[1]]),
                          blank=0, reduction="sum", zero_infinity=False)
        return -float(loss)

    def align(self, em, chars: list[str]) -> list[dict]:
        """Forced alignment -> one span per character: startFrame, endFrame (exclusive), pMax, pMean."""
        ali, sc = self.ta.functional.forced_align(em.unsqueeze(0), self.ids(chars), blank=0)
        ali, sc = ali[0].tolist(), sc[0].exp().tolist()
        spans, t, T = [], 0, len(ali)
        while t < T:
            if ali[t] == 0:
                t += 1
                continue
            u = t
            while u < T and ali[u] == ali[t]:
                u += 1
            spans.append({"startFrame": t, "endFrame": u, "pMax": float(max(sc[t:u])), "pMean": float(np.mean(sc[t:u]))})
            t = u
        assert len(spans) == len(chars), (len(spans), len(chars))
        return spans


def inherent_vowel_table(mms: MMS, em, ftime: np.ndarray, aks: list[dict], tim: dict) -> dict:
    """Per-vowel records from the forced alignment + the leave-one-out likelihood test."""
    toks = C.romanise(aks)
    chars = [t["ch"] for t in toks]
    spans = mms.align(em, chars)
    ll_full = mms.loglik(em, chars)
    sil = tim["_sil"]
    speech_end = tim["speechEndS"]
    rows = []
    for k, (t, sp) in enumerate(zip(toks, spans)):
        if t["role"] != "V":
            continue
        a = aks[t["ak"]]
        start = float(ftime[sp["startFrame"]])
        # the vowel's slot ends where the next DIFFERENT character starts (skip the 2nd letter of aa/ii/ai ...)
        k2 = k + 1
        while k2 < len(toks) and toks[k2]["role"] == "v":
            k2 += 1
        nxt = float(ftime[spans[k2]["startFrame"]]) if k2 < len(toks) else speech_end
        # stop the slot at the first silence of >= 60 ms inside it (word-final vowel before a pause)
        f0, f1 = int(round(start / HOP_S)), int(round(nxt / HOP_S))
        end, run = nxt, 0
        for f in range(f0, min(f1, len(sil))):
            run = run + 1 if sil[f] else 0
            if run >= 6:
                end = (f - run + 1) * HOP_S
                break
        row = {"ak": a["idx"], "text": a["text"], "word": a["word"], "vowel": a["vowel"], "vowelLength": a["vowelLength"],
               "site": a["site"], "shortOther": a["shortOther"], "startS": round(start, 3),
               "slotMs": round(1000 * max(0.0, end - start), 1), "pMax": round(sp["pMax"], 4)}
        if a["vowelLength"] == "short":
            ll_wo = mms.loglik(em, chars[:k] + chars[k + 1:])
            row["dLL"] = round(ll_full - ll_wo, 3)   # > 0: the transcript WITH this vowel explains the audio better
        rows.append(row)
    vowel_start = {r["ak"]: r["startS"] for r in rows}
    return {"roman": "".join(chars), "llFull": round(ll_full, 2), "llPerChar": round(ll_full / len(chars), 4),
            "greedy": mms.greedy(em), "rows": rows, "vowelStartS": vowel_start,
            "tokenStartS": [round(float(ftime[s["startFrame"]]), 3) for s in spans], "tokenAk": [t["ak"] for t in toks]}


# Decision rule for "a measurable vowel segment". Both thresholds were written here BEFORE any control clip
# was measured (0.5 = the aligner itself prefers the vowel at some frame of its slot; 0 = the transcript with
# the vowel is the likelier one) and were not tuned afterwards. Three classes per site:
#   clear  : pMax >= 0.5 and dLL > 0     -> counted as "retained"
#   weak   : dLL > 0 but pMax < 0.5      -> a segment is there but the aligner does not hear it as 'a'
#                                           (coloured towards e/o/u by its neighbours, or very short)
#   absent : dLL <= 0                    -> the transcript WITHOUT this vowel explains the audio at least as well
RETAIN_PMAX = 0.5
RETAIN_DLL = 0.0


def site_class(row: dict) -> str:
    if row.get("dLL", 1.0) <= RETAIN_DLL:
        return "absent"
    return "clear" if row["pMax"] >= RETAIN_PMAX else "weak"


def retained(row: dict) -> bool:
    return site_class(row) == "clear"


def summarise_sites(rows: list[dict]) -> dict:
    out = {}
    ref_slots = [r["slotMs"] for r in rows if r["shortOther"] and retained(r)]
    ref_med = float(np.median(ref_slots)) if ref_slots else None
    prot = [r["slotMs"] for r in rows if r["site"] == "MP" and retained(r)]
    out["refShortIU"] = {"n": len([r for r in rows if r["shortOther"]]), "nRetained": len(ref_slots),
                         "medianSlotMs": ref_med}
    for site in ("WF", "WF1", "MC", "MP"):
        rs = [r for r in rows if r["site"] == site]
        if not rs:
            out[site] = {"n": 0}
            continue
        cls = [site_class(r) for r in rs]
        keep = [r for r in rs if retained(r)]
        med = float(np.median([r["slotMs"] for r in keep])) if keep else None
        out[site] = {"n": len(rs), "nRetained": len(keep), "nWeak": cls.count("weak"), "nAbsent": cls.count("absent"),
                     "share": round(len(keep) / len(rs), 3),
                     "medianSlotMs": med,
                     "slotVsShortIU": round(med / ref_med, 2) if (med and ref_med) else None,
                     "slotVsProtectedA": round(med / float(np.median(prot)), 2) if (med and prot) else None,
                     "medianPMax": round(float(np.median([r["pMax"] for r in rs])), 3),
                     "medianDLL": round(float(np.median([r["dLL"] for r in rs])), 2),
                     "minDLL": round(float(min(r["dLL"] for r in rs)), 2),
                     "weak": [f"{r['text']}({r['word']})" for r, c in zip(rs, cls) if c == "weak"],
                     "absent": [f"{r['text']}({r['word']})" for r, c in zip(rs, cls) if c == "absent"]}
    return out


# ----------------------------------------------------------------------------- Su-srota

class Susrota:
    def __init__(self):
        import torch
        import ctc_only_generic as G
        from load_susrota_ctc import ctc_logprobs_full_vocab
        self.torch, self.G, self._lp = torch, G, ctc_logprobs_full_vocab
        self.model, self.info = G.load_ctc_only(C.SUSROTA_NEMO)
        self.cols = G.sa_columns(self.info)
        self.tk = self.model.tokenizer.tokenizers_dict["sa"]

    def logprobs(self, x: np.ndarray, sr: int) -> np.ndarray:
        import librosa
        if sr != 16000:
            x = librosa.resample(x, orig_sr=sr, target_sr=16000)
        return self._lp(self.model, x.astype(np.float32))

    def greedy(self, lp: np.ndarray) -> str:
        return self.G.greedy_decode(self.model, self.info, lp)

    def by_segment(self, x: np.ndarray, sr: int, segs: list[tuple[float, float]]) -> tuple[str, np.ndarray]:
        """Greedy transcript (stretches joined by a space) and the concatenated log-probabilities."""
        lps = [self.logprobs(x[int(a * sr): int(b * sr)], sr) for a, b in segs]
        return " ".join(h for h in (self.greedy(lp) for lp in lps) if h), np.concatenate(lps, axis=0)

    def sliced(self, lp: np.ndarray):
        s = self.torch.from_numpy(lp[:, self.cols].astype(np.float32))
        return self.torch.log_softmax(s, dim=1)

    def loglik(self, sl, text: str) -> float:
        ids = [i + 1 for i in self.tk.text_to_ids(text)]
        F = self.torch.nn.functional
        tg = self.torch.tensor([ids], dtype=self.torch.long)
        if tg.shape[1] > sl.shape[0]:
            return float("-inf")
        loss = F.ctc_loss(sl.unsqueeze(1), tg, self.torch.tensor([sl.shape[0]]), self.torch.tensor([tg.shape[1]]),
                          blank=0, reduction="sum", zero_infinity=True)
        return -float(loss)


def expected_text(sl: dict, virama_at: int | None = None) -> str:
    """The sloka's letters without dandas (app spacing kept); optionally with a virama written on ONE akshara
    (= that inherent a spelled as deleted)."""
    return " ".join(C.mark_aksharas(sl, {} if virama_at is None else {virama_at: C.VIRAMA}))


def susrota_site_test(sus: Susrota, lp: np.ndarray, sl: dict) -> dict:
    s = sus.sliced(lp)
    ll0 = sus.loglik(s, expected_text(sl))
    out = {}
    for a in sl["aks"]:
        if a["site"] and a["mark"] == "" and a["coda"] == "":
            ll1 = sus.loglik(s, expected_text(sl, virama_at=a["idx"]))
            out[a["idx"]] = round(ll0 - ll1, 3)   # > 0: the spelling WITH the a fits better than the virama spelling
    return {"llBase": round(ll0, 2), "dLLvirama": out}


# ----------------------------------------------------------------------------- F0 and tune-likeness

def f0_track(path_or_array, sr: int | None = None) -> tuple[np.ndarray, np.ndarray, dict]:
    """Praat autocorrelation pitch, two passes (the second with floor/ceiling set from the first pass quartiles)."""
    import parselmouth
    snd = parselmouth.Sound(path_or_array) if isinstance(path_or_array, str) else parselmouth.Sound(path_or_array.astype(np.float64), sampling_frequency=sr)
    p1 = snd.to_pitch_ac(time_step=HOP_S, pitch_floor=60.0, pitch_ceiling=600.0)
    f = p1.selected_array["frequency"]
    v = f[f > 0]
    if v.size < 10:
        return p1.xs(), f, {"floorHz": 60.0, "ceilingHz": 600.0}
    q25, q75 = np.percentile(v, [25, 75])
    floor, ceil = max(50.0, 0.65 * q25), min(700.0, 2.0 * q75)
    p2 = snd.to_pitch_ac(time_step=HOP_S, pitch_floor=float(floor), pitch_ceiling=float(ceil))
    return p2.xs(), p2.selected_array["frequency"], {"floorHz": round(float(floor), 1), "ceilingHz": round(float(ceil), 1)}


def best_levels(cents: np.ndarray, k: int, half_width: float = 50.0) -> tuple[float, list[float]]:
    """Exact: the K non-overlapping windows of +-half_width cents that hold the most frames.
    Returns (share of frames covered, window centres in cents)."""
    c = np.sort(np.asarray(cents, dtype=np.float64))
    n = c.size
    if n == 0:
        return 0.0, []
    w = 2 * half_width
    nxt = np.searchsorted(c, c + w, side="right")          # window starting at point i covers i .. nxt[i]-1
    best = np.zeros((k + 1, n + 1), dtype=np.int64)
    take = np.zeros((k + 1, n + 1), dtype=bool)
    for kk in range(1, k + 1):
        for i in range(n - 1, -1, -1):
            skip = best[kk][i + 1]
            use = (nxt[i] - i) + best[kk - 1][nxt[i]]
            if use > skip:
                best[kk][i], take[kk][i] = use, True
            else:
                best[kk][i] = skip
    centres, i, kk = [], 0, k
    while i < n and kk > 0:
        if take[kk][i]:
            centres.append(float(c[i] + half_width))
            i, kk = int(nxt[i]), kk - 1
        else:
            i += 1
    return float(best[k][0] / n), centres


_NULL_CACHE: dict = {}


def single_hump_share(sd_cents: float, k: int) -> float:
    """What best_levels gives for a single bell-shaped (normal) distribution with this spread: the value a
    voice with NO preferred pitch levels and the same spread would score."""
    key = (round(sd_cents, 0), k)
    if key not in _NULL_CACHE:
        from scipy.stats import norm
        q = norm.ppf((np.arange(2000) + 0.5) / 2000) * max(1.0, key[0])
        _NULL_CACHE[key] = best_levels(q, k)[0]
    return _NULL_CACHE[key]


def steady_runs(cents: np.ndarray, voiced: np.ndarray, min_frames: int = 15, band: float = 100.0) -> tuple[float, list[int]]:
    """Share of voiced frames inside stretches >= min_frames long whose F0 stays inside a band of `band` cents
    (= within 50 cents of the stretch's centre). Greedy left-to-right segmentation of each voiced run."""
    n_voiced = int(voiced.sum())
    if n_voiced == 0:
        return 0.0, []
    lengths, i, n = [], 0, len(voiced)
    while i < n:
        if not voiced[i]:
            i += 1
            continue
        j = i
        while j < n and voiced[j]:
            j += 1
        s = i
        while s < j:
            lo = hi = cents[s]
            e = s + 1
            while e < j and max(hi, cents[e]) - min(lo, cents[e]) <= band:
                lo, hi = min(lo, cents[e]), max(hi, cents[e])
                e += 1
            if e - s >= min_frames:
                lengths.append(e - s)
            s = e
        i = j
    return float(sum(lengths) / n_voiced), lengths


def tune_metrics(times: np.ndarray, f0: np.ndarray) -> dict:
    voiced = f0 > 0
    v = f0[voiced]
    if v.size < 20:
        return {"voicedFrames": int(v.size)}
    med = float(np.median(v))
    cents_all = np.where(voiced, 1200 * np.log2(np.where(voiced, f0, med) / med), 0.0)
    c = cents_all[voiced]
    p5, p95 = np.percentile(c, [5, 95])
    sd = float(np.std(c))
    out = {"voicedFrames": int(v.size), "f0MedianHz": round(med, 1), "rangeSt_p5_p95": round(float(p95 - p5) / 100, 2),
           "sdSt": round(sd / 100, 2)}
    for k in (3, 5):
        share, centres = best_levels(c, k)
        null = single_hump_share(sd, k)
        out[f"levelShareK{k}"] = round(share, 3)
        out[f"levelNullK{k}"] = round(null, 3)
        out[f"levelExcessK{k}"] = round(share - null, 3)
        out[f"levelsK{k}Cents"] = [round(x) for x in centres]
    st, lengths = steady_runs(cents_all, voiced)
    out["steadyShare150ms"] = round(st, 3)
    out["steadyRuns"] = len(lengths)
    # frame-to-frame movement inside voiced runs
    d = np.abs(np.diff(cents_all))[voiced[1:] & voiced[:-1]]
    out["medianAbsSlopeStPerS"] = round(float(np.median(d)) / 100 / HOP_S, 2) if d.size else None
    return out
