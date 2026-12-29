"""
align_00_addenda.py -- MSV study, ALIGNMENT stage: recited material that is missing from reference.json.

The coarse reconciliation (align_01_coarse.py) found one recited phrase that no witness of the
reference stage contains (between dhyana-v002 and dhyana-v003, about 321.7-325.3 s). The Su-srota
decode there reads "...गवदे वसुदेवाय" and the MMS greedy decode reads "onnamobhag..." (both printed by
align_01_coarse.py / align_03_recited.py). It is identified -- as an inference from those two decodes --
with the well-known twelve-syllable Vasudeva mantra, and the wording is FETCHED from a citable page;
no Sanskrit is typed here. The Devanagari string is taken mechanically: the first Devanagari run inside
the article's lead {{langx|sa|...}} template.

Source: English Wikipedia, article "Om Namo Bhagavate Vasudevaya" (text licence CC BY-SA 4.0).

Prototype research text, not an official or definitive one.

Usage:  python -I align_00_addenda.py [--refresh]
Output: MSV_ROOT/align/reference_addenda.json  (same unit / line / pada / akshara layout as reference.json;
        gi continues after the reference's last akshara), raw page under MSV_ROOT/align/addenda_raw/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # needed under `python -I`
import align_common as AC  # noqa: E402
import text_scan as TS  # noqa: E402

RAW_DIR = os.path.join(AC.ALIGN_DIR, "addenda_raw")
SOURCES = [
    {
        "id": "enwiki_om_namo_bhagavate_vasudevaya",
        "unitId": "add-p01",
        "name": "Twelve-syllable Vasudeva mantra, recited between dhyana-v002 and dhyana-v003",
        "api": "https://en.wikipedia.org/w/api.php?action=query&prop=revisions%7Cinfo&rvprop=content%7Cids%7Ctimestamp&rvslots=main&inprop=url&redirects=1&titles=Om_Namo_Bhagavate_Vasudevaya&format=json",
        "statedTerms": "English Wikipedia text: Creative Commons Attribution-ShareAlike 4.0 (site footer / terms of use).",
        "extract": r"\{\{langx\|sa\|([ऀ-ॿ ]+)",
        "afterUnit": "dhyana-v002",
        "identification": "inference from the two ASR decodes at this place; not confirmed by a listener",
    },
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    os.makedirs(RAW_DIR, exist_ok=True)
    ref = AC.load_reference(with_addenda=False)
    gi = max(a["gi"] for a in ref["aks"]) + 1
    units, src_out = [], []
    for s in SOURCES:
        raw = os.path.join(RAW_DIR, s["id"] + ".json")
        if args.refresh or not os.path.exists(raw):
            req = urllib.request.Request(s["api"], headers={"User-Agent": "research-fetch/1.0 (private local text study)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
            open(raw, "wb").write(data)
            time.sleep(1)
        blob = open(raw, "rb").read()
        d = json.loads(blob.decode("utf-8"))
        page = next(iter(d["query"]["pages"].values()))
        rev = page["revisions"][0]
        wikitext = rev["slots"]["main"]["*"]
        m = re.search(s["extract"], wikitext)
        assert m, "extraction pattern found nothing"
        text = AC.nfc(m.group(1).strip())
        scan = TS.scan_verse([text], prose=True)
        line = scan["lines"][0]
        padas = []
        for p in line["padas"]:
            aks = []
            for a in p["aksharas"]:
                b = dict(a)
                b["gi"] = gi
                gi += 1
                aks.append(b)
            padas.append({"pattern": p["pattern"], "form": p.get("form"), "aksharas": aks})
        n = sum(len(p["aksharas"]) for p in padas)
        import common_text as CT
        units.append({
            "id": s["unitId"], "kind": "prose", "metre": "prose", "metreClass": None, "metreNotes": [], "syllableCount": n,
            "inBase": False, "attestedIn": [], "afterUnit": s["afterUnit"], "note": s["name"] + " (" + s["identification"] + ")",
            "lines": [{"id": s["unitId"] + ".1", "text": text, "printed": [text], "norm": CT.normalise_devanagari(text),
                       "normOm": CT.normalise_devanagari(text.replace("ॐ", "ओम्")), "words": line["words"], "pattern": line["pattern"],
                       "aksharaCount": n, "padas": padas, "variants": []}],
        })
        src_out.append({"id": s["id"], "page": page.get("fullurl"), "title": page.get("title"), "revId": rev["revid"],
                        "revTimestamp": rev["timestamp"], "api": s["api"], "statedTerms": s["statedTerms"],
                        "file": os.path.relpath(raw, AC.ALIGN_DIR), "bytes": len(blob), "sha256": hashlib.sha256(blob).hexdigest(),
                        "extractedBy": s["extract"], "extractedText": text, "identification": s["identification"]})
        print(s["unitId"], "|", text, "|", n, "aksharas |", page.get("title"), "rev", rev["revid"], rev["timestamp"])
    out = {
        "meta": {"title": "Addenda to the Vishnu Sahasranama reference: recited material missing from reference.json",
                 "status": "PROTOTYPE research text. Not an official or definitive text. Identification of the recited passage is an inference from ASR decodes.",
                 "generatedBy": "research/pronunciation-ai/scripts/msv/align_00_addenda.py",
                 "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "firstGi": max(a["gi"] for a in ref["aks"]) + 1},
        "sources": src_out,
        "sections": [{"id": "sA1-addenda-prose", "name": "Addenda: recited prose not in the reference", "part": "addenda",
                      "kind": "prose", "verses": units}],
    }
    AC.dump(out, AC.ADDENDA)
    print("wrote", AC.ADDENDA)


if __name__ == "__main__":
    main()
