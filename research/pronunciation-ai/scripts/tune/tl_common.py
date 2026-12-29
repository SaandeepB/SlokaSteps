"""
tl_common.py -- shared helpers of the TUNE-LAYER prototype (SlokaSteps research, 2026-12-12).

Import only. The tune layer turns a clear synthetic SPEECH clip into a chant-like clip by signal
processing: find each akshara, move its vowel onto a target note, stretch it to a target length.
Nothing here is "the correct" or "traditional" way to chant; every tune is a prototype authored by
this project and needs review by a qualified person.

What lives here
  * paths (all generated audio stays under LAYER_ROOT, outside the repo),
  * the three test slokas read from the scansion JSON of the text stage (read-only),
  * a flat akshara list per sloka with pada / half-verse structure,
  * a romaniser for the MMS_FA aligner (28 romanised characters) with per-akshara token roles,
  * small numeric and JSON helpers.

Rules honoured: no human recording is read anywhere in this stage; nothing is written under
ml/msv; the shared venv is used read-only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
for _p in (HERE, SCRIPTS, os.path.join(SCRIPTS, "msv"), os.path.join(SCRIPTS, "mac")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

ML_ROOT = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
LAYER_ROOT = os.path.join(ML_ROOT, "tune", "layer")
BASE_DIR = os.path.join(LAYER_ROOT, "base")
CACHE_DIR = os.path.join(LAYER_ROOT, "sarvam-cache")
ALIGN_DIR = os.path.join(LAYER_ROOT, "align")
OUT_DIR = os.path.join(LAYER_ROOT, "out")
LOG_DIR = os.path.join(LAYER_ROOT, "logs")
METRICS_DIR = os.path.join(LAYER_ROOT, "metrics")
SWEEP_DIR = os.path.join(LAYER_ROOT, "sweeps")
WORK_DIR = os.path.join(LAYER_ROOT, "work")
PRIVATE_VENV = os.path.join(LAYER_ROOT, ".venv")
SPEC_DIR = os.path.join(HERE, "specs")

SCANSION_JSON = os.path.join(ML_ROOT, "msv", "text", "app_slokas_scansion.json")   # read-only input
PROBE_WAV = os.path.join(ML_ROOT, "msv", "tts-probe", "probe_hi-IN_shubh_language_code.wav")  # read-only input
SUSROTA_NEMO = os.path.join(ML_ROOT, "models", "susrota", "sushrota_sanskrit_asr_v13b.nemo")
REPO_ROOT = os.path.abspath(os.path.join(SCRIPTS, "..", "..", ".."))
ENV_LOCAL = os.path.join(REPO_ROOT, ".env.local")

TEST_SLOKAS = ("shuklambaradharam", "guru-brahma", "tvameva-mata")

VIRAMA, ANUSVARA, VISARGA = "्", "ं", "ः"


def ensure_dirs() -> None:
    for d in (BASE_DIR, CACHE_DIR, ALIGN_DIR, OUT_DIR, LOG_DIR, METRICS_DIR, SWEEP_DIR, WORK_DIR):
        os.makedirs(d, exist_ok=True)


def dump_json(obj, path: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=_json_default)
    os.replace(tmp, path)


def _json_default(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def load_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r(x, n: int = 4):
    """Round for JSON logs (None stays None)."""
    if x is None:
        return None
    try:
        if np.isnan(x):
            return None
    except TypeError:
        pass
    return round(float(x), n)


# ---------------------------------------------------------------------------------------------
# slokas: text + scansion -> flat akshara list
# ---------------------------------------------------------------------------------------------

def load_sloka(sloka_id: str) -> dict:
    """Read one app sloka from the text stage's scansion JSON.

    Returns {id, text (the app lines joined by one space, dandas kept -- exactly what was sent to the
    TTS for the clip the owner heard), metre, metreClass, lines:[devanagari], aks:[...]}
    Each akshara dict is the scansion akshara plus:
      idx, lineIdx (danda line), padaIdx (0-based in the verse), posInPada (0-based), padaLen,
      padaParity 'odd'|'even' (1st/3rd pada = odd), isPadaFinal, isHalfVerseFinal, isVerseFinal,
      isDandaFinal (last akshara before a danda in the app text).
    """
    d = load_json(SCANSION_JSON)
    s = next(x for x in d["slokas"] if x["id"] == sloka_id)
    vg = s["verseGroups"]
    if len(vg) != 1:
        raise SystemExit(f"{sloka_id}: {len(vg)} verse groups; the tune layer handles one verse per sloka")
    aks, lines = [], []
    pada_idx = 0
    danda_idx = 0
    for ln in s["lines"]:
        lines.append(ln["devanagari"])
        for dl in ln["dandaLines"]:
            for p in dl["padas"]:
                n = len(p["aksharas"])
                for q, a in enumerate(p["aksharas"]):
                    b = dict(a)
                    b.update(idx=len(aks), lineIdx=danda_idx, padaIdx=pada_idx, posInPada=q, padaLen=n,
                             padaParity="odd" if pada_idx % 2 == 0 else "even", padaForm=p.get("form"),
                             isPadaFinal=(q == n - 1), isDandaFinal=False)
                    aks.append(b)
                pada_idx += 1
            aks[-1]["isDandaFinal"] = True
            danda_idx += 1
    n_padas = pada_idx
    for a in aks:
        a["nPadas"] = n_padas
        a["isVerseFinal"] = a["isPadaFinal"] and a["padaIdx"] == n_padas - 1
        # half-verse = first half of the padas (2 of 4); with an odd pada count there is no half-verse mark
        a["isHalfVerseFinal"] = (a["isPadaFinal"] and n_padas % 2 == 0 and a["padaIdx"] == n_padas // 2 - 1)
    return {"id": sloka_id, "text": " ".join(lines), "lines": lines, "metre": vg[0]["metre"],
            "metreClass": vg[0]["metreClass"], "nPadas": n_padas, "aks": aks}


def sloka_from_text(text: str, sloka_id: str = "custom") -> dict:
    """Same structure as load_sloka but from any Devanagari verse (dandas separate lines), using the
    text stage's scansion tool unchanged. This is what makes the engine usable beyond the three test slokas."""
    import text_scan as TS  # noqa: E402  (read-only import)

    lines = TS.split_danda_lines(text)
    res = TS.scan_verse(lines)
    aks = []
    pada_idx = 0
    for li, ln in enumerate(res["lines"]):
        for p in ln["padas"]:
            n = len(p["aksharas"])
            for q, a in enumerate(p["aksharas"]):
                b = dict(a)
                b.update(idx=len(aks), lineIdx=li, padaIdx=pada_idx, posInPada=q, padaLen=n,
                         padaParity="odd" if pada_idx % 2 == 0 else "even", padaForm=p.get("form"),
                         isPadaFinal=(q == n - 1), isDandaFinal=False)
                aks.append(b)
            pada_idx += 1
        if aks:
            aks[-1]["isDandaFinal"] = True
    for a in aks:
        a["nPadas"] = pada_idx
        a["isVerseFinal"] = a["isPadaFinal"] and a["padaIdx"] == pada_idx - 1
        a["isHalfVerseFinal"] = (a["isPadaFinal"] and pada_idx % 2 == 0 and a["padaIdx"] == pada_idx // 2 - 1)
    return {"id": sloka_id, "text": text, "lines": lines, "metre": res["metre"], "metreClass": res["metreClass"],
            "nPadas": pada_idx, "aks": aks}


# ---------------------------------------------------------------------------------------------
# romanisation for MMS_FA (labels: - a i e n o u t s r m k l d g h y b p w c v j z f ' q x)
# ---------------------------------------------------------------------------------------------
# Written for this project. It follows the general shape of the uroman romanisation that the MMS
# aligner was trained with (long vowels doubled, aspirates with h, sh for both sibilants), but it is
# NOT uroman output; the choice between variants below was made by alignment score (tl_align.py).

CONS_ROMAN = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ळ": "l",
}
VOWEL_ROMAN = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ri", "ॠ": "rii", "ऌ": "li", "ॡ": "lii",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऍ": "e", "ऑ": "o", "ऎ": "e", "ऒ": "o",
}
VOWEL_ROMAN_SHORT = dict(VOWEL_ROMAN, **{"आ": "a", "ई": "i", "ऊ": "u"})  # variant: single letters
_VELAR, _PALATAL, _RETRO, _DENTAL, _LABIAL = "कखगघ", "चछजझ", "टठडढ", "तथदध", "पफबभ"


