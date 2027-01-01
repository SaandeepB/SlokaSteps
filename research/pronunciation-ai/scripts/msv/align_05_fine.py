"""
align_05_fine.py -- MSV study, ALIGNMENT stage, step 2: fine alignment with two independent aligners.

Input: MSV_ROOT/align/recited_plan.json (align_03_recited.py): the aksharas recited in every breath group.
Each breath group is aligned on its own frames (group start - 0.24 s ... group end + 0.24 s; the group
limits are the front end's acoustic pause boundaries), by

  aligner A  torchaudio.functional.forced_align on the saved Su-srota CTC emissions (40 ms frames),
             targets = the model's own SentencePiece pieces of the group's text (see align_plan.Susrota);
  aligner B  the same algorithm on the saved MMS_FA emissions (wav2vec2, 20 ms frames, roman characters
             spelled by align_roman with the measured profile). MMS_FA weights: CC-BY-NC 4.0, local
             research only.
  (2026-12-21: each record also carries mmsChars = [[roman char, role, startS]] of aligner B, so that later
  stages can regroup the written aksharas into phonetic syllables.)
  B'         aligner B again on a second emission matrix computed with the window grid shifted by 5 s
             (align_02 --offset-s 5): a self-consistency check of B, not a third aligner.

What a boundary means here. Both models are CTC models: each target is emitted on one or a few frames
(a spike) near the START of its sound and the frames up to the next target are blank. A target's start
frame is therefore used as the ONSET time of its sound, and every sound is taken to last until the next
onset. No acoustic boundary detection is involved. Consequences, all carried into the output:
  * akshara start  = onset of its first written sound (for 'त्स' in '...त् स...' that is the t that closes
    the previous syllable in speech: the reference's aksharas are orthographic);
  * akshara end    = start of the next akshara; for the last akshara of a breath group the acoustic end of
    the voice (the following pause's extStartS from the front end);
  * aligner A only: a SentencePiece piece can begin inside one akshara and end inside the next ('ान' =
    vowel sign of one akshara + consonant of the next), so the second akshara would have no start of its
    own. Such pieces are cut at the akshara boundary and the parts aligned as separate targets
    (align_plan._stretch_targets). The model itself emitted the merged piece, so the parts are
    sub-threshold outputs: an akshara whose first target is such a part has ctcStartKind = "split"
    (measured: less accurate than "own" starts, see the QA script), otherwise "own".
    An akshara spread over several pieces starts at its first piece.
  * aligner B has one target per roman character, so every akshara has its own start, and inside the
    akshara: onset consonants = [mmsStartS, mmsVowelStartS), vowel nucleus = [mmsVowelStartS,
    mmsNucleusEndS) where the nucleus ends at the onset of the next written sound (this akshara's coda /
    anusvara / line-final visarga character, or the next akshara's first character). A visarga inside a
    line has no character in the MMS spelling, so it stays inside the nucleus span.

Usage:  python -I align_05_fine.py
Output: MSV_ROOT/align/fine.json   {meta, aksharas: [one record per recited akshara]}
"""
from __future__ import annotations

import json
import os
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402
import align_plan as AP  # noqa: E402


