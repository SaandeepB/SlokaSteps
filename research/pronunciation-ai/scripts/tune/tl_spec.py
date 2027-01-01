"""
tl_spec.py -- tune specs for the tune layer: load, validate, and turn (spec + scansion) into per-akshara targets.

A tune spec is PLAIN DATA (JSON in specs/). It never refers to any recording. It says, for every akshara,
  * which note to sit on (cents above/below a tonic; 100 cents = 1 semitone), and
  * how long the akshara's slot is (in matras: laghu 1, guru 2 by default), plus pada-final lengthening
    and pauses after padas / half-verses.
Every shipped spec is a PROTOTYPE authored by this project. None is "the" way to chant a verse; a
qualified person must review any tune before it is used with children.

Spec format (specVersion 1)
  id, title, status, provenance {kind, basedOnRecording:false, ...}
  degrees      {"name": cents, ...}                       named notes, cents relative to the tonic
  notes
    source     "rule" | "template"                        which of the two below is used first
    rule
      body     degree name for every position not covered below
      pickup   {"when": "firstSyllableLaghu" | "always" | "never", "degree": name}   first akshara of a pada
      cadence  {"odd": {"<n from end>": degree, ...}, "even": {...}}   n = 1 is the pada-final akshara;
               "odd" = 1st, 3rd pada, "even" = 2nd, 4th pada. Works for any pada length >= the longest key.
    templates  {"<metre or metreClass or *>:<padaLen>:<odd|even|pada number 1..>": {"cents": [..padaLen values..],
                 "matras": [..optional padaLen values, replaces laghu/guru..]}}
               THE DOCUMENTED SLOT FOR A MEASURED PER-POSITION TEMPLATE. Lookup order for a pada:
               metre:len:padaNumber, metre:len:parity, metreClass:len:padaNumber, metreClass:len:parity,
               *:len:padaNumber, *:len:parity. A pada with no matching template falls back to the rule.
               tl_template_to_spec.py writes this block from a "position -> cents" table.
  timing
    matraSeconds           default tempo (the engine can override it)
    laghuMatras, guruMatras
    padaFinal  {"minMatras": m, "extraMatras": {"pada": a, "halfVerse": b, "verse": c}}
               the pada-final akshara is anceps: it gets at least minMatras, plus the extra for the
               kind of boundary it stands at.
    pauseMatras {"default": {"pada": p, "halfVerse": h, "verse": v}, "byPadaLength": {"11": {...}}}
  glideMs      length of the glide into a new note (it ends at the next vowel onset)
"""
from __future__ import annotations

import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_common as C  # noqa: E402

REQUIRED_STATUS_WORD = "PROTOTYPE"


def load_spec(name_or_path: str) -> dict:
    path = name_or_path if os.path.exists(name_or_path) else os.path.join(C.SPEC_DIR, name_or_path + ".json")
    spec = C.load_json(path)
    validate(spec, path)
    spec["_path"] = os.path.abspath(path)
    spec["_sha256"] = C.sha256_file(path)
    return spec


def validate(spec: dict, path: str = "") -> None:
    def need(cond, msg):
        if not cond:
            raise SystemExit(f"[spec] {path}: {msg}")

    need(spec.get("specVersion") == 1, "specVersion must be 1")
    need(REQUIRED_STATUS_WORD in spec.get("status", ""), "status must say the tune is a PROTOTYPE")
    need(spec.get("provenance", {}).get("basedOnRecording") is False,
         "provenance.basedOnRecording must be false (no tune may be taken from a human recording in this stage)")
    deg = spec.get("degrees", {})
    need(deg and all(isinstance(v, (int, float)) for v in deg.values()), "degrees must map names to cents")
    notes = spec.get("notes", {})
    need(notes.get("source") in ("rule", "template"), "notes.source must be 'rule' or 'template'")
    rule = notes.get("rule")
    need(rule is not None, "notes.rule is required (it is the fallback for padas without a template)")
    need(rule["body"] in deg, "rule.body must be a degree name")
    for par in ("odd", "even"):
        for n, d in rule.get("cadence", {}).get(par, {}).items():
            need(int(n) >= 1 and d in deg, f"cadence.{par}.{n} must be a degree name")
    pk = rule.get("pickup", {"when": "never"})
    need(pk.get("when") in ("firstSyllableLaghu", "always", "never"), "pickup.when is not recognised")
    for key, tpl in notes.get("templates", {}).items():
        parts = key.split(":")
        need(len(parts) == 3 and parts[1].isdigit(), f"template key '{key}' must be metre:padaLen:which")
        need(len(tpl.get("cents", [])) == int(parts[1]), f"template '{key}' needs exactly {parts[1]} cents values")
        if "matras" in tpl:
            need(len(tpl["matras"]) == int(parts[1]), f"template '{key}' matras must have {parts[1]} values")
    tm = spec.get("timing", {})
    for k in ("matraSeconds", "laghuMatras", "guruMatras"):
        need(isinstance(tm.get(k), (int, float)) and tm[k] > 0, f"timing.{k} must be a positive number")