def _anusvara_letter(next_onset: str, variant: str) -> str:
    if variant == "m":
        return "m"
    c = next((ch for ch in next_onset if ch in CONS_ROMAN), "")
    if c and c in _VELAR + _PALATAL + _RETRO + _DENTAL:
        return "n"
    return "m"


def romanise_aks(aks: list[dict], long_vowels: str = "double", anusvara: str = "homorganic",
                 drop_inherent: set[int] | None = None) -> list[dict]:
    """Aksharas -> a flat list of alignment tokens {ch, ak (akshara idx), role}.

    role: 'onset' (consonants before the vowel), 'vowel', 'post' (anusvara / visarga / coda consonants).
    drop_inherent: akshara indices whose inherent 'a' is left out (used to test whether the vowel is there).
    """
    vr = VOWEL_ROMAN if long_vowels == "double" else VOWEL_ROMAN_SHORT
    toks: list[dict] = []
    drop_inherent = drop_inherent or set()
    for k, a in enumerate(aks):
        nxt_onset = aks[k + 1]["onset"] if k + 1 < len(aks) else ""
        for ch in a["onset"]:
            for c in CONS_ROMAN.get(ch, ""):
                toks.append({"ch": c, "ak": k, "role": "onset"})
        if not (k in drop_inherent):
            for c in vr.get(a["vowel"], "a"):
                toks.append({"ch": c, "ak": k, "role": "vowel"})
        if a.get("mark") == "anusvara":
            toks.append({"ch": _anusvara_letter(nxt_onset, anusvara), "ak": k, "role": "post"})
        elif a.get("mark") == "visarga":
            toks.append({"ch": "h", "ak": k, "role": "post"})
        for ch in a.get("coda", ""):
            for c in CONS_ROMAN.get(ch, ""):
                toks.append({"ch": c, "ak": k, "role": "post"})
    return toks


