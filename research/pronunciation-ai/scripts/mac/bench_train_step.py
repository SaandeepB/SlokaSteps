"""
Time REAL forward + backward + optimiser steps of the Su-srota/IndicConformer
Conformer-CTC (encoder 17 layers, d_model 512, 8 heads, rel-pos attention; CTC head only,
no RNNT) on this Mac, MPS vs CPU, fp32 vs autocast fp16/bf16. Written from scratch
(SlokaSteps research-analyst, 2026-10-24).

Model: built via ctc_only_generic.load_ctc_only (stock NeMo 3.0.0 EncDecCTCModelBPE) from the
Su-srota .nemo's config. Real weights are loaded (a fine-tune would start from real weights);
timing does not depend on them. 118,001,153 parameters, all trainable, plain AdamW.

Step = NeMo preprocessor (mel) -> SpecAugment (config from the checkpoint) -> Conformer encoder ->
1x1-conv CTC head -> slice to [blank]+Sanskrit-256 columns -> log_softmax -> CTC loss ->
backward -> clip_grad_norm_(1.0) -> AdamW step. (Slicing mirrors how the head is decoded and,
per the AI4Bharat fork source, how it is trained: per-language masked log-softmax.)

Data: synthetic batches built from the real held-out audio (tiled/offset so each utterance has
the exact requested length) with RANDOM label ids at the real tokens/second rate (measured from
the 16 clips). This is a timing benchmark, not a training run: loss values are meaningless.

One config per process invocation (so peak-memory high-water marks are per config).
Prints one JSON line prefixed with RESULT:.
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import threading
import time
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ml-root", required=True)
    ap.add_argument("--device", choices=["mps", "cpu", "cuda"], required=True)
    ap.add_argument("--dtype", choices=["fp32", "fp16", "bf16"], default="fp32")
    ap.add_argument("--n-utt", type=int, required=True)
    ap.add_argument("--utt-sec", type=float, required=True)
    ap.add_argument("--warmup", type=int, default=2)
    ap.add_argument("--steps", type=int, default=5)
    ap.add_argument("--mode", choices=["train", "infer"], default="train")
    ap.add_argument("--feat-device", choices=["same", "cpu"], default="same",
                    help="'cpu' computes mel features on CPU (as a dataloader would) and moves them over")
    ap.add_argument("--ctc-on-cpu", action="store_true", help="move log-probs to CPU for the CTC loss")
    ap.add_argument("--nemo", default="models/susrota/sushrota_sanskrit_asr_v13b.nemo")
    ap.add_argument("--tag", default="")
    ap.add_argument("--min-seconds", type=float, default=0.0, help="keep stepping until at least this much timed wall time has elapsed (captures throttle cycles)")
    ap.add_argument("--max-steps", type=int, default=300)
    ap.add_argument("--stages", action="store_true", help="time each stage with a sync between (diagnostic; perturbs timing slightly)")
    ap.add_argument("--verbose-steps", action="store_true", help="print STEP lines with epoch timestamps to stderr")
    ap.add_argument("--no-sampler", action="store_true", help="disable the memory-sampling thread")
    a = ap.parse_args()

    import numpy as np
    import soundfile as sf
    import torch
    import torch.nn.functional as F

    sys.path.insert(0, HERE)
    import ctc_only_generic as G

    ml = os.path.abspath(os.path.expanduser(a.ml_root))
    dev = torch.device(a.device)
    use_amp = a.dtype != "fp32"
    amp_dtype = {"fp16": torch.float16, "bf16": torch.bfloat16, "fp32": torch.float32}[a.dtype]

    model, info = G.load_ctc_only(os.path.join(ml, a.nemo))
    cols = torch.tensor(G.sa_columns(info), device=dev)

    # --- real label rate (tokens / second) from the 16 real clips -----------------
    man = json.load(open(os.path.join(ml, "clips/held_out_manifest.json"), encoding="utf-8"))
    sub = model.tokenizer.tokenizers_dict["sa"]
    ntok = sum(len(sub.text_to_ids(c["text"])) for c in man)
    tok_per_sec = ntok / sum(c["duration_s"] for c in man)
    wavs = [sf.read(os.path.join(ml, c["wav_path"]), dtype="float32")[0] for c in man]
    pool = np.concatenate(wavs)

    def make_batch(step_idx: int):
        n = int(a.utt_sec * 16000)
        rows = []
        for i in range(a.n_utt):
            start = ((step_idx * a.n_utt + i) * 40_009) % len(pool)
            idx = (np.arange(n) + start) % len(pool)
            rows.append(pool[idx])
        wav = torch.from_numpy(np.stack(rows))
        wav_len = torch.full((a.n_utt,), n, dtype=torch.long)
        ntg = max(1, int(tok_per_sec * a.utt_sec))
        g = torch.Generator().manual_seed(1234 + step_idx)
        tgt = torch.randint(1, 257, (a.n_utt, ntg), generator=g)  # local ids 1..256 (0 = blank)
        tgt_len = torch.full((a.n_utt,), ntg, dtype=torch.long)
        return wav, wav_len, tgt, tgt_len

    model.to(dev)
    model.train(a.mode == "train")
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=1e-5, weight_decay=1e-3) if a.mode == "train" else None
    scaler = torch.amp.GradScaler(a.device, enabled=(a.dtype == "fp16" and a.mode == "train"))

    ctc_loss = torch.nn.CTCLoss(blank=0, reduction="none", zero_infinity=True)

    def sync():
        if a.device == "mps":
            torch.mps.synchronize()
        elif a.device == "cuda":  # UNTESTED here (no CUDA on this Mac); provided so the same script can be run on a rented GPU
            torch.cuda.synchronize()

    def forward_logp(wav, wav_len):
        # features (fp32, outside autocast); optionally computed on CPU like a dataloader would
        if a.feat_device == "cpu" and a.device != "cpu":
            with torch.no_grad():
                pre = model.preprocessor.to("cpu")
                feats, flen = pre(input_signal=wav, length=wav_len)
                feats, flen = feats.to(dev), flen.to(dev)
        else:
            feats, flen = model.preprocessor(input_signal=wav.to(dev), length=wav_len.to(dev))
        if model.training:
            feats = model.spec_augmentation(input_spec=feats, length=flen)
        with torch.autocast(device_type=a.device, dtype=amp_dtype, enabled=use_amp):
            enc, enc_len = model.encoder(audio_signal=feats, length=flen)
            logits = model.decoder.decoder_layers(enc)
        logits = logits.transpose(1, 2).float()
        logp = F.log_softmax(logits.index_select(-1, cols), dim=-1)
        return logp, enc_len

    # --- peak memory sampling (MPS driver allocation) ------------------------------
    peak = {"mps_driver": 0, "mps_current": 0}
    stop = threading.Event()

    def sampler():
        while not stop.is_set():
            try:
                peak["mps_driver"] = max(peak["mps_driver"], torch.mps.driver_allocated_memory())
                peak["mps_current"] = max(peak["mps_current"], torch.mps.current_allocated_memory())
            except Exception:
                pass
            time.sleep(0.02)

    if a.device == "mps" and not a.no_sampler:
        threading.Thread(target=sampler, daemon=True).start()

    times, losses, stage_log = [], [], []
    err = None
    with warnings.catch_warnings(record=True) as wlist:
        warnings.simplefilter("always")
        try:
            s = -1
            timed_wall = 0.0
            while True:
                s += 1
                if s >= a.warmup + a.steps and timed_wall >= a.min_seconds:
                    break
                if s >= a.warmup + a.max_steps:
                    break
                wav, wav_len, tgt, tgt_len = make_batch(s)
                sync()
                t0 = time.perf_counter()
                if a.mode == "train" and a.stages:
                    st = {}
                    def tick(name, _t=[0.0]):
                        sync(); now = time.perf_counter(); st[name] = round(now - _t[0], 4); _t[0] = now
                    tick("start")
                    opt.zero_grad(set_to_none=True)
                    feats, flen = model.preprocessor(input_signal=wav.to(dev), length=wav_len.to(dev)); tick("mel")
                    feats = model.spec_augmentation(input_spec=feats, length=flen); tick("specaug")
                    with torch.autocast(device_type=a.device, dtype=amp_dtype, enabled=use_amp):
                        enc, enc_len = model.encoder(audio_signal=feats, length=flen)
                    tick("encoder_fwd")
                    logits = model.decoder.decoder_layers(enc).transpose(1, 2).float()
                    logp = F.log_softmax(logits.index_select(-1, cols), dim=-1); tick("head")
                    loss = ctc_loss(logp.transpose(0, 1), tgt.to(dev), enc_len, tgt_len.to(dev)).mean(); tick("ctc_loss_fwd")
                    loss.backward(); tick("backward")
                    torch.nn.utils.clip_grad_norm_(params, 1.0); tick("clip")
                    opt.step(); tick("adamw")
                    stage_log.append(st)
                    loss_v = float(loss.detach().cpu())
                elif a.mode == "train":
                    opt.zero_grad(set_to_none=True)
                    logp, enc_len = forward_logp(wav, wav_len)
                    lp = logp.transpose(0, 1)
                    if a.ctc_on_cpu:
                        lp, el, tg, tl = lp.cpu(), enc_len.cpu(), tgt, tgt_len
                    else:
                        el, tg, tl = enc_len, tgt.to(dev), tgt_len.to(dev)
                    loss = ctc_loss(lp, tg, el, tl).mean()
                    scaler.scale(loss).backward()
                    scaler.unscale_(opt)
                    torch.nn.utils.clip_grad_norm_(params, 1.0)
                    scaler.step(opt)
                    scaler.update()
                    loss_v = float(loss.detach().cpu())
                else:
                    with torch.no_grad():
                        logp, enc_len = forward_logp(wav, wav_len)
                        _ = logp.argmax(-1).cpu()
                    loss_v = float("nan")
                sync()
                dt = time.perf_counter() - t0
                if a.verbose_steps:
                    print(f"STEP {s} {dt:.3f} {time.time():.2f}", file=sys.stderr, flush=True)
                if s >= a.warmup:
                    timed_wall += dt
                    times.append(dt)
                    losses.append(loss_v)
        except Exception as e:  # report, don't hide
            err = f"{type(e).__name__}: {str(e)[:400]}"
    stop.set()

    audio_s = a.n_utt * a.utt_sec
    ru = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # bytes on macOS
    res = {
        "tag": a.tag, "mode": a.mode, "device": a.device, "dtype": a.dtype, "n_utt": a.n_utt, "utt_sec": a.utt_sec,
        "batch_audio_s": audio_s, "feat_device": a.feat_device, "ctc_on_cpu": a.ctc_on_cpu,
        "warmup": a.warmup, "steps_timed": len(times), "tokens_per_sec_label_rate": round(tok_per_sec, 3),
        "enc_frames_per_utt": int(a.utt_sec * 25),
        "step_s": [round(t, 4) for t in times],
        "timed_wall_s": round(sum(times), 1),
        "step_s_mean": round(sum(times) / len(times), 4) if times else None,
        "step_s_min": round(min(times), 4) if times else None,
        "step_s_median": round(sorted(times)[len(times) // 2], 4) if times else None,
        "step_s_p90": round(sorted(times)[min(len(times) - 1, int(0.9 * len(times)))], 4) if times else None,
        "audio_s_per_wall_s_mean": round(audio_s / (sum(times) / len(times)), 2) if times else None,
        "audio_s_per_wall_s_best_phase": round(audio_s / min(times), 2) if times else None,
        "loss_last": losses[-1] if losses else None,
        "peak_mps_driver_alloc_GB": round(peak["mps_driver"] / 1e9, 2) if a.device == "mps" else None,
        "peak_mps_current_alloc_GB": round(peak["mps_current"] / 1e9, 2) if a.device == "mps" else None,
        "peak_cuda_alloc_GB": round(torch.cuda.max_memory_allocated() / 1e9, 2) if a.device == "cuda" else None,
        "ru_maxrss_GB": round(ru / 1e9, 2),
        "warnings": sorted({str(w.message)[:200] for w in wlist})[:8],
        "fallback_env": os.environ.get("PYTORCH_ENABLE_MPS_FALLBACK", "unset"),
        "torch": torch.__version__, "error": err, "stage_log": stage_log[a.warmup:] if stage_log else None,
    }
    print("RESULT:" + json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
