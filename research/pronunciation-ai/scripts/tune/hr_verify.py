"""hr_verify.py -- isolated ASR round trip of every segmented human clip vs the app text (evaluation only).
Writes ~/SlokaSteps/ml/licensed-audio/segmented/verify.json and prints one row per clip."""
import json, os, sys
import numpy as np, soundfile as sf
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vg_measure as VM
import hr_segment as H

def main():
    asr = VM.Asr()
    rows = []
    for sid in sorted(os.listdir(H.OUT)):
        d = os.path.join(H.OUT, sid)
        if not os.path.isdir(d):
            continue
        sl = VM.load_sloka(sid)
        for rec in sorted(os.listdir(d)):
            for f in sorted(os.listdir(os.path.join(d, rec))):
                if not f.endswith(".wav"):
                    continue
                seg = f[:-4]
                ref = sl["text"] if seg == "full" else sl["lines"][int(seg.split("-")[1]) - 1]
                x, sr = sf.read(os.path.join(d, rec, f), dtype="float32")
                hyp = asr.transcribe(x, sr)
                sc = VM.asr_scores(ref, hyp)
                rows.append({"sloka": sid, "reciter": rec, "segment": seg, "dur_s": round(len(x) / sr, 2),
                             "aer": sc.get("akshara_error_rate"), "hyp": hyp})
                print(f"{sid:32s} {rec:16s} {seg:8s} {len(x)/sr:6.2f}s AER={sc.get('akshara_error_rate')}  {hyp}", flush=True)
    json.dump(rows, open(os.path.join(H.OUT, "verify.json"), "w"), ensure_ascii=False, indent=1)

main()