def is_inherent_a(a: dict) -> bool:
    """True when the akshara's vowel is the unwritten inherent 'a' (no vowel sign, no independent vowel)."""
    if a["vowel"] != "अ":
        return False
    return "अ" not in a["text"]


# ---------------------------------------------------------------------------------------------
# numeric helpers
# ---------------------------------------------------------------------------------------------

def hz_to_cents(hz, ref_hz: float):
    hz = np.asarray(hz, dtype=float)
    out = np.full(hz.shape, np.nan)
    m = hz > 0
    out[m] = 1200.0 * np.log2(hz[m] / ref_hz)
    return out


def cents_to_hz(cents, ref_hz: float):
    return ref_hz * 2.0 ** (np.asarray(cents, dtype=float) / 1200.0)


def rms(x) -> float:
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    return float(np.sqrt(np.mean(x ** 2))) if x.size else float("nan")


def read_wav_mono(path: str):
    import soundfile as sf

    x, sr = sf.read(path, dtype="float64", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x, sr


def write_wav_mono(path: str, x: np.ndarray, sr: int) -> None:
    import soundfile as sf

    sf.write(path, np.asarray(x, dtype=np.float64), sr, subtype="PCM_16")


def resample(x: np.ndarray, sr_from: int, sr_to: int) -> np.ndarray:
    if sr_from == sr_to:
        return x
    from math import gcd

    from scipy.signal import resample_poly

    g = gcd(sr_from, sr_to)
    return resample_poly(x, sr_to // g, sr_from // g)
