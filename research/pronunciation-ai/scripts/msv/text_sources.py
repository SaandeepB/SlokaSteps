"""
text_sources.py -- turn each fetched witness (see text_fetch.py) into a plain list of
Devanagari text lines, in page order, with nothing but the stotra text left.

Stage: MSV study, "reference text + scansion tool" (SlokaSteps research, 2026-12-12).
Importable (load_all) and a CLI that writes one cleaned .txt per witness.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I text_sources.py [--root /Users/bodas/SlokaSteps/ml/msv/text]

Outputs under <root>/sources/ (private folder, never the repo):
  A_wikisource.txt  B_stotranidhi.txt  C_wikisource_mbh.txt  D_swamikrishnananda.txt
  Lines starting with "## " are page headings kept as structure markers.

Only mechanical clean-up is done here: markup removal, NFC, zero-width characters
removed, ASCII pipes and doubled dandas mapped to danda / double danda. No reading is
corrected.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import unicodedata

DEFAULT_ROOT = "/Users/bodas/SlokaSteps/ml/msv/text"

_DEV = re.compile(r"[ऀ-ॿ]")
_ZW = re.compile("[​‌‍﻿]")


def norm_marks(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    s = _ZW.sub("", s)
    s = s.replace(" ", " ")
    s = s.replace("।।", "॥").replace("||", "॥").replace("|", "।")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def wikitext(path: str) -> str:
    d = json.load(open(path, encoding="utf-8"))
    return next(iter(d["query"]["pages"].values()))["revisions"][0]["slots"]["main"]["*"]


def html_to_lines(fragment: str) -> list[str]:
    fragment = re.sub(r"<script.*?</script>", "", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<style.*?</style>", "", fragment, flags=re.S | re.I)
    fragment = re.sub(r"<!--.*?-->", "", fragment, flags=re.S)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"</(p|div|h[1-6]|li|tr)>", "\n", fragment, flags=re.I)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = html.unescape(fragment)
    return [ln for ln in (norm_marks(x) for x in fragment.split("\n")) if ln]


# ------------------------------------------------------------------ A: sa.wikisource stotra page


def load_A(root: str) -> list[str]:
    t = wikitext(os.path.join(root, "raw/wikisource/page.json"))
    end = t.find("==स्रोतः==")
    if end > 0:
        t = t[:end]
    t = re.sub(r"\{\{header.*?\}\}", "", t, flags=re.S)
    t = re.sub(r"'{2,}[^'\n]*'{2,}", "", t)  # bold/italic editorial remark at the top
    t = re.sub(r"</?poem>", "\n", t)
    out = []
    for raw in t.split("\n"):
        ln = norm_marks(raw)
        if not ln:
            continue
        m = re.match(r"^=+\s*(.*?)\s*=+$", ln)
        if m:
            out.append("## " + m.group(1))
        elif _DEV.search(ln):
            out.append(ln)
    return out


# ------------------------------------------------------------------ B: stotranidhi.com


B_NOTES: dict = {"adhikaLines": [], "inlineAlternates": []}


def load_B(root: str) -> list[str]:
    """Also fills B_NOTES: lines the site itself brackets as additional verses
    ("[** ... **]") and inline alternate readings ("text [**alternate**]")."""
    s = open(os.path.join(root, "raw/stotranidhi/page.html"), encoding="utf-8", errors="replace").read()
    lines = html_to_lines(s)
    start = next(i for i, ln in enumerate(lines) if "पूर्वपीठिका" in ln and "॥" in ln)
    end = next(i for i, ln in enumerate(lines) if i > start and ln.startswith("इति श्रीविष्णुसहस्रनाम"))
    B_NOTES["adhikaLines"] = []
    B_NOTES["inlineAlternates"] = []
    out = []
    in_adhika = False
    for ln in lines[start:end + 1]:
        if ln.startswith("[**"):
            in_adhika = True
            ln = ln[3:].strip()
            if ln.startswith("अधिकश्लोक"):
                continue  # the site's own "additional verse(s)" caption, not stotra text
        closes = "**]" in ln
        m = re.search(r"\[\*\*([^\]]*?)\*\*\]", ln)
        if m and not in_adhika:
            B_NOTES["inlineAlternates"].append({"line": ln[:m.start()].strip(), "alternate": m.group(1).strip()})
            ln = ln[:m.start()].strip()
            closes = False
        ln = ln.replace("**]", "").strip()
        if _DEV.search(ln):
            if re.fullmatch(r"॥\s*[^॥]{2,40}\s*॥", ln) and not re.search(r"[०-९]", ln):
                out.append("## " + ln.strip("॥ ").strip())
            else:
                out.append(ln)
                if in_adhika:
                    B_NOTES["adhikaLines"].append(ln)
        if closes:
            in_adhika = False
    # join typesetting hyphenation: "...वर्षै-" + "-रानन्दी ..."
    joined: list[str] = []
    for ln in out:
        if joined and joined[-1].endswith("-") and ln.startswith("-"):
            joined[-1] = joined[-1][:-1] + ln[1:]
        else:
            joined.append(ln)
    return joined


# ------------------------------------------------------------------ C: sa.wikisource Mahabharata 13-254


def load_C(root: str) -> list[str]:
    t = wikitext(os.path.join(root, "raw/wikisource_mbh/page.json"))
    a = t.find("<poem>")
    b = t.find("</poem>")
    t = t[a + 6:b]
    t = re.sub(r"<[^>]+>", "", t)
    out = []
    for raw in t.split("\n"):
        ln = raw.replace("`", "").replace("'", "")
        ln = norm_marks(ln)
        if _DEV.search(ln):
            out.append(ln)
    return out


# ------------------------------------------------------------------ D: swami-krishnananda.org


def load_D(root: str) -> list[str]:
    out = []
    for page in ("vishnu_invo", "vishnu_dhyanam", "vishnu_1", "vishnu_2", "vishnu_3", "vishnu_phala"):
        s = open(os.path.join(root, f"raw/swamikrishnananda/{page}.html"), encoding="utf-8", errors="replace").read()
        out.append("## " + page)
        for ln in html_to_lines(s):
            dev = len(_DEV.findall(ln))
            letters = len(re.findall(r"[A-Za-zÀ-ɏḀ-ỿ]", ln))
            if dev >= 4 and dev > 2 * letters:
                out.append(ln)
    return out


LOADERS = {"A_wikisource": load_A, "B_stotranidhi": load_B, "C_wikisource_mbh": load_C,
           "D_swamikrishnananda": load_D}


def load_all(root: str = DEFAULT_ROOT) -> dict[str, list[str]]:
    return {k: fn(root) for k, fn in LOADERS.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    outdir = os.path.join(a.root, "sources")
    os.makedirs(outdir, exist_ok=True)
    for name, lines in load_all(a.root).items():
        path = os.path.join(outdir, name + ".txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        n_dev = sum(len(_DEV.findall(x)) for x in lines)
        print(f"{name}: {len(lines)} lines, {n_dev} Devanagari characters -> {path}")


if __name__ == "__main__":
    main()
