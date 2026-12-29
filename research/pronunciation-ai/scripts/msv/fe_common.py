"""
Shared helpers for the MSV (Vishnu Sahasranamam study) ACOUSTIC FRONT END stage.

Stage owner: "acoustic front end" agent of the 2026-12-12 multi-agent study.
All heavy outputs go OUTSIDE the repo, under MSV_ROOT/asr. Nothing here writes into the repo.

What lives here
  * paths / constants used by every fe_*.py script,
  * load_model(device): the Su-srota CTC-only model via scripts/mac/ctc_only_generic.py
    (imported, not modified; the Su-srota weights have NO licence -> local analysis only),
  * sa_logprobs(...): one forward pass on one audio window -> log-probabilities restricted to
    [blank] + the Sanskrit BPE slice and re-normalised (log_softmax over those 257 columns),
    plus the probability mass that the FULL 5633-way softmax put on those 257 columns
    (a diagnostic of how much the model "believes" the audio is Sanskrit-script speech),
  * greedy / akshara helpers that work on a [T, 257] matrix.

Local column convention used in EVERY file this stage writes:
    column 0        = CTC blank
    column 1..256   = Sanskrit sub-tokenizer piece ids 0..255  (column = piece_id + 1)

Run nothing from here directly; import it.
"""
from __future__ import annotations

import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)               # research/pronunciation-ai/scripts
sys.path.insert(0, os.path.join(SCRIPTS, "mac"))
sys.path.insert(0, SCRIPTS)

ML_ROOT = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
MSV_ROOT = os.path.join(ML_ROOT, "msv")
ASR_DIR = os.path.join(MSV_ROOT, "asr")
WAV_16K = os.path.join(MSV_ROOT, "audio", "msv_16k_mono.wav")
WAV_48K = os.path.join(MSV_ROOT, "audio", "msv_48k_mono.wav")
NEMO_PATH = os.path.join(ML_ROOT, "models", "susrota", "sushrota_sanskrit_asr_v13b.nemo")
SR = 16_000


def load_model(device: str = "cpu"):
    """Return (model, info, sa_sub_tokenizer). Model is in eval mode on `device`."""
    import ctc_only_generic as G  # noqa: E402  (project loader, imported unchanged)

    model, info = G.load_ctc_only(NEMO_PATH)
    model = model.to(device).eval()
    sub = model.tokenizer.tokenizers_dict["sa"] if info["tokenizer_kind"] == "aggregate" else model.tokenizer.tokenizer
    info["sa_columns"] = G.sa_columns(info)
    return model, info, sub


def load_sa_sentencepiece():
    """The Sanskrit SentencePiece model of the checkpoint, loaded WITHOUT NeMo/torch (fast).
    piece id k  <->  local emission column k + 1  (column 0 is the CTC blank).
    Use  cols = [i + 1 for i in sp.encode(text)]  to turn a reference text into CTC targets."""
    import sentencepiece as spm
    import yaml

    stem = os.path.splitext(os.path.basename(NEMO_PATH))[0]
    ex = os.path.join(os.path.dirname(NEMO_PATH), f"_{stem}_extracted")
    cfg = yaml.safe_load(open(os.path.join(ex, "model_config.yaml"), encoding="utf-8"))
    ref = cfg["tokenizer"]["langs"]["sa"]["model_path"]
    sp = spm.SentencePieceProcessor()
    sp.load(os.path.join(ex, ref.split("nemo:", 1)[-1]))
    return sp


def text_to_cols(sp, text: str) -> list[int]:
    """Reference text -> list of local emission columns (CTC targets; blank is 0 and never appears here)."""
    return [int(i) + 1 for i in sp.encode(text)]


def vocab_pieces(sub, info) -> list[str]:
    """Local column -> piece string. Column 0 is '<blank>'."""
    return ["<blank>"] + [sub.ids_to_tokens([i])[0] for i in range(info["sa_width"])]


def sa_logprobs(model, info, audio: np.ndarray, device: str = "cpu"):
    """One forward pass.

    Returns (lp257 float32 [T, 257], sa_mass float32 [T], T = valid encoded length, raw tensor length)
      lp257   : log_softmax over [blank]+Sanskrit columns only (local column convention above)
      sa_mass : sum of FULL-vocab probabilities on those 257 columns, per frame (0..1)
    """
    import torch

    sig = torch.from_numpy(np.ascontiguousarray(audio, dtype=np.float32)).unsqueeze(0).to(device)
    sig_len = torch.tensor([audio.shape[0]], device=device)
    cols = torch.tensor(info["sa_columns"], device=device)
    with torch.no_grad():
        log_probs, enc_len, _ = model.forward(input_signal=sig, input_signal_length=sig_len)
        full = log_probs[0].float()                      # [T, 5633] log-probs (already log_softmax)
        sl = full.index_select(-1, cols)                 # [T, 257]
        lse = torch.logsumexp(sl, dim=-1, keepdim=True)  # log of mass on the slice
        lp257 = sl - lse
    n = int(enc_len[0])
    # NeMo returns a tensor that can be 1 frame longer than the VALID encoded length (the STFT is
    # centre-padded, so there is one extra, length-masked feature frame). Only the first enc_len
    # frames are valid output; the tail is dropped here. raw_T is returned for the record.
    raw_t = int(lp257.shape[0])
    return (lp257[:n].cpu().numpy().astype(np.float32), np.exp(lse[:n, 0].cpu().numpy()).astype(np.float32), n, raw_t)


