# 12 — Mac ML environment (Step 2 of the fine-tuning plan)

_Dated 2026-10-24. Research-analyst. Everything below was done by running it on this machine
(Apple M5 Pro MacBook, 24 GB unified memory, macOS 26.6). Nothing is quoted from elsewhere unless labelled._

## Verdict box

| | |
|---|---|
| **What I set out to test** | Can this Mac host the whole Su-śrotā / IndicConformer toolchain (torch with MPS, stock NeMo ASR, HF hub) inside ONE deletable folder, and does the earlier NeMo-free "CTC-only reconstruction" still work on Mac? |
| **What I actually did** | Installed uv + uv-managed Python 3.11 + a venv with torch/NeMo/etc. entirely under `~/SlokaSteps/ml`, verified imports, a real MPS op, and a full model load + decode on MPS and CPU. |
| **What I concluded** | **Yes, it works.** torch sees MPS, `import nemo.collections.asr` works with stock NeMo 3.0.0, and the CTC-only reconstruction loads the Su-śrotā checkpoint with zero missing / zero unexpected keys. MPS inference decodes **16/16 held-out clips identically to CPU** (verified, see 14). NeMo's `restore_from()` on the full hybrid checkpoint is still NOT used (known fork-only kwargs, see `09`); the CTC-only path remains the way forward on Mac and is what every script here uses. |

## Layout (all under `/Users/bodas/SlokaSteps/ml`, sourceable via `env.sh`)

| path | content | size now |
|---|---|---|
| `bin/` | `uv` 0.13.5 (+`uvx`, `python3.11` shim) | 27 MB |
| `python/` | uv-managed CPython 3.11.17 | 77 MB |
| `uv-cache/` | uv package cache | 1.4 GB (safe to delete, re-downloads on reinstall) |
| `.venv/` | torch, NeMo, etc. | 1.5 GB |
| `hf/` | `HF_HOME` (token will land here after `hf auth login`) | ~0 |
| `torch-cache/`, `cache/` | `TORCH_HOME`; numba, matplotlib, NeMo, pip, triton, tmp, pycache | 155 MB |
| `models/` | Su-śrotā v13b `.nemo` + extraction, dataset test parquet | 1.0 GB |
| `clips/` | 16 exact held-out clips + manifests + 16-clip alternate sample + hard-negative wavs | 7 MB |
| `results/` | all JSON/logs produced by the scripts | < 1 MB |
| `env.sh` | exports every env var + PATH; HF login instructions in its header | — |

**Total `du -sh ~/SlokaSteps/ml` = 4.3 GB** (measured at the end of the session; 1.4 GB of that is the safe-to-delete uv cache).

## Exact versions installed (from `results/pip_freeze.txt`, `uv pip freeze`)

Python 3.11.17 · torch **2.14.1** · torchaudio 2.11.0 · nemo-toolkit **3.0.0** · pytorch-lightning 2.6.6 ·
transformers 5.20.2 · huggingface-hub **2.3.0** · numpy 2.4.6 · soundfile 0.14.0 · librosa 0.11.0 ·
numba 0.68.0 · sentencepiece 0.2.2 · omegaconf 2.3.0 · hydra-core 1.3.2 · lhotse 1.33.0 · jiwer 4.0.0 ·
onnx 1.23.2 · onnxruntime 1.31.0 · pandas 3.1.0 · pyarrow 26.0.0 · scipy 1.17.1. (148 packages total.)

Differences vs the Windows run in `09`: Python 3.11.17 (was 3.11.9), **torch 2.14.1 (was 2.13.0+cpu; now includes MPS)**,
huggingface_hub 2.3.0 (was 1.29.0), transformers 5.20.2 (was 5.16.1). NeMo is the same 3.0.0.

## Verification (verified by running)

```
python 3.11.17  torch 2.14.1
mps built True  available True
mps matmul sum -18365.75          # tiny op on device "mps" worked
nemo 3.0.0 ; nemo.collections.asr.models.EncDecCTCModelBPE imports
```

* **Hugging Face CLI:** with huggingface_hub 2.3.0 the command is **`hf`** (`hf auth login`, `hf auth whoami`,
  `hf download`). `huggingface-cli` is NOT installed. Verified with `hf auth --help`.
* **CTC-only reconstruction on Mac:** `scripts/mac/ctc_only_generic.py` (new, generalises `load_susrota_ctc.py`) loads
  the Su-śrotā v13b checkpoint with `strict=True` load → 0 missing / 0 unexpected keys; 118,001,153 parameters; derived
  Sanskrit slice = offset 4096, width 256, blank 5632 (equal to the model card's constants). Cold load 3.5–8.7 s.
* **MPS correctness gate** (`scripts/mac/mps_vs_cpu_correctness.py`, results in `results/mps_vs_cpu_correctness.json`):
  fp32 MPS vs CPU on 4 real clips with real transcripts: CTC loss relative difference 3.3e-6, gradient relative L2
  difference 2.0e-4, gradient cosine 0.99999998; MPS inference greedy decode identical to CPU on 16/16 clips.
  (Autocast numbers are in `14`.)

## Things that surprised me / things to know

1. **Stray files outside `ml/`.** The uv installer wrote a receipt `~/.config/uv/uv-receipt.json`, and `uv python install` made a
   `~/.local/bin/python3.11` symlink. I deleted both (and the then-empty `~/.config` and `~/.local/bin` directories I had just
   caused to be created) and set `UV_PYTHON_BIN_DIR` in `env.sh` so it does not recur. One stray remains that I cannot
   redirect: **`~/.lhotse/tools/`** — an empty directory that `lhotse` (a NeMo dependency) creates on import, hard-coded to
   `Path.home()`. It is empty and safe to delete. No shell profile or other file in `~` was edited.
2. **No ffmpeg needed.** The dataset audio is already 16 kHz WAV; reading is via soundfile. No ffmpeg was fetched.
3. **Downloads are untrusted.** `scripts/mac/safe_extract_nemo.py` extracts `.nemo` tars with `tarfile` filter `"data"`
   (blocks path traversal); `torch.load(..., weights_only=True)` is used everywhere. The older `load_susrota_ctc.py` extracts
   unfiltered, so I pre-extract with the safe script and its own cache check then skips the unfiltered path (no repo script edited).
4. **HF warnings:** unauthenticated downloads work for ungated repos (rate-limited); the AI4Bharat model needs the gate + login (see `13`).

## Reproduce

```sh
source ~/SlokaSteps/ml/env.sh
python -c "import torch;print(torch.__version__, torch.backends.mps.is_available())"
```
Rebuild from scratch: install uv with `UV_INSTALL_DIR=$ML/bin UV_NO_MODIFY_PATH=1`, `uv python install 3.11`,
`uv venv --python 3.11 $ML/.venv`, then `uv pip install "nemo_toolkit[asr]" torchaudio huggingface_hub soundfile jiwer onnx onnxruntime pandas pyarrow`
(all with the env vars from `env.sh` set).