def _template_for(spec: dict, metre: str, metre_class: str | None, pada_len: int, pada_no: int, parity: str):
    tpls = spec["notes"].get("templates") or {}
    for m in (metre, metre_class, "*"):
        if not m:
            continue
        for which in (str(pada_no), parity):
            key = f"{m}:{pada_len}:{which}"
            if key in tpls:
                return key, tpls[key]
    return None, None


def pada_notes(spec: dict, metre: str, metre_class: str | None, pada: list[dict]) -> tuple[list[float], list, str]:
    """Cents per akshara for ONE pada (+ optional matra override per akshara, + where the notes came from)."""
    n = len(pada)
    pada_no = pada[0]["padaIdx"] + 1
    parity = pada[0]["padaParity"]
    deg = spec["degrees"]
    if spec["notes"]["source"] == "template":
        key, tpl = _template_for(spec, metre, metre_class, n, pada_no, parity)
        if tpl is not None:
            return [float(c) for c in tpl["cents"]], list(tpl.get("matras", [None] * n)), "template:" + key
    rule = spec["notes"]["rule"]
    out = [float(deg[rule["body"]])] * n
    pk = rule.get("pickup", {"when": "never"})
    if pk["when"] == "always" or (pk["when"] == "firstSyllableLaghu" and pada[0]["weight"] == "laghu"):
        out[0] = float(deg[pk["degree"]])
    for from_end, d in rule.get("cadence", {}).get(parity, {}).items():
        i = n - int(from_end)
        if i >= 0:
            out[i] = float(deg[d])
    return out, [None] * n, "rule"


def targets(spec: dict, sloka: dict, matra_s: float | None = None, guru_ratio: float | None = None) -> list[dict]:
    """Per-akshara targets: {cents, matras, slotS, pauseAfterS, boundary, noteFrom}.

    boundary: '' | 'pada' | 'halfVerse' | 'verse' (what the akshara ends).
    """
    tm = spec["timing"]
    ms = float(matra_s if matra_s is not None else tm["matraSeconds"])
    laghu = float(tm["laghuMatras"])
    guru = float(guru_ratio if guru_ratio is not None else tm["guruMatras"])
    pf = tm.get("padaFinal", {})
    pf_min = float(pf.get("minMatras", guru))
    if guru_ratio is not None:  # a changed guru length also changes the anceps minimum in proportion
        pf_min = pf_min * guru / float(tm["guruMatras"])
    pf_extra = pf.get("extraMatras", {})
    pauses = tm.get("pauseMatras", {})
    aks = sloka["aks"]
    out: list[dict] = [None] * len(aks)
    padas: dict[int, list[dict]] = {}
    for a in aks:
        padas.setdefault(a["padaIdx"], []).append(a)
    for _, pada in sorted(padas.items()):
        cents, m_over, src = pada_notes(spec, sloka["metre"], sloka["metreClass"], pada)
        pz = dict(pauses.get("default", {}))
        pz.update(pauses.get("byPadaLength", {}).get(str(len(pada)), {}))
        for a, c, mo in zip(pada, cents, m_over):
            m = float(mo) if mo is not None else (guru if a["weight"] == "guru" else laghu)
            boundary = ""
            if a["isPadaFinal"]:
                boundary = "verse" if a["isVerseFinal"] else ("halfVerse" if a["isHalfVerseFinal"] else "pada")
                if mo is None:
                    m = max(m, pf_min) + float(pf_extra.get(boundary, 0.0))
            pause = float(pz.get(boundary, 0.0)) * ms if boundary else 0.0
            out[a["idx"]] = {"cents": float(c), "matras": m, "slotS": m * ms, "pauseAfterS": pause,
                             "boundary": boundary, "noteFrom": src}
    return out


def describe(spec: dict, sloka: dict) -> str:
    """One line per pada: the notes in cents, for the report."""
    tg = targets(spec, sloka)
    lines = []
    cur = []
    for a, t in zip(sloka["aks"], tg):
        cur.append(f"{a['text']}:{int(t['cents']):+d}/{t['matras']:g}")
        if a["isPadaFinal"]:
            lines.append(" ".join(cur))
            cur = []
    return "\n".join(lines)


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--sloka", default="shuklambaradharam")
    a = ap.parse_args()
    sp = load_spec(a.spec)
    print(sp["id"], "|", sp["status"])
    print(describe(sp, C.load_sloka(a.sloka)))
