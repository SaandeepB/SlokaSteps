"""
sv_common.py -- shared helpers of the "what Sarvam alone can do" stage (report 22, 2026-12-12).

Import only. Used by sv_01_synth.py (requests + cache), sv_02_measure.py (measurements),
sv_03_controls.py (metric controls) and sv_04_tables.py (report tables).

What lives here
  * paths (everything generated goes to ML_ROOT/tune/sarvam, outside the repo),
  * the three test slokas, read from the scansion stage's JSON (text_scan output; read-only),
  * deterministic text variants: script transliteration (indic_transliteration.sanscript),
    pada-wise layouts, the two orthographic controls (explicit virama / explicit long aa),
  * a romaniser for the MMS_FA aligner that writes EVERY inherent a and remembers, per
    character, which akshara and which role it has (so a site can be removed and re-scored),
  * canonical request-body hashing for the on-disk cache.

Honest framing: the sloka text is prototype app content; nothing here is a pronunciation
score and no output is "the correct" way to chant.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)
MSV_SCRIPTS = os.path.join(SCRIPTS, "msv")
MAC_SCRIPTS = os.path.join(SCRIPTS, "mac")
for _p in (HERE, SCRIPTS, MSV_SCRIPTS, MAC_SCRIPTS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import common_text as CT  # noqa: E402  (project normalisation, read-only)

ML_ROOT = os.environ.get("SS_ML", "/Users/bodas/SlokaSteps/ml")
OUT_ROOT = os.path.join(ML_ROOT, "tune", "sarvam")
CACHE_DIR = os.path.join(OUT_ROOT, "cache")
CLIPS_DIR = os.path.join(OUT_ROOT, "clips")
MEASURE_DIR = os.path.join(OUT_ROOT, "measure")
CONTROLS_DIR = os.path.join(OUT_ROOT, "controls")
MANIFEST = os.path.join(OUT_ROOT, "manifest.json")
LEDGER = os.path.join(OUT_ROOT, "requests_ledger.jsonl")
STOP_FILE = os.path.join(OUT_ROOT, "STOP")
SCANSION = os.path.join(ML_ROOT, "msv", "text", "app_slokas_scansion.json")
PROBE_DIR = os.path.join(ML_ROOT, "msv", "tts-probe")  # read-only: the clip the owner already heard
REPO = os.path.dirname(os.path.dirname(os.path.dirname(SCRIPTS)))
ENV_LOCAL = os.path.join(REPO, ".env.local")
SUSROTA_NEMO = os.path.join(ML_ROOT, "models", "susrota", "sushrota_sanskrit_asr_v13b.nemo")

SLOKA_IDS = ("shuklambaradharam", "guru-brahma", "tvameva-mata", "shivashtakam")
SHORT = {"shuklambaradharam": "shukla", "guru-brahma": "gurubrahma", "tvameva-mata": "tvameva", "shivashtakam": "shiva"}
MAX_REQUESTS = 70
SAMPLE_RATE = 24000  # same as the clip the owner heard

VIRAMA, ANUSVARA, VISARGA = "्", "ं", "ः"
DANDA, DDANDA = "।", "॥"


def ensure_dirs() -> None:
    for d in (OUT_ROOT, CACHE_DIR, CLIPS_DIR, MEASURE_DIR, CONTROLS_DIR):
        os.makedirs(d, exist_ok=True)


def dump(obj, path: str, indent: int | None = 1) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=indent)
    os.replace(tmp, path)


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


# ----------------------------------------------------------------------------- slokas

def _is_cons(ch: str) -> bool:
    o = ord(ch)
    return 0x0915 <= o <= 0x0939


def n_cons(cluster: str) -> int:
    return sum(1 for ch in cluster if _is_cons(ch))


def load_slokas() -> dict:
    """id -> {id, lines[{id, devanagari, body (no danda), padaTexts[]}], aks[...], padaSizes[], nAksharas, metre}

    Every akshara dict is the scansion stage's record plus: idx, lineIdx, padaIdx (global),
    firstOfWord, inherentA, site ('WF' word-final open a | 'WF1' the same in a one-akshara word |
    'MC' medial a in a Hindi schwa-deletion context | 'MP' other medial a | '' otherwise),
    shortOther (short i/u), word (the written word it belongs to).
    """
    D = json.load(open(SCANSION, encoding="utf-8"))
    out = {}
    for s in D["slokas"]:
        if s["id"] not in SLOKA_IDS:
            continue
        aks, lines, pada_sizes = [], [], []
        for li, ln in enumerate(s["lines"]):
            body_parts, pada_texts = [], []
            for dl in ln["dandaLines"]:
                body_parts.append(dl["text"])
                line_aks = []
                for p in dl["padas"]:
                    pada_sizes.append(len(p["aksharas"]))
                    for a in p["aksharas"]:
                        b = dict(a)
                        b.update(idx=len(aks) + len(line_aks), lineIdx=li, padaIdx=len(pada_sizes) - 1,
                                 word=dl["words"][a["wordIndex"]] if a["wordIndex"] < len(dl["words"]) else "")
                        line_aks.append(b)
                # per-word structure inside this danda line
                for k, b in enumerate(line_aks):
                    prev_w = line_aks[k - 1]["wordIndex"] if k > 0 else None
                    b["firstOfWord"] = prev_w != b["wordIndex"]
                for k, b in enumerate(line_aks):
                    nxt = line_aks[k + 1] if k + 1 < len(line_aks) else None
                    same_word_next = nxt is not None and nxt["wordIndex"] == b["wordIndex"]
                    b["inherentA"] = b["vowel"] == "अ"
                    b["shortOther"] = b["vowelLength"] == "short" and b["vowel"] in ("इ", "उ")
                    open_syl = b["mark"] == "" and b["coda"] == ""
                    site = ""
                    if b["inherentA"]:
                        if b["isWordFinal"] and open_syl:
                            site = "WF1" if b["firstOfWord"] else "WF"
                        elif (not b["firstOfWord"]) and open_syl and same_word_next and n_cons(nxt["onset"]) == 1:
                            site = "MC"
                        else:
                            site = "MP"
                    b["site"] = site
                aks.extend(line_aks)
                pada_texts.extend(split_padas(dl["text"], [len(p["aksharas"]) for p in dl["padas"]]))
            lines.append({"id": ln["id"], "devanagari": ln["devanagari"], "body": " ".join(body_parts),
                          "padaTexts": pada_texts, "terminator": DDANDA if DDANDA in ln["devanagari"] else DANDA})
        out[s["id"]] = {"id": s["id"], "lines": lines, "aks": aks, "padaSizes": pada_sizes, "nAksharas": len(aks),
                        "metre": s["verseGroups"][0]["metre"] if s.get("verseGroups") else None}
    return out


def split_padas(line_text: str, sizes: list[int]) -> list[str]:
    """Cut a danda-less Devanagari line into its padas by akshara count, moving only white space.

    The cut is placed after the vowel nucleus of the pada's last akshara, then extended over
    (a) any vowel signs / marks, (b) 'consonant+virama' groups that are followed by a space or
    the end (dhyaayet |), (c) ONE 'consonant+virama' when the pada ends inside a sandhi-joined
    word and the rest is a consonant cluster (gururviSNur | gururdevo). No letter is changed.
    """
    text = nfc(line_text).strip()
    if len(sizes) <= 1:
        return [text]
    cuts, count, i, n = [], 0, 0, len(text)
    targets = []
    acc = 0
    for s in sizes[:-1]:
        acc += s
        targets.append(acc)
    while i < n and len(cuts) < len(targets):
        ch = text[i]
        nucleus = False
        if 0x0904 <= ord(ch) <= 0x0914:  # independent vowel
            nucleus = True
        elif _is_cons(ch) and not (i + 1 < n and text[i + 1] == VIRAMA):
            nucleus = True
        if nucleus:
            count += 1
            j = i + 1
            while j < n and (0x093A <= ord(text[j]) <= 0x094C or text[j] in (ANUSVARA, VISARGA, "ँ")) and text[j] != VIRAMA:
                j += 1
            if count == targets[len(cuts)]:
                # (b) halanta consonants up to a space / end
                k = j
                while k + 1 < n and _is_cons(text[k]) and text[k + 1] == VIRAMA:
                    k += 2
                if k >= n or text[k] == " ":
                    j = k
                elif j < n and text[j] != " " and j + 2 < n and _is_cons(text[j]) and text[j + 1] == VIRAMA:
                    j += 2  # (c)
                cuts.append(j)
            i = j
        else:
            i += 1
    pieces, prev = [], 0
    for c in cuts:
        pieces.append(text[prev:c].strip())
        prev = c
    pieces.append(text[prev:].strip())
    return pieces


def verse_text(sl: dict) -> str:
    """The layout used for the clip the owner heard: app lines joined by one space, dandas kept."""
    return " ".join(ln["devanagari"].strip() for ln in sl["lines"])


def layout_text(sl: dict, layout: str) -> str:
    """Deterministic layouts of the same letters (Devanagari)."""
    lines = sl["lines"]
    if layout == "verse":
        return verse_text(sl)
    if layout == "nopunct":
        return " ".join(ln["body"] for ln in lines)
    if layout == "pada_comma":
        return " ".join(", ".join(ln["padaTexts"]) + " " + ln["terminator"] for ln in lines)
    if layout == "pada_danda":
        return " ".join(" ".join(p + " " + (ln["terminator"] if k == len(ln["padaTexts"]) - 1 else DANDA)
                                 for k, p in enumerate(ln["padaTexts"])) for ln in lines)
    if layout == "pada_newline":
        return "\n".join("\n".join(p + (" " + ln["terminator"] if k == len(ln["padaTexts"]) - 1 else "")
                                   for k, p in enumerate(ln["padaTexts"])) for ln in lines)
    if layout == "line_newline":
        return "\n".join(ln["devanagari"].strip() for ln in lines)
    if layout in ("ctl_mvirama", "ctl_mlonga"):
        # the same pair of controls for MEDIAL inherent a, at a fixed list of akshara indices
        add = VIRAMA if layout == "ctl_mvirama" else "ा"
        marked = mark_aksharas(sl, {i: add for i in MEDIAL_CONTROL_SITES[sl["id"]]})
        return " ".join(b + " " + ln["terminator"] for b, ln in zip(marked, lines))
    if layout in ("ctl_virama", "ctl_longa"):
        # orthographic controls for the inherent-vowel measure: every word-final open a of a word
        # with more than one akshara is either removed (virama) or written as long aa.
        words_out = []
        add = VIRAMA if layout == "ctl_virama" else "ा"
        for ln in lines:
            ws = []
            for w in ln["body"].split(" "):
                last = w[-1]
                multi = sum(1 for a in CT.segment_aksharas(w)) > 1
                ws.append(w + add if (_is_cons(last) and multi) else w)
            words_out.append(" ".join(ws) + " " + ln["terminator"])
        return " ".join(words_out)
    raise ValueError(layout)


# akshara indices (0-based, whole verse) used by the medial controls: ra(mbaRAdha), nna(prasaNNAva),
# da(vaDAnam), rva(saRVAvi), pa(ghnoPAshaa) -- five non-adjacent medial open a's of shuklambaradharam
MEDIAL_CONTROL_SITES = {"shuklambaradharam": [3, 18, 20, 25, 28]}


def nucleus_positions(body: str) -> list[int]:
    """String index of the character that carries each akshara's vowel (a consonant not followed by a
    virama, or an independent vowel), in order."""
    out = []
    for i, ch in enumerate(body):
        if 0x0904 <= ord(ch) <= 0x0914:
            out.append(i)
        elif _is_cons(ch) and not (i + 1 < len(body) and body[i + 1] == VIRAMA):
            out.append(i)
    return out


def mark_aksharas(sl: dict, marks: dict) -> list[str]:
    """Line bodies (no danda) with a string inserted right after the vowel-carrying consonant of the given
    aksharas ({akshara index: string}); used to spell one or more inherent a's as deleted (virama) or long."""
    bodies, base = [], 0
    for li, ln in enumerate(sl["lines"]):
        body = nfc(ln["body"])
        pos = nucleus_positions(body)
        n_line = sum(1 for a in sl["aks"] if a["lineIdx"] == li)
        assert len(pos) == n_line, (ln["id"], len(pos), n_line)
        for idx in sorted((i for i in marks if base <= i < base + n_line), reverse=True):
            p = pos[idx - base]
            body = body[:p + 1] + marks[idx] + body[p + 1:]
        bodies.append(body)
        base += n_line
    return bodies