def greedy_ids(lp257: np.ndarray) -> np.ndarray:
    return lp257.argmax(axis=1).astype(np.int32)


def collapse(ids: np.ndarray) -> list[tuple[int, int, int]]:
    """CTC collapse of a frame-level argmax path -> [(local_col, start_frame, end_frame_exclusive)]
    for every non-blank run (a repeated id separated by blank yields two entries)."""
    out: list[tuple[int, int, int]] = []
    T = len(ids)
    t = 0
    while t < T:
        c = int(ids[t])
        s = t
        while t < T and int(ids[t]) == c:
            t += 1
        if c != 0:
            out.append((c, s, t))
    return out


def pieces_to_text(pieces: list[str]) -> str:
    return "".join(pieces).replace("▁", " ").strip()


def decode_text(lp257: np.ndarray, vocab: list[str]) -> str:
    return pieces_to_text([vocab[c] for c, _, _ in collapse(greedy_ids(lp257))])


def char_times_from_tokens(tokens: list[dict]) -> tuple[str, list[int]]:
    """Concatenate token pieces to one string and remember, for every character,
    the index of the token it came from. The SentencePiece word marker U+2581 is turned into a space."""
    chars: list[str] = []
    owner: list[int] = []
    for i, tk in enumerate(tokens):
        for ch in tk["piece"].replace("▁", " "):
            chars.append(ch)
            owner.append(i)
    return "".join(chars), owner


# ----------------------------------------------------------------------------------------------
# token / akshara streams
# ----------------------------------------------------------------------------------------------

def tokens_from_lp(lp257: np.ndarray, vocab: list[str], frame_offset: int = 0) -> list[dict]:
    """Greedy CTC collapse with timing. One dict per non-blank run:
    {col, piece, startFrame, endFrame (exclusive), peakFrame, maxPosterior, meanPosterior}."""
    ids = greedy_ids(lp257)
    out = []
    for c, s, e in collapse(ids):
        post = np.exp(lp257[s:e, c].astype(np.float64))
        k = int(post.argmax())
        out.append({"col": c, "piece": vocab[c], "startFrame": s + frame_offset, "endFrame": e + frame_offset,
                    "peakFrame": s + k + frame_offset, "maxPosterior": float(post[k]), "meanPosterior": float(post.mean())})
    return out


def aksharas_from_tokens(tokens: list[dict]) -> tuple[list[dict], dict]:
    """Word-aware orthographic akshara segmentation of the greedy token stream.

    The decoded text is split at the SentencePiece word marker; inside each decoded word the
    akshara regex of scripts/common_text.py is applied (so a word-final halanta consonant stays
    with the akshara it closes). Characters that common_text drops for scoring (digits, om,
    avagraha, Vedic accent marks) are kept out of the akshara text and counted in the stats.
    Characters the regex cannot place (e.g. a vowel sign with no consonant) are emitted as
    entries with irregular=True, so nothing the model emitted is silently lost.

    Each akshara: {akshara, wordIndex, wordStart, tokenIdx:[first,last], startFrame, endFrame,
                   peakFrame (of its first token), minTokenMaxPosterior, sharesTokenWithNeighbour, irregular}
    """
    import common_text as CT  # project text utilities (imported unchanged)

    text, owner = char_times_from_tokens(tokens)
    out: list[dict] = []
    stats = {"dropped_chars": 0, "irregular_units": 0, "words": 0}
    n = len(text)
    i = 0
    word_index = -1
    while i < n:
        if text[i].isspace():
            i += 1
            continue
        j = i
        while j < n and not text[j].isspace():
            j += 1
        # word = text[i:j]
        chars, own = [], []
        for k in range(i, j):
            if CT._DROP_CHARS.match(text[k]):
                stats["dropped_chars"] += 1
            else:
                chars.append(text[k])
                own.append(owner[k])
        i = j
        if not chars:
            continue
        word_index += 1
        stats["words"] += 1
        w = "".join(chars)
        pos = 0
        first_in_word = True

        def emit(a: int, b: int, irregular: bool) -> None:
            nonlocal first_in_word
            t0, t1 = own[a], own[b - 1]
            out.append({
                "akshara": w[a:b], "wordIndex": word_index, "wordStart": first_in_word,
                "tokenIdx": [t0, t1], "startFrame": tokens[t0]["startFrame"], "endFrame": tokens[t1]["endFrame"],
                "peakFrame": tokens[t0]["peakFrame"],
                "minTokenMaxPosterior": float(min(tokens[t]["maxPosterior"] for t in range(t0, t1 + 1))),
                "sharesTokenWithNeighbour": False, "irregular": irregular,
            })
            first_in_word = False

        for m in CT._AKSHARA_RE.finditer(w):
            if not m.group(0):
                continue
            if m.start() > pos:
                emit(pos, m.start(), True)
                stats["irregular_units"] += 1
            emit(m.start(), m.end(), False)
            pos = m.end()
        if pos < len(w):
            emit(pos, len(w), True)
            stats["irregular_units"] += 1
    for a, b in zip(out, out[1:]):
        if a["tokenIdx"][1] == b["tokenIdx"][0]:
            a["sharesTokenWithNeighbour"] = True
            b["sharesTokenWithNeighbour"] = True
    return out, stats


