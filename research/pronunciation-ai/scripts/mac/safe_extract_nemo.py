"""
Safely extract a downloaded .nemo (a tar archive) into the folder layout that
load_susrota_ctc.py expects (<dir>/_<stem>_extracted), using Python's tarfile
`data` filter so a hostile archive cannot write outside the target directory
(absolute paths, '..', links out, device files are refused).

Why: downloaded model files are untrusted data. load_susrota_ctc.load_ctc_only_model()
calls tarfile.extractall() with no filter; by extracting here FIRST, its own
cache check (`os.path.isdir(extract_dir) and os.listdir(extract_dir)`) sees an
existing extraction and skips its unfiltered extraction. No repo script is edited.

Usage:  python safe_extract_nemo.py /abs/path/to/model.nemo
"""
from __future__ import annotations

import os
import sys
import tarfile


def main() -> None:
    nemo = os.path.abspath(sys.argv[1])
    stem = os.path.splitext(os.path.basename(nemo))[0]
    out = os.path.join(os.path.dirname(nemo), f"_{stem}_extracted")
    if os.path.isdir(out) and os.listdir(out):
        print("already extracted:", out)
        return
    os.makedirs(out, exist_ok=True)
    with tarfile.open(nemo) as tf:
        names = tf.getnames()
        tf.extractall(out, filter="data")
    print(f"extracted {len(names)} members to {out}")
    for n in sorted(names):
        print("  ", n, os.path.getsize(os.path.join(out, n)) if os.path.isfile(os.path.join(out, n)) else "")


if __name__ == "__main__":
    main()
