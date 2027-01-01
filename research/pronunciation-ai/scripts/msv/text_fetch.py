"""
text_fetch.py -- fetch the online witnesses of the Vishnu Sahasranama stotra text
(and the prosody fixtures used by text_scan.py --selftest) into the PRIVATE working
folder. Nothing fetched here ever goes into the repo.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I text_fetch.py                 # fetch whatever is missing, then write sources.json
  python -I text_fetch.py --refresh A_wikisource C_wikisource_mbh   # re-fetch named items
  python -I text_fetch.py --out /Users/bodas/SlokaSteps/ml/msv/text

Outputs (all under --out, default /Users/bodas/SlokaSteps/ml/msv/text):
  raw/<dir>/<file>          one fetched file per request, each source in its own folder
  sources.json              url, stated reuse terms, sha256, byte size, fetch time per file

Fetch etiquette: one request per file, 2.5 s pause between requests, generic client
name (no personal or project details in the User-Agent), MediaWiki content only through
the public API.

Sources deliberately NOT fetched (see notes/01-text.md for the reasons):
  - sanskritdocuments.org : page footer prohibits automated scraping / ingestion for
    applications or AI models without written permission.
  - vignanam.org          : robots.txt disallows AI agents (ClaudeBot, anthropic-ai, GPTBot ...).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.parse
import urllib.request

DEFAULT_OUT = "/Users/bodas/SlokaSteps/ml/msv/text"
UA_API = "sloka-text-research/0.1 (local study script)"
UA_WEB = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) research-fetch"
PAUSE_S = 2.5

ZWNJ = "‌"


def mw(api: str, title: str) -> str:
    q = {
        "action": "query",
        "prop": "revisions|info",
        "rvprop": "content|ids|timestamp",
        "rvslots": "main",
        "inprop": "url",
        "redirects": "1",
        "titles": title,
        "format": "json",
    }
    return api + "?" + urllib.parse.urlencode(q)


SA_WS = "https://sa.wikisource.org/w/api.php"
EN_WP = "https://en.wikipedia.org/w/api.php"
CC_BY_SA = (
    "Stated by the site API (meta=siteinfo&siprop=rightsinfo): Creative Commons "
    "Attribution-Share Alike 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)."
)

# id, role, human page url, list of (relative file, request url, user agent), stated terms
SOURCES = [
    {
        "id": "A_wikisource",
        "role": "stotra witness A (BASE): full traditional recitation layout",
        "page": "https://sa.wikisource.org/wiki/" + urllib.parse.quote("विष्णुसहस्रनामस्तोत्रम्" + ZWNJ),
        "files": [("raw/wikisource/page.json", mw(SA_WS, "विष्णुसहस्रनामस्तोत्रम्" + ZWNJ), UA_API)],
        "statedTerms": CC_BY_SA
        + " The page's own source note says it was converted from the ITRANS version at the "
        "Sanskrit Documents website (so it is NOT independent of sanskritdocuments.org).",
    },
    {
        "id": "B_stotranidhi",
        "role": "stotra witness B (comparison only): independent South Indian typesetting, full recitation layout",
        "page": "https://stotranidhi.com/hi/sri-vishnu-sahasranama-stotram-in-sanskrit/",
        "files": [
            (
                "raw/stotranidhi/page.html",
                "https://stotranidhi.com/hi/sri-vishnu-sahasranama-stotram-in-sanskrit/",
                UA_WEB,
            )
        ],
        "statedTerms": "No licence stated. Footer: '(c) StotraNidhi.com', name and logo are trademarks. About page: "
        "'Stotranidhi is available in digital format ONLY. So printing/PDF export is not supported. If you want to "
        "copy/print content, please use some other websites/online resources.' robots.txt allows this page. "
        "Used here only as a private comparison witness; its text is not the base of the reference.",
    },
    {
        "id": "C_wikisource_mbh",
        "role": "stotra witness C (comparison only): Mahabharata Anushasana-parva chapter 254 as on Wikisource "
        "(core dialogue + names + phalashruti only; visibly typo-prone transcription)",
        "page": "https://sa.wikisource.org/wiki/" + urllib.parse.quote("महाभारतम्-13-अनुशासनपर्व-254"),
        "files": [("raw/wikisource_mbh/page.json", mw(SA_WS, "महाभारतम्-13-अनुशासनपर्व-254"), UA_API)],
        "statedTerms": CC_BY_SA,
    },
    {
        "id": "D_swamikrishnananda",
        "role": "stotra witness D (comparison only): Divine Life Society (swami-krishnananda.org) chanting text, "
        "six pages, Devanagari interleaved with IAST and English",
        "page": "https://www.swami-krishnananda.org/vishnu/vishnu_invo.html",
        "files": [
            (f"raw/swamikrishnananda/{p}.html", f"https://www.swami-krishnananda.org/vishnu/{p}.html", UA_WEB)
            for p in ("vishnu_invo", "vishnu_dhyanam", "vishnu_1", "vishnu_2", "vishnu_3", "vishnu_phala")
        ],
        "statedTerms": "No licence stated. Footer: '(c) 2026 Swami Krishnananda'. robots.txt only disallows "
        "/upanished/ for Googlebot. Used here only as a private comparison witness.",
    },
    {
        "id": "F_vrttaratnakara",
        "role": "prosody fixture: Kedarabhatta's Vrttaratnakara chapter 3 (self-exemplifying metre definitions)",
        "page": "https://sa.wikisource.org/wiki/" + urllib.parse.quote("वृत्तरत्नाकरः/अध्यायः ३"),
        "files": [("raw/wikisource_vrttaratnakara/page.json", mw(SA_WS, "वृत्तरत्नाकरः/अध्यायः ३"), UA_API)],
        "statedTerms": CC_BY_SA,
    },
    {
        "id": "F_wikipedia_prosody",
        "role": "prosody fixture: English Wikipedia articles 'Sanskrit prosody', 'Shloka', 'Mandakranta metre'",
        "page": "https://en.wikipedia.org/wiki/Sanskrit_prosody",
        "files": [
            ("raw/wikipedia_prosody/Sanskrit_prosody.json", mw(EN_WP, "Sanskrit prosody"), UA_API),
            ("raw/wikipedia_prosody/Shloka.json", mw(EN_WP, "Shloka"), UA_API),
            ("raw/wikipedia_prosody/Mandākrāntā_metre.json", mw(EN_WP, "Mandākrāntā metre"), UA_API),
        ],
        "statedTerms": "English Wikipedia text: Creative Commons Attribution-ShareAlike 4.0 "
        "(https://creativecommons.org/licenses/by-sa/4.0/).",
    },
]


def fetch(url: str, ua: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--refresh", nargs="*", default=[], help="source ids to re-fetch even if present")
    a = ap.parse_args()
    out = os.path.abspath(os.path.expanduser(a.out))
    manifest_path = os.path.join(out, "sources.json")
    old = {}
    if os.path.exists(manifest_path):
        for s in json.load(open(manifest_path, encoding="utf-8"))["sources"]:
            for f in s["files"]:
                old[f["file"]] = f

    manifest = {"generatedBy": "text_fetch.py", "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "sources": []}
    n_fetched = 0
    for s in SOURCES:
        entry = {k: s[k] for k in ("id", "role", "page", "statedTerms")}
        entry["files"] = []
        for rel, url, ua in s["files"]:
            path = os.path.join(out, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fetched_at = old.get(rel, {}).get("fetchedAt")
            if not os.path.exists(path) or s["id"] in a.refresh:
                if n_fetched:
                    time.sleep(PAUSE_S)
                data = fetch(url, ua)
                with open(path, "wb") as fh:
                    fh.write(data)
                n_fetched += 1
                fetched_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                print(f"fetched  {rel}  ({len(data)} bytes)")
            else:
                if fetched_at is None:
                    fetched_at = time.strftime("%Y-%m-%dT%H:%M:%S%z", time.localtime(os.path.getmtime(path)))
                print(f"present  {rel}")
            data = open(path, "rb").read()
            rec = {
                "file": rel,
                "url": url,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "fetchedAt": fetched_at,
            }
            if rel.endswith(".json"):
                try:
                    pages = json.loads(data.decode("utf-8"))["query"]["pages"]
                    p = next(iter(pages.values()))
                    rec["wikiTitle"] = p.get("title")
                    rec["wikiRevId"] = p["revisions"][0]["revid"]
                    rec["wikiRevTimestamp"] = p["revisions"][0]["timestamp"]
                except Exception as exc:  # noqa: BLE001
                    rec["wikiParseError"] = repr(exc)
            entry["files"].append(rec)
        manifest["sources"].append(entry)

    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=1)
    n_files = sum(len(s["files"]) for s in manifest["sources"])
    print(f"sources: {len(manifest['sources'])}  files: {n_files}  fetched now: {n_fetched}")
    print("wrote", manifest_path)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
