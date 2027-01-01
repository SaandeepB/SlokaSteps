# 14 — Is fine-tuning a ~118M Conformer-CTC practical on this Mac? (Step 4)

_Dated 2026-10-24. Research-analyst. Section 1–4 are **measured** (script + raw JSONL named). Section 5 is a labelled **extrapolation**
(arithmetic on measured rates). Cloud prices are **third-party snapshots**, not measured. No fine-tuning run was started._

## Verdict box

| | |
|---|---|
| **What I set out to test** | Wall-clock cost of real forward+backward+AdamW steps of the exact Su-śrotā/IndicConformer Conformer-CTC on an Apple M5 Pro (20 GPU cores, 24 GB) via MPS vs CPU, fp32 vs fp16/bf16 autocast; whether CTC loss or any op silently falls back to CPU; memory limits; thermals. |
| **What I actually did** | Built the model with stock NeMo 3.0.0 from the Su-śrotā config (encoder 17×512, 8 heads, rel-pos; CTC head only; 118,001,153 params, all trainable; real weights loaded), first proved MPS matches CPU numerically, then timed ~30 configurations (one process each, `/usr/bin/time -l` for memory) on synthetic batches built from real audio at the real label rate (3.82 tokens/s). 60–300 s timing windows. |
| **What I concluded** | **Practical.** In steady conditions: fp32 ≈ 83–97 audio-seconds per wall-second (≈ 85–97× real time), bf16/fp16 autocast ≈ 110–173 (≈ 1.4–1.8× fp32), CPU fp32 ≈ 14. No op falls back to CPU (CTC loss, STFT, AdamW all native on MPS; nothing needed `PYTORCH_ENABLE_MPS_FALLBACK`). Memory, not speed, caps batch size: ≤ 160 s of audio in fp32, ≤ 240 s in bf16/fp16 (hard cap ~17.8 GiB MPS working set on 24 GB). **Caveat found:** in one ~20-minute stretch the GPU ran 3–5× slower intermittently (cause undetermined; not reported by `pmset`); in two later stretches (incl. a 5-minute sustained run) it did not recur. Extrapolation: ~0.6–1.0 h per epoch per 100 h of audio, i.e. ~6–11 min per epoch on the real 17.4 h dataset. Recommendation in §6. |

## 1. Method (what exactly was timed)

