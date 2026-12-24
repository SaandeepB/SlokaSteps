"""vg_download_weights.py -- fetch the Vagdhenu weights into the Hugging Face cache (HF_HOME),
pinned to one model-repo revision, and verify each large file against the SHA-256 that the
Hugging Face API reports for it.

    VG_ONLINE=1 sh vg_env.sh python vg_download_weights.py [--with-fallback-voice]

Replaces upstream scripts/download_weights.py for this study. Differences, and why:
  * downloads into the HF cache under ~/SlokaSteps/ml/hf (upstream writes into <repo>/models/),
    so the cloned source tree stays byte-identical to the pinned commit;
  * pins the revision (upstream takes whatever "main" is on the day);
  * skips voice_armA (the 1.35 GB fallback voice) unless asked: the production default is voice_steer;
  * verifies SHA-256 and writes a small JSON record next to the study outputs.
No token is used (the repo is public and not gated). Nothing but the repo id, revision and
file names is sent.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

REPO_ID = "prathoshap/vagdhenu"
REVISION = "0b8b7474c1899471b3d2b6a3ee919ab6c9373ebc"  # model repo head on 2026-12-12 (last modified 2026-06-28)
FILES = ["vocab.txt", "README.md", "THIRD_PARTY_NOTICES.md",
         "voc_bigvgan_EMA_2026-06-11.pth", "voice_steer_ema_2026-06-17.pt"]
FALLBACK = "voice_armA_ema_2026-06-11.pt"
# SHA-256 as listed by https://huggingface.co/api/models/prathoshap/vagdhenu?blobs=true on 2026-12-12
EXPECTED_SHA256 = {
    "voc_bigvgan_EMA_2026-06-11.pth": "20296bd47cfd7a9a1ddc2424851ea464f09420338503f440d3703e8eda9e367d",
    "voice_armA_ema_2026-06-11.pt": "7e8d03703e3a7cfdce7ca6aa55276d1b8187ee9c3105331bab769df67505fcd1",
    "voice_steer_ema_2026-06-17.pt": "3ca7a1406436f66e490ef7424ef70fb6b21f115bc448b1380ae61095eb4467b7",
}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-fallback-voice", action="store_true")
    a = ap.parse_args()
    for bad in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "SARVAM_API_KEY"):
        if os.environ.get(bad):
            raise SystemExit(f"refusing to run with {bad} set in the environment")
    from huggingface_hub import hf_hub_download

    files = FILES + ([FALLBACK] if a.with_fallback_voice else [])
    record = {"repo_id": REPO_ID, "revision": REVISION, "hf_home": os.environ.get("HF_HOME"), "files": []}
    for name in files:
        t0 = time.time()
        path = hf_hub_download(REPO_ID, name, revision=REVISION, token=False)
        size = os.path.getsize(path)
        entry = {"file": name, "path": path, "bytes": size, "seconds": round(time.time() - t0, 1)}
        if name in EXPECTED_SHA256:
            got = sha256(path)
            entry["sha256"] = got
            entry["sha256_matches_hf_api"] = got == EXPECTED_SHA256[name]
            if not entry["sha256_matches_hf_api"]:
                raise SystemExit(f"SHA-256 mismatch for {name}: {got}")
        record["files"].append(entry)
        print(json.dumps(entry), flush=True)
    out = os.path.join(os.environ.get("VG_ROOT", "."), "weights_record.json")
    json.dump(record, open(out, "w", encoding="utf-8"), indent=1)
    print("wrote", out)


if __name__ == "__main__":
    sys.exit(main())