def pada_list(sl: dict) -> list[dict]:
    """[{text, lineIdx, lastOfLine}] for per-pada requests."""
    out = []
    for li, ln in enumerate(sl["lines"]):
        for k, p in enumerate(ln["padaTexts"]):
            out.append({"text": p, "lineIdx": li, "lastOfLine": k == len(ln["padaTexts"]) - 1})
    return out


SCRIPT_OF_LANG = {"hi-IN": "deva", "mr-IN": "deva", "kn-IN": "knda", "te-IN": "telu", "ml-IN": "mlym"}


def to_script(text: str, script: str) -> str:
    if script == "deva":
        return text
    from indic_transliteration import sanscript
    target = {"knda": sanscript.KANNADA, "telu": sanscript.TELUGU, "mlym": sanscript.MALAYALAM}[script]
    return sanscript.transliterate(text, sanscript.DEVANAGARI, target)


# ----------------------------------------------------------------------------- romanisation for MMS_FA

# uroman-style letters (the convention MMS_FA was trained on: retroflexes doubled, c = ca, ss = SSA).
CONS_ROM = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng", "च": "c", "छ": "ch", "ज": "j", "झ": "jh", "ञ": "ny",
            "ट": "tt", "ठ": "tth", "ड": "dd", "ढ": "ddh", "ण": "nn", "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
            "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r", "ल": "l", "व": "v",
            "श": "sh", "ष": "ss", "स": "s", "ह": "h", "ळ": "ll"}