def akshara_list(text: str) -> list[str]:
    """Space-insensitive akshara list (common_text.segment_aksharas) -- used for agreement metrics."""
    import common_text as CT

    return CT.segment_aksharas(text)


def norm_edit(a: list, b: list) -> float:
    """Levenshtein distance / max(len) between two sequences (0 = identical)."""
    from rapidfuzz.distance import Levenshtein

    if not a and not b:
        return 0.0
    return Levenshtein.distance(a, b) / max(len(a), len(b))


def choose_cut(lp_i: np.ndarray, lp_next: np.ndarray, search: int = 12, guard: int = 2) -> int:
    """Pick the cut inside an overlap. lp_i / lp_next are the two windows' log-probs over the SAME
    overlap frames. Start from the midpoint and move outwards (at most `search` frames, 0.48 s)
    to the nearest position c where BOTH windows' greedy argmax is blank on [c-guard, c+guard).
    Cutting inside a stretch that both windows call blank cannot split, drop or duplicate a
    greedy token whose spike lands 1-2 frames apart in the two windows. Falls back to the midpoint."""
    n = lp_i.shape[0]
    mid = n // 2
    both = (lp_i.argmax(1) == 0) & (lp_next.argmax(1) == 0)
    for d in range(0, search + 1):
        for c in (mid - d, mid + d):
            if guard <= c <= n - guard and both[c - guard: c + guard].all():
                return c
    return mid


def stitch_windows(windows: list[tuple[int, np.ndarray]], extra: list[np.ndarray] | None = None,
                   safe_seam: bool = True, info: dict | None = None):
    """Stitch overlapping windows into one matrix by keeping each window's CENTRAL region.

    windows: [(start_frame, lp[T_i, V])] sorted by start_frame, each overlapping the next.
    For neighbours i, i+1 with overlap frames [a, b) (a = start of i+1, b = end of i) the cut c is
      safe_seam=False : the midpoint (a + b) // 2
      safe_seam=True  : the position nearest the midpoint (<= 12 frames away) where both windows
                        are greedy-blank for 2 frames on each side (choose_cut); midpoint if none.
    Frames < c come from window i, frames >= c from window i+1.
    Returns (first_frame, stitched, cuts, stitched_extra_or_None); cuts are absolute frame indices.
    If `info` is a dict it receives {"nSeams", "nMidpointFallback", "maxShiftFrames", "nShifted"}.
    """
    first = windows[0][0]
    pieces, epieces, cuts = [], [], []
    lo = first
    n_fallback = n_shift = max_shift = 0
    for i, (s, lp) in enumerate(windows):
        e = s + lp.shape[0]
        if i + 1 < len(windows):
            a = windows[i + 1][0]
            assert a <= e, "windows do not overlap / touch"
            mid = (a + e) // 2
            hi = mid
            if safe_seam and e - a >= 8:
                nxt = windows[i + 1][1]
                c = choose_cut(lp[a - s: e - s], nxt[: e - a])
                hi = a + c
                ok = bool(((lp[hi - 2 - s: hi + 2 - s].argmax(1) == 0) & (nxt[hi - 2 - a: hi + 2 - a].argmax(1) == 0)).all())
                n_fallback += int(not ok)
                n_shift += int(hi != mid)
                max_shift = max(max_shift, abs(hi - mid))
            hi = max(hi, lo)
        else:
            hi = e
        pieces.append(lp[lo - s: hi - s])
        if extra is not None:
            epieces.append(extra[i][lo - s: hi - s])
        if i + 1 < len(windows):
            cuts.append(hi)
        lo = hi
    st = np.concatenate(pieces, axis=0)
    if info is not None:
        info.update(nSeams=len(cuts), nMidpointFallback=n_fallback, nShifted=n_shift, maxShiftFrames=int(max_shift))
    return first, st, cuts, (np.concatenate(epieces, axis=0) if extra is not None else None)
