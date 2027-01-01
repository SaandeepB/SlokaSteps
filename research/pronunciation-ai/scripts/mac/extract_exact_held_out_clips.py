"""
Re-acquire EXACTLY the 16 clips named in a held_out_manifest.json (matched by the
original parquet `audio.path` filename + text + duration), from the CC BY 4.0
dataset parquet. Written from scratch (SlokaSteps research-analyst, 2026-10-24).

Why this exists: extract_held_out_clips.py selects by sorted `duration`, but the
duration column is heavily tied (327 clips, 109 distinct values), and
DataFrame.sort_values defaults to an UNSTABLE sort, so a re-run on another
platform / pandas version picked 10 different clips for the same 16 slots
(verified 2026-10-24 on macOS, pandas 3.1.0). Selecting by the stable audio
filename removes the ambiguity. Also, the old manifest's `orig_parquet_row` is a
position in the SORTED frame, not a parquet row, so it cannot be used to look
clips up -- the audio filename is the only stable key.

Usage:
  python extract_exact_held_out_clips.py --parquet <in_the_wild_test.parquet> \
      --manifest-in <original held_out_manifest.json> --out-dir <dir for wavs> \
      --manifest-out <new manifest path>
Wav paths in the new manifest are written relative to --wav-prefix (default
"clips/held_out") so existing scripts that read manifest["wav_path"] relative to
cwd=ml keep working.
"""
from __future__ import annotations

import argparse
import io
import json
import os

import pandas as pd
import soundfile as sf


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", required=True)
    ap.add_argument("--manifest-in", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--manifest-out", required=True)
    ap.add_argument("--wav-prefix", default="clips/held_out")
    a = ap.parse_args()

    orig = json.load(open(a.manifest_in, encoding="utf-8"))
    df = pd.read_parquet(a.parquet)
    df["path"] = df["audio"].apply(lambda x: x["path"])
    os.makedirs(a.out_dir, exist_ok=True)

    out = []
    for o in orig:
        m = df[df.path == o["orig_audio_path_field"]]
        assert len(m) == 1, f"{o['clip_id']}: {len(m)} parquet rows match {o['orig_audio_path_field']}"
        r = m.iloc[0]
        assert r["text"] == o["text"], f"{o['clip_id']}: text mismatch vs original manifest"
        assert abs(float(r["duration"]) - o["duration_s"]) < 1e-6, f"{o['clip_id']}: duration mismatch"
        data, sr = sf.read(io.BytesIO(r["audio"]["bytes"]), dtype="float32", always_2d=False)
        assert sr == 16000, sr
        wav = os.path.join(a.out_dir, f"{o['clip_id']}.wav")
        sf.write(wav, data, sr, subtype="PCM_16")
        e = dict(o)
        e["wav_path"] = f"{a.wav_prefix}/{o['clip_id']}.wav"
        e["parquet_row_unsorted"] = int(m.index[0])
        e["actual_audio_seconds"] = len(data) / sr
        out.append(e)
        print(f"{o['clip_id']}: ok  parquet_row={m.index[0]}  audio={len(data)/sr:.2f}s")
    json.dump(out, open(a.manifest_out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("wrote", a.manifest_out, len(out), "clips")


if __name__ == "__main__":
    main()