# plain alternative (no doubled retroflexes) -- only used to check which convention scores higher
CONS_ROM_PLAIN = dict(CONS_ROM, **{"ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "ष": "sh", "च": "ch", "छ": "ch"})
VOW_ROM = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ii", "उ": "u", "ऊ": "uu", "ऋ": "ri", "ॠ": "rii",
           "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au"}


def romanise(aks: list[dict], plain: bool = False) -> list[dict]:
    """Akshara records -> list of character tokens {ch, ak, role} with every inherent a written.

    role: 'C' onset consonant, 'V' vowel (first character), 'v' second character of a long
    vowel / diphthong, 'M' anusvara (m), 'H' visarga (h), 'K' coda consonant.
    """
    table = CONS_ROM_PLAIN if plain else CONS_ROM
    toks = []
    for a in aks:
        for ch in a["onset"]:
            if ch in table:
                for c in table[ch]:
                    toks.append({"ch": c, "ak": a["idx"], "role": "C"})
        for k, c in enumerate(VOW_ROM.get(a["vowel"], "a")):
            toks.append({"ch": c, "ak": a["idx"], "role": "V" if k == 0 else "v"})
        if a["mark"] == "anusvara":
            toks.append({"ch": "m", "ak": a["idx"], "role": "M"})
        elif a["mark"] == "visarga":
            toks.append({"ch": "h", "ak": a["idx"], "role": "H"})
        for ch in a["coda"]:
            if ch in table:
                for c in table[ch]:
                    toks.append({"ch": c, "ak": a["idx"], "role": "K"})
    return toks


# ----------------------------------------------------------------------------- akshara error rate

_NASAL_BEFORE = [("ङ", "कखगघ"), ("ञ", "चछजझ"), ("ण", "टठडढ"), ("न", "तथदध"), ("म", "पफबभ")]


def canon_for_aer(text: str) -> str:
    """Spelling-neutral form for the ASR round trip: project canonicalisation (final m-virama ==
    anusvara, drop danda/space) plus 'class nasal + virama before its own stop' == anusvara."""
    t = CT.canonicalise_for_alignment(text)
    for nasal, stops in _NASAL_BEFORE:
        t = re.sub(nasal + VIRAMA + "(?=[" + stops + "])", ANUSVARA, t)
    return t


def edit_ops(ref: list[str], hyp: list[str]) -> tuple[int, int, int]:
    pairs = CT.align(ref, hyp)
    sub = sum(1 for a, b in pairs if a is not None and b is not None and a != b)
    dele = sum(1 for a, b in pairs if b is None)
    ins = sum(1 for a, b in pairs if a is None)
    return sub, dele, ins


def akshara_error(ref_text: str, hyp_text: str) -> dict:
    r = CT.segment_aksharas(canon_for_aer(ref_text))
    h = CT.segment_aksharas(canon_for_aer(hyp_text))
    s, d, i = edit_ops(r, h)
    return {"nRef": len(r), "sub": s, "del": d, "ins": i, "aer": (s + d + i) / max(1, len(r)),
            "cer": CT.char_error_rate(canon_for_aer(ref_text), canon_for_aer(hyp_text))}


# ----------------------------------------------------------------------------- request bodies / cache

def make_body(text: str, language_code: str, speaker: str, model: str, pace: float = 0.85, **extra) -> dict:
    body = {"text": text, "language_code": language_code, "speaker": speaker, "pace": pace,
            "speech_sample_rate": SAMPLE_RATE, "model": model, "output_audio_codec": "wav"}
    for k, v in extra.items():
        if v is not None:
            body[k] = v
    return body


def body_hash(body: dict) -> str:
    canon = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()[:20]


def load_manifest() -> dict:
    if os.path.exists(MANIFEST):
        return json.load(open(MANIFEST, encoding="utf-8"))
    return {"clips": {}}


def requests_used() -> int:
    if not os.path.exists(LEDGER):
        return 0
    return sum(1 for line in open(LEDGER, encoding="utf-8") if line.strip())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    S = load_slokas()
    for sid, sl in S.items():
        print("==", sid, sl["metre"], sl["nAksharas"], sl["padaSizes"])
        lays = ["verse", "nopunct", "pada_comma", "pada_danda", "pada_newline", "ctl_virama", "ctl_longa"]
        if sid in MEDIAL_CONTROL_SITES:
            lays += ["ctl_mvirama", "ctl_mlonga"]
        for lay in lays:
            print(f"  [{lay}] {layout_text(sl, lay)!r}")
        print("  padas:", [p["text"] for p in pada_list(sl)])
        for sc in ("knda", "telu", "mlym"):
            print(f"  [{sc}] {to_script(verse_text(sl), sc)}")
        print("  roman:", "".join(t["ch"] for t in romanise(sl["aks"])))
        print("  sites:", " ".join(f"{a['text']}:{a['site']}" for a in sl["aks"] if a["site"]))
        print("  short i/u:", " ".join(a["text"] for a in sl["aks"] if a["shortOther"]))