def main() -> None:
    plan = json.load(open(os.path.join(AC.ALIGN_DIR, "recited_plan.json"), encoding="utf-8"))
    pauses = {p["i"]: p for p in AC.load_pauses()}
    S, M, M2 = AP.Susrota(), AP.Mms(), AP.Mms("_shift5")
    out = []
    n_groups = 0
    for G in plan["groups"]:
        la = [dict(a, lineKey=a["inst"]) for a in G["aksharas"]]
        if not la:
            continue
        n_groups += 1
        t0, t1 = G["startS"] - AP.WINDOW_MARGIN_S, G["endS"] + AP.WINDOW_MARGIN_S
        pa = pauses.get(G["pauseAfter"])
        voice_end = pa["evidence"]["extStartS"] if pa else G["endS"]
        rc = AP.ctc_align(S, la, t0, t1, split=True)
        rm = AP.mms_align(M, la, t0, t1)
        rm2 = AP.mms_align(M2, la, t0, t1)
        K = len(la)
        # per-character MMS onsets (for regrouping into phonetic syllables downstream): [char, role, startS] per akshara
        m_chars = [[] for _ in range(K)]
        for (ch, k, role), (a, _b, _p) in zip(rm["chars"], rm["spans"]):
            m_chars[k].append([ch, role, round(a * M.stride, 3)])
        # ---- aligner A
        c_start = [None] * K
        c_kind = ["none"] * K
        c_post = [[] for _ in range(K)]
        c_top = [[] for _ in range(K)]
        c_pieces = [[] for _ in range(K)]
        for (a, b, p), cov, top, piece, spl in zip(rc["spans"], rc["cover"], rc["top"], rc["pieces"], rc["split"]):
            for n, k in enumerate(cov):
                c_post[k].append(p)
                c_top[k].append(top)
                c_pieces[k].append(piece)
                if c_kind[k] == "none":
                    if n == 0:
                        c_kind[k], c_start[k] = ("split" if spl else "own"), a * S.stride
                    else:
                        c_kind[k] = "shared"
        # ---- aligner B (and B')
        def mms_fields(res):
            st = [None] * K
            vs = [None] * K
            ne = [None] * K
            post = [[] for _ in range(K)]
            top = [[] for _ in range(K)]
            rom = [""] * K
            chars, spans = res["chars"], res["spans"]
            for i, ((ch, k, role), (a, _b, p)) in enumerate(zip(chars, spans)):
                t = a * M.stride
                rom[k] += ch
                post[k].append(p)
                top[k].append(res["top"][i])
                if st[k] is None:
                    st[k] = t
                if role == "vowel" and vs[k] is None:
                    vs[k] = t
                if role != "vowel" and vs[k] is not None and ne[k] is None:
                    ne[k] = t                                   # first non-vowel character after the vowel, same akshara
            for k in range(K):
                if ne[k] is None:
                    nxt = next((st[j] for j in range(k + 1, K) if st[j] is not None), None)
                    ne[k] = nxt if nxt is not None else voice_end
            return st, vs, ne, post, top, rom
        m_st, m_vs, m_ne, m_post, m_top, m_rom = mms_fields(rm)
        m2_st = mms_fields(rm2)[0]
        for k, a in enumerate(la):
            nxt_c = c_start[k + 1] if k + 1 < K else voice_end
            nxt_m = m_st[k + 1] if k + 1 < K else voice_end
            nxt_m2 = m2_st[k + 1] if k + 1 < K else voice_end
            out.append({
                "ri": a["ri"], "g": G["g"], "posInGroup": k, "isGroupFirst": k == 0, "isGroupLast": k == K - 1,
                "groupStartS": G["startS"], "groupEndS": G["endS"], "voiceEndS": round(voice_end, 3),
                "ctcStartS": None if c_start[k] is None else round(c_start[k], 3), "ctcStartKind": c_kind[k],
                "ctcEndS": None if nxt_c is None else round(nxt_c, 3), "ctcEndKind": "pause" if k == K - 1 else c_kind[k + 1],
                "ctcPosterior": round(float(min(c_post[k])), 4) if c_post[k] else None,
                "ctcTopNonBlank": bool(all(c_top[k])) if c_top[k] else None, "ctcPieces": c_pieces[k],
                "mmsStartS": round(m_st[k], 3), "mmsEndS": round(nxt_m, 3), "mmsEndKind": "pause" if k == K - 1 else "next",
                "mmsVowelStartS": None if m_vs[k] is None else round(m_vs[k], 3), "mmsNucleusEndS": round(m_ne[k], 3),
                "mmsPosterior": round(float(min(m_post[k])), 4), "mmsMeanPosterior": round(float(np.mean(m_post[k])), 4),
                "mmsTopNonBlankShare": round(float(np.mean(m_top[k])), 3), "roman": m_rom[k],
                "mmsChars": m_chars[k], "mmsAltStartS": round(m2_st[k], 3), "mmsAltEndS": round(nxt_m2, 3),
                "susrotaOm": rc["om"] if AC.OM in a["text"] else None, "mmsOm": rm["om"] if AC.OM in a["text"] else None,
            })
    kinds = {}
    for r in out:
        kinds[r["ctcStartKind"]] = kinds.get(r["ctcStartKind"], 0) + 1
    meta = {"generatedBy": "research/pronunciation-ai/scripts/msv/align_05_fine.py", "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "breathGroupsAligned": n_groups, "aksharas": len(out), "ctcStartKinds": kinds, "windowMarginS": AP.WINDOW_MARGIN_S,
            "ctcFrameS": AC.CTC_STRIDE_S, "mmsFrameS": AC.MMS_STRIDE_S, "mmsProfile": M.prof,
            "susrotaTwinColumns": S.n_twins,
            "licences": {"susrota": "no licence: local analysis only, never shipped", "mmsFa": "CC-BY-NC 4.0: local research only"}}
    AC.dump({"meta": meta, "aksharas": out}, os.path.join(AC.ALIGN_DIR, "fine.json"), indent=None)
    print(json.dumps({k: v for k, v in meta.items() if k != "mmsProfile"}, ensure_ascii=False, indent=1))
    for kind in ("own", "split"):
        own = [r for r in out if r["ctcStartKind"] == kind]
        d = np.array([r["ctcStartS"] - r["mmsStartS"] for r in own]) * 1000
        print(f"A - B start, {len(own)} aksharas with ctcStartKind={kind}: median {np.median(d):+.1f} ms, mean {d.mean():+.1f}, "
              f"|d| median {np.median(np.abs(d)):.1f}, p90 {np.percentile(np.abs(d), 90):.1f}, p95 {np.percentile(np.abs(d), 95):.1f}")
    d2 = np.array([r["mmsAltStartS"] - r["mmsStartS"] for r in out]) * 1000
    print(f"B' - B start, {len(out)} aksharas: identical {float((d2 == 0).mean()):.3f}, |d| median {np.median(np.abs(d2)):.1f}, p90 {np.percentile(np.abs(d2), 90):.1f}, p95 {np.percentile(np.abs(d2), 95):.1f}, p99 {np.percentile(np.abs(d2), 99):.1f}")


if __name__ == "__main__":
    main()
