"""hr_export_app.py -- publish the segmented human recordings (hr_segment.py) into the app.

Only complete sets are published: `full` plus every app line, from one reciter. A partial set would mix
a human voice and the generated voice inside one lesson. For each complete set:
  public/audio/slokas/human/<reciter>/<sloka>/<segment>.m4a     AAC 96 kbps, mono
  public/audio/manifest.json                                    source "human", approved, with credit
The owner approved these recordings on 2026-12-29 ("whichever can be commercialised, use them"). Only
public-domain-marked or CC0 sources are listed in hr_segment.RECITERS.

  python3 hr_export_app.py [--dry-run]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

import soundfile as sf

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
PUBLIC = os.path.join(REPO, "public")
MANIFEST = os.path.join(PUBLIC, "audio", "manifest.json")
SEG = os.path.expanduser("~/SlokaSteps/ml/licensed-audio/segmented")
SCANSION = os.path.expanduser("~/SlokaSteps/ml/msv/text/app_slokas_scansion.json")
APPROVED_ON = "2026-12-29"

# kept in sync with hr_segment.RECITERS (copied so this script needs no ASR environment)
RECITERS = {
    "kota-mahesh": {"performer": "Acharya Kota Mahesh (Vedavaani Satsang)",
                    "license": "Public Domain Mark 1.0",
                    "sourceUrl": "https://archive.org/details/09-slokas-std-9"},
    "swami-atmananda": {"performer": "Swami Atmananda",
                        "license": "CC0 1.0 (as tagged on Wikimedia Commons)",
                        "sourceUrl": "https://commons.wikimedia.org/wiki/File:Sanskrit_Chanting_Guru_Stotram.ogg"},
    "dharmaclass": {"performer": "dharmaclass.blogspot.com",
                    "license": "Public domain (Creative Commons public-domain dedication)",
                    "sourceUrl": "https://archive.org/details/shloka_vakra_tuNDa_mahaakaaya"},
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    scansion = {s["id"]: s for s in json.load(open(SCANSION, encoding="utf-8"))["slokas"]}
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    keep = [x for x in manifest["assets"] if x["source"] != "human" or not x["id"].startswith("human-")]
    out_root = os.path.join(PUBLIC, "audio", "slokas", "human")
    if not a.dry_run and os.path.isdir(out_root):
        for rec in RECITERS:
            shutil.rmtree(os.path.join(out_root, rec), ignore_errors=True)
    added, skipped = [], []
    for sloka in sorted(os.listdir(SEG)):
        sdir = os.path.join(SEG, sloka)
        if not os.path.isdir(sdir) or sloka not in scansion:
            continue
        n = len(scansion[sloka]["lines"])
        prefix = "verse" if sloka == "shivashtakam" else "line"
        need = ["full"] + [f"{prefix}-{i}" for i in range(1, n + 1)]
        for rec in sorted(os.listdir(sdir)):
            if rec not in RECITERS:
                continue
            have = {f[:-4] for f in os.listdir(os.path.join(sdir, rec)) if f.endswith(".wav")}
            missing = [s for s in need if s not in have]
            if missing:
                skipped.append(f"{sloka}/{rec} (missing {', '.join(missing)})")
                continue
            plan = json.load(open(os.path.join(sdir, rec, "plan.json"), encoding="utf-8"))
            for seg in need:
                wav = os.path.join(sdir, rec, f"{seg}.wav")
                url = f"/audio/slokas/human/{rec}/{sloka}/{seg}.m4a"
                dst = os.path.join(PUBLIC, url.lstrip("/"))
                x, sr = sf.read(wav, dtype="float32")
                if not a.dry_run:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "96000", "-c", "1", wav, dst],
                                   check=True)
                cut = plan["cuts"].get(seg)
                added.append({
                    "id": f"human-{rec}-{sloka}-{seg}-v1",
                    "contentId": sloka,
                    "segmentId": seg,
                    "purpose": "canonical-chant",
                    "language": "sa-IN",
                    "source": "human",
                    "voiceId": rec,
                    "url": url,
                    "durationMs": int(round(len(x) / sr * 1000)),
                    "checksum": sha256(dst) if not a.dry_run else None,
                    "version": 1,
                    "reviewStatus": "approved",
                    "credit": {
                        **RECITERS[rec],
                        "excerpt": (f"{os.path.basename(plan['source'])} {cut[0]:.2f}-{cut[1]:.2f} s"
                                    if isinstance(cut, list) else
                                    f"{os.path.basename(plan['source'])}, {cut}" if cut else
                                    f"{os.path.basename(plan['source'])}, {plan.get('full_from')}"),
                        "approvedOn": APPROVED_ON,
                    },
                })
    manifest["assets"] = keep + added
    manifest["generatedAt"] = APPROVED_ON
    print(f"human assets: {len(added)}")
    for s in skipped:
        print("  skipped (incomplete set):", s)
    if not a.dry_run:
        with open(MANIFEST, "w", encoding="utf-8") as f:
            json.dump(manifest, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