Script `scripts/mac/bench_train_step.py` (driver: `bench_grid.py`; tables: `summarise_bench.py`). One step =
NeMo mel preprocessor → SpecAugment (the checkpoint's own config) → Conformer encoder → 1×1-conv CTC head → slice to
[blank]+Sanskrit-256 columns → `log_softmax` → `nn.CTCLoss(zero_infinity=True)` → backward → `clip_grad_norm_(1.0)` → AdamW over all parameters.
(Slicing mirrors the decode recipe and the AI4Bharat fork's per-language masked softmax — see `13` §6.)

* Data: synthetic batches cut from the 16 real clips (tiled to the exact utterance length) with **random** label ids at the
  measured real rate (3.82 SentencePiece tokens/s) — a timing benchmark; loss values are meaningless.
* Encoder frame rate 25 fps (4× subsampling of 10 ms hop): a 10 s utterance = 250 frames, 20 s = 500.
* `warmup` 2–3 steps discarded; then timed until ≥ 60 s (or ≥ 90 s in the first batch) elapsed. All per-step times are stored.
  Each step is bracketed by `torch.mps.synchronize()`.
* Peak memory: (a) `torch.mps.driver_allocated_memory()` sampled every 20 ms, (b) `/usr/bin/time -l` "peak memory footprint" of the whole process.
  Both are high-water marks of the process; unified memory means GPU buffers count. (Sampler thread checked: not the cause of any slowdown.)
* Safety: `PYTORCH_MPS_HIGH_WATERMARK_RATIO=1.0` (hard cap; `torch.mps.recommended_max_memory()` = 19.07 GB here) so oversize batches
  fail with a clean OOM instead of swapping the machine.
* Torch 2.14.1, NeMo 3.0.0, macOS 26.6, on AC power, power mode "automatic". CPU runs used torch's default 6 threads.
* Raw data: `ml/results/bench_mac.jsonl` (30 rows), `bench_summary.md`, `bench_batch{1,2,3}.log`, `bench_mac_prelim_short_runs.jsonl`.

### Correctness gate (done first)
`scripts/mac/mps_vs_cpu_correctness.py` → `ml/results/mps_vs_cpu_correctness.json`; same weights, 4 real clips + real transcripts, eval mode:

| | CTC loss rel. diff vs CPU fp32 | gradient rel. L2 diff | gradient cosine |
|---|---|---|---|
| MPS fp32 | 3.3e-6 | 2.0e-4 | 0.99999998 |
| MPS fp16 autocast | 1.3e-4 | 7.7e-2 | 0.9989 |
| MPS bf16 autocast | 1.3e-2 | 3.0e-1 | 0.9923 |

and MPS-fp32 inference gives the identical decode to CPU on 16/16 real clips (mean CER 5.34%, same as CPU). So the fp32 MPS speeds below
are of a numerically faithful computation. **Lower-precision gradients are visibly noisier** (single batch, not a convergence study) — see caveats.

## 2. Throughput and memory (measured)

Steady-conditions rows (batches 2–3, no throttling). Audio-s/wall-s = batch audio seconds ÷ mean step seconds.

| device / dtype | batch (n×s = audio s) | step s (median) | audio-s per wall-s | peak MPS driver GB | peak process footprint GB |
|---|---|---|---|---|---|
| MPS fp32 | 6×10 = 60 | 0.702 | 85.5 | 7.1 | 8.5 |
| MPS fp32 | 12×10 = 120 | 1.234 | **97.1** | 11.4 | 12.8 |
| MPS fp32 | 16×10 = 160 | 1.930 | 82.9 | 13.9 | 15.3 |
| MPS fp32 | 24×10 = 240 | — | **OOM** (hard cap 17.76 GiB) | — | — |
| MPS fp32 | 12×20 = 240 | — | **OOM** | — | — |
| MPS bf16 | 12×5 = 60 | 0.473 | 126.0 | 5.5 | 6.9 |
| MPS bf16 | 6×10 = 60 | 0.482 | 124.4 | 4.9 | 6.3 |
| MPS bf16 | 3×20 = 60 | 0.541 | 110.8 | 6.1 | 7.4 |
| MPS bf16 | 24×5 = 120 | 0.740 | 161.9 | 8.2 | 9.6 |
| MPS bf16 | 12×10 = 120 | 0.781 | 153.5 | 8.2 | 9.5 |
| MPS bf16 | 6×20 = 120 | 0.891 | 134.8 | 9.3 | 10.7 |
| MPS bf16 | 24×10 = 240 | 1.390 | **172.8** (5-min run: **167.3**, p90 step 1.50 s) | 13.5 | 14.9 |
| MPS bf16 | 12×20 = 240 | 1.621 | 147.9 | 15.6 | 16.9 |
| MPS fp16 (+GradScaler) | 6×10 / 12×10 / 24×10 | 0.540 / 0.835 / 1.447 | 111.4 / 144.0 / 166.2 | 5.9 / 8.2 / 13.5 | 7.3 / 9.5 / 14.9 |
| MPS fp32, mel on CPU | 6×10 | 0.708 | 84.8 | 7.1 | 8.5 |
| MPS fp32, CTC loss moved to CPU | 6×10 | 0.701 | 85.6 | 7.1 | 8.5 |
| **CPU** fp32 | 6×10 = 60 (2 timed steps) | 4.256 | **14.2** | — | 7.5 |
| **CPU** bf16 autocast | 6×10 = 60 (2 timed steps) | 164.5 | 0.37 (unusable) | — | 4.4 |
| MPS fp32 inference only | 24×10 = 240 | 0.583 | 411.9 | 4.3 | 5.6 |
| MPS fp16 inference only | 24×10 = 240 | 0.302 | 794.2 | 3.4 | 4.8 |
| CPU fp32 inference only | 12×10 = 120 | 1.845 | 65.3 | — | 4.1 |

Observations (all measured): longer utterances cost more per audio second (attention is quadratic in frames: bf16 120 s as 6×20 is
134.8 vs 153.5 as 12×10 vs 161.9 as 24×5) and use more memory; weights + gradients + AdamW state are only ~1.9 GB (118M params × 4 B × 4), so activations dominate memory.
A training step costs ~4× an inference pass (fp32: 97 vs 412 audio-s/s). The CPU fp32 run used ~7.5 GB; CPU is ~6–7× slower than MPS fp32 and ~12× slower than MPS bf16.
Only 2 timed steps on CPU (each 4 s) — a short run by design (thermals).

## 3. Does anything silently fall back to CPU?  **No (verified).**

* Default run (no `PYTORCH_ENABLE_MPS_FALLBACK`): every config ran. An op missing on MPS would have raised `NotImplementedError`; none did.
  So `ctc_loss` (forward and backward), `torch.stft`, AdamW and `clip_grad_norm_` are native MPS ops in torch 2.14.1.
* With `PYTORCH_ENABLE_MPS_FALLBACK=1` and warnings captured: zero fallback warnings.
* Moving the CTC loss (`--ctc-on-cpu`) or mel features (`--feat-device cpu`) to CPU changed step time by < 1% — neither is a bottleneck.
* Warnings seen with fp16/bf16: "CUDA is not available … Disabling autocast" and a `get_autocast_gpu_dtype` deprecation. *Inferred, not
  verified in NeMo's source:* NeMo wraps some numerically sensitive blocks in a CUDA-only "force fp32" autocast context, which is a no-op on MPS, so
  those blocks run in the reduced dtype here. This is consistent with the noisier bf16/fp16 gradients in §1 and is a reason to validate low precision before trusting it.

## 4. Thermals / throttling — an unresolved anomaly (measured, cause not known)

* `pmset -g therm` never reported a thermal/performance warning; before/after snapshots for every config are in the JSONL.
* In batch 1 (≈ 14:19–14:40, fp32, 60–120 s batches) and in an earlier probe, step time repeatedly jumped **3–5×** for tens of seconds, then recovered
  (e.g. 6×10 fp32: 0.69 s ↔ 3.2 s per step; mean over 40 steps 2.34 s = 25.7 audio-s/s). During slow phases `ioreg` GPU utilisation was 99–100%
  and the Python process used little CPU; per-stage timing showed **every** stage (mel, encoder, backward, AdamW) slowed by the same ~4.5×.
  So it is the whole GPU running slower (power/clock limit or another GPU client) — not any op. My memory-sampler thread was ruled out (slowdown also with `--no-sampler`).
* In batch 2, batch 3 and the 5-minute sustained bf16 run (≈ 15:00–15:34) it did **not** recur: step-time spread < 5%.
* I cannot say what triggered it (other GPU users on the laptop, power management, thermal accumulation). Treat it as a **risk of 3–5× slower runs**,
  not as the expected case. Untested mitigations: System Settings → Battery → "High Power" mode, keep on AC and lid open, `caffeinate -i` for long runs.
* Late in batch 1, swap use rose to ~3.6 GB when OOM-ing batches were attempted (memory pressure from 19+ GB footprints); I stopped there. Swap remained ~2.2 GB afterwards (system-wide; not mine to clear).

## 5. EXTRAPOLATION (not a measurement)

Arithmetic: hours per epoch = audio hours ÷ (audio-s per wall-s). Assumes the measured per-step rate holds over an epoch, ignores data loading,
bucketing/padding waste, validation, checkpointing, and assumes the batch mix of 5–20 s utterances behaves like the uniform batches measured. Rates are from §2.

**Dataset anchor (claim by the dataset card, not measured by me):** `prathoshap/sushrota-sanskrit-asr-data` README — train split
**6,438 clips / 17.4 hours** (scholar 2,139 / 6.06 h; recitation corpus 2,504 / 7.59 h; TTS-aug 637 / 2.00 h; flywheel in-the-wild 1,158 / 1.73 h);
`in_the_wild_test` 327 clips / ~2 h. (The Su-śrotā model card repeats 17.37 h / 6,438 utterances.) **So the real dataset is ~6× smaller than "100 hours".**

| scenario (rate used) | hours per epoch per 100 h audio | minutes per epoch on 17.4 h | hours for 30 epochs of 17.4 h |
|---|---|---|---|
| MPS bf16, steady (167 audio-s/s, 5-min measured) | 0.60 | 6.2 | 3.1 |
| MPS fp32, steady (97 audio-s/s) | 1.03 | 10.7 | 5.4 |
| MPS fp32 in the *throttled* regime (25.7 audio-s/s, batch-1 mean) | 3.9 | 40.6 | 20.3 |
| MPS fp32 worst measured (12.0, 3×20 in batch 1) | 8.3 | 86.8 | 43.4 |
| CPU fp32 (14.2) | 7.0 | 73.4 | 36.7 |

("30 epochs" is an arbitrary illustration, not a recommendation of how many epochs fine-tuning needs; scale linearly.) Adding, say,
10 h of own recordings later adds 10 × (0.36 min bf16 / 0.62 min fp32) = ~3.6–6.2 min per epoch, i.e. about +58% on the 17.4 h figures.

### Local vs cloud RTX 4090 / A100

**Prices are third-party snapshots, not verified live, not measured by me.** The ranges in the task brief match web-search snippets I saw on 2026-10-24
from comparison sites: RTX 4090 about $0.34/h (RunPod community) to $0.89/h (cheapest secure on-demand listed by [gpuperhour.com](https://gpuperhour.com/)),
A100 80 GB about $1.19–1.79/h (RunPod; see also [hostinger.com cloud-GPU pricing](https://www.hostinger.com/tutorials/cloud-gpu-pricing/) and
[spheron.network comparison](https://www.spheron.network/blog/runpod-vs-vastai-2026/)); marketplace listings (Vast.ai) quote lower, interruptible, and one
review the snippets cite says real cost runs 20–40% above listed. Sources conflict; check live pages.

**I have no measurement of a 4090 or A100 running this model**, so a break-even in hours cannot be stated honestly. What can be stated:

* Mac incremental cash cost ≈ $0 (hardware already owned; electricity not measured). So there is **no dollar break-even in the cloud's favour** at this scale; the cloud buys *time*, not money.
* If a cloud GPU were S× faster than this Mac's bf16 rate (S is **unknown**; hypothetical): the 30-epoch/17.4 h illustration (3.1 h on the Mac) would take 3.1/S h and cost price × 3.1/S.
  Illustrative only: S = 3 on a 4090 → ~1.0 h → $0.35–0.92; S = 4 on an A100 → ~0.8 h → $0.92–1.39.
  Cost per hour of waiting saved = price ÷ (S − 1) (S = 3, 4090: $0.17–0.45 per hour saved).
* Cheapest way to replace the unknown S with a measurement: rent a 4090 for ~1 h (≈ $0.34–0.89) and run
  `bench_train_step.py --device cuda …` (the `cuda` path is **written but untested** — no CUDA on this machine; NeMo/torch must be installed there).
* Non-cost factors: uploading anything to a cloud host needs the data's consent scope to allow it (public CC BY 4.0 data: fine; the owner's future consented adult recordings: check the consent wording first; never child audio);
  CUDA environment set-up time; the laptop stays free for other work.

## 6. Recommendation (judgement, based on the above)

1. **Fine-tune locally on the Mac for the Path B dataset size (17.4 h + a few tens of hours of own audio).** Per-epoch cost is single-digit to low-tens of minutes in steady
   conditions; a whole experiment is hours, not days; and there is no cloud bill, no data-transfer/consent question. 
2. Use batches of **≈ 120–240 s of audio** with **bf16 or fp16 autocast** (fp32 cannot fit 240 s; its ceiling here is ~160 s), bucketed by length (5–15 s utterances; long utterances are disproportionately slow and memory-hungry).
3. **Before relying on low precision, run a short convergence comparison** (fp32 vs fp16+GradScaler vs bf16 on the same small subset) — §1 shows single-batch gradient differences of 7.7% (fp16) and 30% (bf16) vs fp32, and §3 notes NeMo's fp32-protected blocks are likely inactive on MPS. This is a validation step for step 5, not yet done.
4. Plan for the **throttling risk** (3–5× slower for stretches): checkpoint often, keep on AC, try High Power mode; if turnaround becomes a problem, or if the training set grows to hundreds of hours, **then** measure a rented 4090 (≈ $1 test) and decide with real numbers.
5. Don't use CPU for training (≈ 12× slower than bf16 on MPS; CPU bf16 autocast is unusable at 0.37 audio-s/s).

Not tested here: convergence/WER after fine-tuning; multi-hour thermal behaviour (longest run 5 min); gradient accumulation / mixed-length bucketing; an actual NeMo `Trainer` pipeline with dataloader workers; the default (higher) MPS watermark; bf16 on CPU beyond 2 steps; anything on CUDA.
