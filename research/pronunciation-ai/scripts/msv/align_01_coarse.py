"""
align_01_coarse.py -- MSV study, ALIGNMENT stage, step 1: coarse reconciliation by dynamic programming.

Aligns a decoded symbol stream to the reference symbol sequence with a sequence alignment that
  * consumes the decoded stream strictly in time order,
  * lets the reference position JUMP from any line boundary to any other line boundary for a fixed
    price (so whole sections that are not recited cost one jump, not thousands of deletions, and a
    line that is recited again costs one backward jump),
  * leaves decoded material that fits no reference text as insertions ("unreferenced").

Two independent decodes are reconciled the same way:
  --stream susrota : the Su-srota greedy akshara stream (front end), compared at akshara level with a
                     graded, spelling-neutral akshara distance (align_common.key_distance);
  --stream mms     : the greedy character decode of the MMS_FA emissions (align_02), compared at
                     romanised-character level with the reference romanised by align_roman.

Neither decode is a transcript; the result says which reference lines each model's output supports
and roughly when. The two results are merged by align_03_recited.py.

Usage:
    source /Users/bodas/SlokaSteps/ml/env.sh
    python -I align_01_coarse.py --stream susrota
    python -I align_01_coarse.py --stream mms

Output: MSV_ROOT/align/coarse_<stream>.json  and a printed listing (also saved as coarse_<stream>.txt).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402

INF = 1e18


def jump_dp(n_hyp: int, n_ref: int, cost_row, boundaries: np.ndarray, ins_cost: np.ndarray,
            del_cost: float, jump_cost: float):
    """Sequence alignment with free start/end at reference line boundaries and fixed-price jumps
    between line boundaries.

    State (i, j): i decoded symbols consumed, the next reference symbol is j. Moves:
      diag  (i-1, j-1) -> (i, j)   pair decoded i-1 with reference j-1, price cost_row(i-1)[j-1]
      up    (i-1, j)   -> (i, j)   decoded i-1 is unreferenced,        price ins_cost[i-1]
      left  (i, j-1)   -> (i, j)   reference j-1 was not decoded,      price del_cost
      jump  (i, b)     -> (i, b')  b, b' line boundaries,              price jump_cost
    Returns (total cost, path) with path = list of (hypIndex|None, refIndex|None, cost, 'jump' marker rows).
    """
    idx = np.arange(n_ref + 1, dtype=np.float64) * del_cost
    ops = np.zeros((n_hyp + 1, n_ref + 1), dtype=np.int8)   # 0 diag, 1 up, 2 left, 3 jump, 4 start
    jb = np.zeros(n_hyp + 1, dtype=np.int64)
    D = np.full(n_ref + 1, INF)
    D[boundaries] = 0.0
    op0 = np.full(n_ref + 1, 2, dtype=np.int8)
    op0[boundaries] = 4
    G = np.minimum.accumulate(D - idx) + idx
    D = G
    ops[0] = op0
    for i in range(1, n_hyp + 1):
        c = cost_row(i - 1)
        E = D + ins_cost[i - 1]
        op = np.ones(n_ref + 1, dtype=np.int8)
        diag = D[:-1] + c
        better = diag < E[1:]
        E[1:][better] = diag[better]
        op[1:][better] = 0
        F = np.minimum.accumulate(E - idx) + idx
        op[F < E - 1e-9] = 2
        fb = F[boundaries]
        k = int(np.argmin(fb))
        m = fb[k]
        imp = fb > m + jump_cost + 1e-9
        if imp.any():
            F[boundaries[imp]] = m + jump_cost
            op[boundaries[imp]] = 3
            jb[i] = boundaries[k]
            G = np.minimum.accumulate(F - idx) + idx
            op[G < F - 1e-9] = 2
            F = G
        D = F
        ops[i] = op
    fb = D[boundaries]
    j = int(boundaries[int(np.argmin(fb))])
    total = float(fb.min())
    i = n_hyp
    path = []
    while True:
        o = int(ops[i, j])
        if o == 0:
            path.append((i - 1, j - 1, "pair"))
            i -= 1
            j -= 1
        elif o == 1:
            path.append((i - 1, None, "ins"))
            i -= 1
        elif o == 2:
            path.append((None, j - 1, "del"))
            j -= 1
        elif o == 3:
            path.append((None, None, ("jump", int(jb[i]), j)))
            j = int(jb[i])
        else:
            break
    path.reverse()
    return total, path


def greedy_mms_chars():
    """Greedy CTC decode of the MMS_FA emissions: one entry per emitted character
    {c, ch, startFrame, startS, posterior}."""
    lp = np.load(os.path.join(AC.ALIGN_DIR, "mms_emissions_lp28.f16.npy")).astype(np.float32)
    meta = json.load(open(os.path.join(AC.ALIGN_DIR, "mms_emissions_meta.json"), encoding="utf-8"))
    labels = meta["labels"]
    g = lp.argmax(1)
    out = []
    prev = 0
    for j in range(len(g)):
        c = int(g[j])
        if c != prev and c != 0:
            out.append({"ch": labels[c], "startFrame": j, "startS": round(j * AC.MMS_STRIDE_S, 3), "posterior": float(np.exp(lp[j, c]))})
        prev = c
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stream", choices=["susrota", "mms"], required=True)
    ap.add_argument("--jump", type=float, default=3.0)
    ap.add_argument("--no-addenda", action="store_true")
    args = ap.parse_args()

    ref = AC.load_reference(with_addenda=not args.no_addenda)
    lines, aks = ref["lines"], ref["aks"]

    if args.stream == "susrota":
        groups, toks, hyp = AC.asr_aksharas()
        ref_syms = [a["key"] for a in aks]
        hyp_syms = [h["key"] for h in hyp]
        hyp_time = [h["startS"] for h in hyp]
        hyp_text = [h["text"] for h in hyp]
        ref_text = [a["text"] for a in aks]
        ref_owner = list(range(len(aks)))                    # reference symbol -> akshara index
        boundaries = np.array(sorted({ln["a0"] for ln in lines} | {ln["a1"] for ln in lines}), dtype=np.int64)
        ur = sorted(set(ref_syms))
        uh = sorted(set(hyp_syms))
        table = np.zeros((len(uh), len(ur)), dtype=np.float32)
        for a, ka in enumerate(uh):
            for b, kb in enumerate(ur):
                table[a, b] = AC.key_distance(ka, kb)
        table *= 1.3                                          # a complete mismatch (1.3) is still cheaper than ins + del (2.0)
        ri = np.array([ur.index(k) for k in ref_syms]) if len(ur) < 50 else None
        rmap = {k: n for n, k in enumerate(ur)}
        hmap = {k: n for n, k in enumerate(uh)}
        ri = np.array([rmap[k] for k in ref_syms], dtype=np.int64)
        hi = np.array([hmap[k] for k in hyp_syms], dtype=np.int64)
        ins_cost = np.array([0.3 if h["irregular"] and False else 1.0 for h in hyp])
        del_cost = 1.0
        unit = "akshara"
    else:
        import align_roman as AR
        chars = greedy_mms_chars()
        prof = AR.load_profile()
        ref_syms, ref_owner = [], []
        b = [0]
        for ln in lines:
            la = aks[ln["a0"]: ln["a1"]]
            rom = AR.romanise_line(la, prof)
            for (ch, ak, _role) in rom:
                ref_syms.append(ch)
                ref_owner.append(ln["a0"] + ak)
            b.append(len(ref_syms))
        boundaries = np.array(sorted(set(b)), dtype=np.int64)
        hyp_syms = [c["ch"] for c in chars]
        hyp_time = [c["startS"] for c in chars]
        hyp_text = hyp_syms
        ref_text = ref_syms
        alphabet = sorted(set(ref_syms) | set(hyp_syms))
        amap = {c: n for n, c in enumerate(alphabet)}
        vow = set("aeiou")
        table = np.ones((len(alphabet), len(alphabet)), dtype=np.float32) * 1.2
        for x in alphabet:
            for y in alphabet:
                if x == y:
                    table[amap[x], amap[y]] = 0.0
                elif x in vow and y in vow:
                    table[amap[x], amap[y]] = 0.7
        ri = np.array([amap[c] for c in ref_syms], dtype=np.int64)
        hi = np.array([amap[c] for c in hyp_syms], dtype=np.int64)
        ins_cost = np.ones(len(hyp_syms))
        del_cost = 1.0
        unit = "character"
        args.jump = args.jump * 2.5                           # characters are ~2.5 per akshara

    n_hyp, n_ref = len(hyp_syms), len(ref_syms)
    print(f"stream={args.stream} unit={unit} decoded={n_hyp} reference={n_ref} lineBoundaries={len(boundaries)} jump={args.jump}")
    total, path = jump_dp(n_hyp, n_ref, lambda i: table[hi[i]][ri], boundaries, ins_cost, del_cost, args.jump)
    print(f"total cost {total:.1f}")

    # ---- per line instance: walk the path, cut at jumps and at line changes
    line_of_sym = np.zeros(n_ref, dtype=np.int64)
    if args.stream == "susrota":
        for ln in lines:
            line_of_sym[ln["a0"]: ln["a1"]] = ln["idx"]
    else:
        for n, o in enumerate(ref_owner):
            line_of_sym[n] = aks[o]["lineIdx"]
    sym_start = {}
    sym_count = {}
    for n in range(n_ref):
        L = int(line_of_sym[n])
        sym_start.setdefault(L, n)
        sym_count[L] = sym_count.get(L, 0) + 1

    instances, jumps, ins_runs = [], [], []
    cur = None
    pend_ins = []
    last_time = 0.0

    def close():
        nonlocal cur
        if cur is not None:
            instances.append(cur)
        cur = None

    def flush_ins():
        nonlocal pend_ins
        if pend_ins:
            ins_runs.append({"startS": hyp_time[pend_ins[0]], "endS": hyp_time[pend_ins[-1]], "n": len(pend_ins),
                             "text": ("" if unit == "character" else " ").join(hyp_text[k] for k in pend_ins),
                             "afterLine": instances[-1]["lineId"] if instances else (cur["lineId"] if cur else None),
                             "insideLine": cur["lineId"] if cur else None})
        pend_ins = []

    pairs = []
    for (h, r, kind) in path:
        if isinstance(kind, tuple):
            close()
            flush_ins()
            a, b = kind[1], kind[2]
            la = int(line_of_sym[a - 1]) if a > 0 else -1
            lb = int(line_of_sym[b]) if b < n_ref else len(lines)
            jumps.append({"atS": last_time, "afterLine": lines[la]["id"] if la >= 0 else None,
                          "toLine": lines[lb]["id"] if lb < len(lines) else None,
                          "linesSkipped": lb - la - 1, "direction": "forward" if lb > la else "backward"})
            continue
        if r is not None:
            L = int(line_of_sym[r])
            if cur is None or cur["lineIdx"] != L or r != cur["_next"]:
                close()
                cur = {"lineIdx": L, "lineId": lines[L]["id"], "nRef": sym_count[L], "match": 0, "near": 0, "sub": 0, "del": 0, "ins": 0,
                       "firstS": None, "lastS": None, "hyp": [], "_next": r}
            cur["_next"] = r + 1
        if kind == "pair":
            flush_ins()
            c = float(table[hi[h], ri[r]])
            cur["match" if c == 0 else ("near" if c <= 0.66 else "sub")] += 1
            cur["hyp"].append(h)
            if c <= 0.66:
                cur["firstS"] = hyp_time[h] if cur["firstS"] is None else cur["firstS"]
                cur["lastS"] = hyp_time[h]
            last_time = hyp_time[h]
            pairs.append((h, r, round(c, 3)))
        elif kind == "del":
            cur["del"] += 1
            pairs.append((None, r, None))
        else:
            if cur is not None and cur["_next"] < sym_start[cur["lineIdx"]] + cur["nRef"] and cur["_next"] > sym_start[cur["lineIdx"]]:
                cur["ins"] += 1
                cur["hyp"].append(h)
                pairs.append((h, None, None))
            else:
                pend_ins.append(h)
                pairs.append((h, None, None))
            last_time = hyp_time[h]
    close()
    flush_ins()
    for it in instances:
        it.pop("_next")
        hs = it.pop("hyp")
        it["hypRange"] = [hs[0], hs[-1] + 1] if hs else None
        it["decoded"] = (("" if unit == "character" else " ").join(hyp_text[k] for k in hs)) if hs else ""
        it["coverage"] = round((it["match"] + it["near"]) / max(it["nRef"], 1), 3)

    out_txt = []
    for it in instances:
        ln = lines[it["lineIdx"]]
        t0 = f"{it['firstS']:8.2f}" if it["firstS"] is not None else "       ?"
        t1 = f"{it['lastS']:8.2f}" if it["lastS"] is not None else "       ?"
        out_txt.append(f"{t0} {t1}  {it['lineId']:<16} n={it['nRef']:3d} m={it['match']:3d} near={it['near']:2d} sub={it['sub']:2d} del={it['del']:2d} ins={it['ins']:2d} cov={it['coverage']:.2f} | {ln['text']} | {it['decoded']}")
    out_txt.append("")
    out_txt.append("JUMPS")
    for j in jumps:
        out_txt.append(f"  at {j['atS']:8.2f}  after {j['afterLine']} -> {j['toLine']}  ({j['direction']}, {j['linesSkipped']} lines skipped)")
    out_txt.append("")
    out_txt.append("UNREFERENCED DECODED RUNS (insertions outside any line)")
    for r in ins_runs:
        out_txt.append(f"  {r['startS']:8.2f}-{r['endS']:8.2f} n={r['n']} after {r['afterLine']} | {r['text']}")
    open(os.path.join(AC.ALIGN_DIR, f"coarse_{args.stream}.txt"), "w", encoding="utf-8").write("\n".join(out_txt) + "\n")

    n_pair = sum(1 for p in pairs if p[0] is not None and p[1] is not None)
    summ = {"stream": args.stream, "unit": unit, "nDecoded": n_hyp, "nReference": n_ref, "totalCost": round(total, 2),
            "pairs": n_pair, "exact": sum(it["match"] for it in instances), "near": sum(it["near"] for it in instances),
            "sub": sum(it["sub"] for it in instances), "deletedInsideRecitedLines": sum(it["del"] for it in instances),
            "insertedInsideLines": sum(it["ins"] for it in instances), "insertedOutsideLines": sum(r["n"] for r in ins_runs),
            "lineInstances": len(instances), "distinctLines": len({it["lineId"] for it in instances}), "jumps": len(jumps),
            "params": {"jump": args.jump, "del": del_cost, "ins": 1.0}}
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    AC.dump({"summary": summ, "instances": instances, "jumps": jumps, "unreferencedRuns": ins_runs,
             "pairs": pairs, "refOwner": ref_owner if args.stream == "mms" else None,
             "hypTime": hyp_time}, os.path.join(AC.ALIGN_DIR, f"coarse_{args.stream}.json"), indent=None)
    print("\n".join(out_txt[-(len(jumps) + len(ins_runs) + 5):]))


if __name__ == "__main__":
    main()
