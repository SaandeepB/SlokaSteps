"""
fe_08_align_selftest.py -- hand-off check for the alignment stage: can the saved files be used
for CTC forced alignment on an arbitrary span, exactly as documented?

It does NOT use a reference text. As the target it uses the model's OWN greedy text for a few
breath groups, re-tokenised with the Sanskrit SentencePiece model (fe_common.load_sa_sentencepiece),
and runs torchaudio.functional.forced_align on the corresponding slice of the stitched emission
matrix. If file formats, column convention and tokenizer mapping are right, then
  * the SentencePiece pieces equal the columns stored in msv_vocab.json,
  * re-tokenising the greedy text gives back the greedy token sequence (or a sequence that the
    aligner can still place), and
  * each aligned token's span contains / touches the greedy token's peak frame.

Prints the numbers; writes MSV_ROOT/asr/align_selftest.json.
Usage:  python fe_08_align_selftest.py
"""
from __future__ import annotations

import json
import os

import numpy as np

import fe_common as C


def main() -> None:
    import torch
    import torchaudio.functional as AF

    A = C.ASR_DIR
    lp = np.load(os.path.join(A, "msv_emissions_lp257.f16.npy"))
    vocab = json.load(open(os.path.join(A, "msv_vocab.json"), encoding="utf-8"))["columns"]
    toks = json.load(open(os.path.join(A, "msv_token_stream.json"), encoding="utf-8"))["tokens"]
    meta = json.load(open(os.path.join(A, "msv_emissions_meta.json"), encoding="utf-8"))
    P = json.load(open(os.path.join(A, "msv_pauses.json"), encoding="utf-8"))
    ds = meta["frameStrideS"]

    sp = C.load_sa_sentencepiece()
    pieces = ["<blank>"] + [sp.id_to_piece(i) for i in range(sp.get_piece_size())]
    out = {"sentencePieceVocabSize": sp.get_piece_size(), "piecesEqualVocabJson": pieces == vocab}

    major = [p for p in P["pauses"] if p["class"] in ("breath", "long")]
    mids = [0.5 * (p["startS"] + p["endS"]) for p in major]
    n_groups = n_same_tok = n_tok = n_peak_in_span = 0
    worst = 0
    for k in range(5, min(len(mids) - 1, 205), 5):          # 40 breath groups spread over the file
        t0, t1 = mids[k], mids[k + 1]
        seg = [t for t in toks if t0 <= t["peakS"] < t1]
        if len(seg) < 4:
            continue
        text = C.pieces_to_text([t["piece"] for t in seg])
        cols = C.text_to_cols(sp, text)
        f0, f1 = int(round(t0 / ds)), int(round(t1 / ds))
        em = torch.from_numpy(lp[f0:f1].astype(np.float32)).unsqueeze(0)        # [1, T, 257] log-probs
        tg = torch.tensor([cols], dtype=torch.int32)                            # [1, L] columns, no blanks
        path, scores = AF.forced_align(em, tg, blank=0)
        spans = AF.merge_tokens(path[0], scores[0].exp(), blank=0)
        n_groups += 1
        greedy_cols = [t["col"] for t in seg]
        same = greedy_cols == cols
        n_same_tok += same
        if same:
            for sp_, t in zip(spans, seg):
                n_tok += 1
                pk = t["peakFrame"] - f0
                ok = sp_.start <= pk < sp_.end
                n_peak_in_span += ok
                worst = max(worst, 0 if ok else min(abs(pk - sp_.start), abs(pk - (sp_.end - 1))))
    out.update({"groupsTested": n_groups, "groupsWhereRetokenisedTextEqualsGreedyTokens": int(n_same_tok),
                "tokensCompared": n_tok, "greedyPeakInsideAlignedSpan": n_peak_in_span,
                "worstDistanceFramesWhenOutside": int(worst),
                "note": "forced_align input: emissions float32 [1,T,257] (log-probs, column 0 = blank), targets int [1,L] = SentencePiece id + 1"})
    json.dump(out, open(os.path.join(A, "align_selftest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
