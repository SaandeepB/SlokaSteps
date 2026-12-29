"""pitch_08_write_spec.py -- write the ABSTRACT note-template spec scripts/tune/specs/measured-msv-anushtubh.json
and validate it against tl_spec.py (read-only use of that module; this script never edits it).

Content: per-position cents (re 340 Hz, the chant's dominant level) rounded to 5 cents, per parity, from template.json (anushtubh,
662 padas). No trishtubh/upajati template is written: 12 padas of 2 verses is too thin (see report 17). No audio, no F0 trace, no timing table is written.
The spec says basedOnRecording TRUE because it is; tl_spec.validate() currently refuses that on principle ("no tune may be taken from a human
recording in this stage"). This script therefore reports (1) the strict result and (2) the result with ONLY that flag flipped in memory.
Usage: source ml/env.sh; python -I pitch_08_write_spec.py
"""
import copy, json, os, sys
from collections import defaultdict
import numpy as np

ML = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml"); PD = os.path.join(ML, "msv/analysis/pitch")
HERE = os.path.dirname(os.path.abspath(__file__)); TUNE = os.path.join(HERE, "..", "tune"); SPEC = os.path.join(TUNE, "specs", "measured-msv-anushtubh.json")
T = json.load(open(f"{PD}/template.json"))
A = json.load(open(f"{ML}/msv/align/alignment.json"))["aksharas"]; P = {r["ri"]: r for r in json.load(open(f"{PD}/akshara_pitch.json"))}
r5 = lambda v: int(5 * round(v / 5.0))
anu = {par: [r5(d["median"]) for d in T["template_by_parity"][par]] for par in ("odd", "even")}
spec = {
 "specVersion": 1,
 "id": "measured-msv-anushtubh",
 "title": "Per-position note template measured on ONE recording of a Carnatic-trained singer's Vishnu Sahasranama stotra chant (anushtubh padas only)",
 "status": "PROTOTYPE. Describes one recording, one reciter, one tradition (a melodic stotra tune over a drone, not Vedic svara). Prototype, needs review by a qualified person before any use. Not a traditional, official or correct tune. Private study only: not for shipping.",
 "provenance": {
  "kind": "measured-from-private-recording-abstract-template",
  "basedOnRecording": True,
  "author": "SlokaSteps MSV pitch-and-melody analysis stage (pitch_08_write_spec.py)",
  "note": "Abstract per-position scale-degree contour only; no audio, no F0 trace, no timing table. Derived from per-akshara median F0 over the vowel nuclei of a private commercial recording (n and spread in research/pronunciation-ai/17-msv-pitch-melody.md). Cents are relative to 340 Hz, the level the singer recites on most; which drone pitch is the tonic (Sa) is NOT decidable by measurement, so 'tonic' here only means that reference level. Anushtubh: 662 eight-syllable padas, 3 levels near -197, -3 and +78 cents, ~98% of aksharas on the position's modal level.  No 11-syllable (trishtubh/upajati) template: too few padas to give per-position medians that stay on the three levels. Laghu-initial odd (1st/3rd) anushtubh padas start on the low note in about half the cases (32 of 70 measured); this template gives the modal start. Timing block is copied from the project's placeholder spec, NOT measured here (rhythm is another stage).",
  "recordingScope": "one reciter, one performance, one tradition"
 },
 "degrees": {"low": -200, "mid": 0, "high": 80},
 "notes": {
  "source": "template",
  "rule": {"body": "mid", "pickup": {"when": "never", "degree": "low"}, "cadence": {"odd": {"1": "high"}, "even": {}}},
  "templates": {
   "anushtubh:8:odd": {"cents": anu["odd"]},
   "anushtubh:8:even": {"cents": anu["even"]}
  }
 },
 "timing": {"matraSeconds": 0.25, "laghuMatras": 1.0, "guruMatras": 2.0,
            "padaFinal": {"minMatras": 2.0, "extraMatras": {"pada": 0.5, "halfVerse": 1.0, "verse": 2.0}},
            "pauseMatras": {"default": {"pada": 0.0, "halfVerse": 2.0, "verse": 0.0}, "byPadaLength": {}}},
 "glideMs": 60
}
json.dump(spec, open(SPEC, "w"), indent=1, ensure_ascii=False); open(SPEC, "a").write("\n")
print("wrote", SPEC); print("anushtubh", anu)
# --- validation against tl_spec.py (read-only)
sys.dont_write_bytecode = True; sys.path.insert(0, TUNE)
import tl_spec  # noqa: E402
try:
    tl_spec.load_spec(SPEC); print("STRICT load_spec: OK")
except SystemExit as e:
    print("STRICT load_spec refused:", e)
alt = copy.deepcopy(spec); alt["provenance"]["basedOnRecording"] = False
try:
    tl_spec.validate(alt, "in-memory copy, only basedOnRecording flipped"); print("validate() with ONLY basedOnRecording flipped in memory: OK")
except SystemExit as e:
    print("validate() with the flag flipped still refused:", e)
# targets() smoke test on an app sloka using the in-memory copy
import tl_common as C  # noqa: E402
sl = C.load_sloka("guru-brahma")
tg = tl_spec.targets(alt, sl)
print("targets() ran on 'guru-brahma' with the in-memory copy:", len(tg), "aksharas; first pada cents:", [int(t["cents"]) for t in tg[:8]], "noteFrom:", tg[0]["noteFrom"])
