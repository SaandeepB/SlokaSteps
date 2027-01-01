"""vg_pick_best.py -- choose, per sloka segment, the clearest of several candidate renders.

    python3 vg_pick_best.py --out picked/render_log.json \
        --cand <render_log.json> [--cand ...] --measure <measure.json> [--measure ...] \
        [--remap asato-ma#4=sarve-bhavantu#5] [--only shivashtakam,...]

Candidates are compared on the Sanskrit-ASR akshara error rate from vg_measure.py (an automatic
check of whether the text came through, not a pronunciation score). Ties keep the earlier --cand
(list the owner's preferred pace first). --remap reuses a clip rendered for one sloka's line for an
identical line of another sloka (e.g. the shared "om shantih" line). The output is a render log in
vg_render.py's format, readable by vg_export_app.py; each chosen record notes where it came from.
"""
from __future__ import annotations

import argparse
import json
import os


def seg_key(r: dict) -> tuple[str, str]:
    return r["sloka"], ("full" if r.get("line_index") is None else f"#{r['line_index'] + 1}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--cand", action="append", required=True)
    ap.add_argument("--measure", action="append", required=True)
    ap.add_argument("--remap", action="append", default=[], help="<sloka>#<n>=<sloka>#<n>")
    ap.add_argument("--only", default="")
    ap.add_argument("--force", action="append", default=[],
                    help="<sloka>#<n>=<render_log.json>: take this segment from that log (after --remap)")
    a = ap.parse_args()

    aer = {}
    for path in a.measure:
        for m in json.load(open(path, encoding="utf-8"))["results"]:
            aer[m["file"]] = m["asr"]["vs_app_text"]["akshara_error_rate"]
    remap = dict(x.split("=", 1) for x in a.remap)
    only = set(filter(None, a.only.split(",")))
    force = dict(x.split("=", 1) for x in a.force)
    best: dict[tuple[str, str], tuple[float, int, dict, str]] = {}
    settings = None
    for rank, path in enumerate(a.cand):
        log = json.load(open(path, encoding="utf-8"))
        settings = settings or log["settings"]
        for r in log["renders"]:
            sloka, seg = seg_key(r)
            src = f"{sloka}{seg}"
            if src in remap:
                sloka, n = remap[src].split("#")
                r = dict(r, sloka=sloka, line_index=int(n) - 1, remapped_from=src)
                seg = f"#{n}"
            if only and sloka not in only:
                continue
            if r["file"] not in aer:
                continue
            forced = force.get(f"{sloka}{seg}")
            if forced is not None and os.path.abspath(forced) != os.path.abspath(path):
                continue
            score = (-1.0 if forced else aer[r["file"]], rank)
            r = dict(r, picked_from=path, picked_aer=aer[r["file"]])
            if (sloka, seg) not in best or score < best[(sloka, seg)][:2]:
                best[(sloka, seg)] = (aer[r["file"]] if forced else score[0], -1 if forced else score[1], r, path)
    renders = [v[2] for _, v in sorted(best.items())]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump({"tag": os.path.basename(os.path.dirname(a.out)), "plan": "picked", "settings": settings,
               "renders": renders}, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for (sloka, seg), (score, rank, r, path) in sorted(best.items()):
        print(f"{sloka}{seg:4} AER={score:.2f} sps={r['sec_per_syll_used']:.3f} seed={r['seed']} "
              f"from {os.path.basename(os.path.dirname(path))}")


if __name__ == "__main__":
    main()
