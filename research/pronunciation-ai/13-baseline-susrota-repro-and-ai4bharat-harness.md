# 13 — Su-śrotā baseline reproduced on Mac, and the AI4Bharat harness (Step 3)

_Dated 2026-10-24. Research-analyst. All Su-śrotā numbers below were measured by running the scripts on this Mac.
Everything about the AI4Bharat model is **blocked on the owner's HF gate** — no number for it exists._

## Verdict box

| | |
|---|---|
| **What I set out to test** | (a) Do the earlier Windows measurements in `10` reproduce on macOS/arm64 with a newer torch? (b) Is the identical evaluation ready to run on `ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large` the moment the gate is accepted? |
| **What I actually did** | Re-acquired the 16 held-out clips from the CC BY 4.0 parquet (only the 57 MB test split, not the dataset), downloaded the Su-śrotā v13b weights (local evaluation only), re-ran the held-out decode + P4a/P4b/P5 on CPU, diffed against the committed Windows JSONs, and wrote + dry-ran a generic harness. |
| **What I concluded** | **Exact reproduction.** 16/16 hypotheses character-identical to the Windows run; mean CER/WER/SN-WER identical to full double precision; every P4/P5 tally and decode string identical. **Two problems found in the *old* scripts/report (not in the model):** (1) `extract_held_out_clips.py` is not reproducible — on re-run it selected a *different* 10 of the 16 clips (unstable sort over tied durations); I re-extracted the exact original clips by filename instead. (2) Report `10`'s "median CER 3.85%" is wrong; the median of its own committed data is 2.99%. **AI4Bharat harness is ready and dry-run-verified on the Su-śrotā file; the download returns "requires approval" until the owner accepts the gate.** |

## 1. Re-acquiring the 16 clips — and a reproducibility bug

`scripts/extract_held_out_clips.py` (unmodified) was run first. It wrote a manifest that differs from the committed
`scripts/clips/held_out_manifest.json` in **10 of 16 entries** (clip ids 02–09, 11, 14: different text and different
source audio filename, same rounded duration). Cause, verified: the `duration` column is heavily tied (327 clips,
109 distinct values) and `DataFrame.sort_values("duration")` is an unstable sort, so tied clips come out in a
platform/pandas-version-dependent order. The old manifest's `orig_parquet_row` is also a position in the *sorted* frame,
not a parquet row, so it could not be used to look clips up.

The dataset itself is unchanged: all 16 original `audio.path` filenames are present, with identical text and duration.
New script `scripts/mac/extract_exact_held_out_clips.py` selects by filename and asserts text + duration match the
original manifest. The 16 original clips are in `ml/clips/held_out/`. The accidental second sample (10 different clips + 6 shared)
is kept as a bonus: `ml/clips/alt_tiebreak_sample_*`.

## 2. Su-śrotā v13b weights (local evaluation only)

Downloaded `sushrota_sanskrit_asr_v13b.nemo` (523,192,320 bytes) from `huggingface.co/prathoshap/sushrota-sanskrit-asr`
(repo sha `5452d080…`, not gated, last modified 2026-08-28). Licence re-checked today: **still no `license:` field** in the
repo tags/front-matter; the card's only licence text is _"Finetuned from AI4Bharat's IndicConformer — please observe the base
model's license terms."_ Unchanged from `06`. Used for local comparison only; never ship.

## 3. Reproduction results (CPU, torch 2.14.1, NeMo 3.0.0, macOS arm64)

Script: `scripts/mac/run_baseline_repro.py` (imports the original functions unchanged; writes to `ml/results/`, never
overwrites the committed Windows JSONs). Raw output: `ml/results/baseline_susrota_exact16.json` (+ `.log`).

| quantity | Windows run (committed JSON) | Mac run (measured today) |
|---|---|---|
| clips with character-identical hypothesis | — | **16 / 16** |
| mean CER / WER / SN-WER (16 clips) | 5.3413% / 37.798% / 33.433% | 5.3413% / 37.798% / 33.433% (identical to all stored digits) |
| P4a aksharas: correct / incorrect / unclear | 220 / 6 / 58 (n=284) | 220 / 6 / 58 |
| P4a "incorrect" examples | 6 listed | identical list |
| P4b corrupted positions: correct / incorrect / unclear | 0 / 65 / 7 | 0 / 65 / 7 |
| P4b untouched positions: correct / incorrect / unclear | 161 / 7 / 44 | 161 / 7 / 44 |
| P5 silence | 0 / 4 / 28 | 0 / 4 / 28 |
| P5 white noise | 2 / 4 / 26 | 2 / 4 / 26 (the 2 chance "correct" hits reproduce) |
| P5 wrong sloka | 0 / 32 / 0 | 0 / 32 / 0 (100% false `incorrect`) |
| P5 truncated (15%) | 8 / 1 / 55 | 8 / 1 / 55 |
| P5 decode strings (all four) | — | identical |

**Differences: none.** (Caveat: same checkpoint, same audio, deterministic greedy decode — bit-exactness across OS/torch
versions is plausible but not guaranteed in general; here it held.) All the caveats of `10` stand unchanged: 16 clips, from
the dataset that trained the model, technique-viability evidence only. The S10 finding (wrong-sloka → 100% false `incorrect`,
zero abstention) is re-confirmed on a second platform.

**Erratum to `10`:** it states "median 3.85%". The committed per-clip CERs (sorted) are
`0,0,0,0,0,0,0,0.0213,0.0385,0.0519,0.0556,0.0571,0.06,0.0882,0.1111,0.371`; the median of 16 values is the mean of the 8th
and 9th = **2.99%** (3.85% is the 9th value alone). Mean 5.34% and outlier-excluded mean 3.22% in `10` are correct.

### Bonus: the alternate 16-clip sample (10 different clips + 6 shared)

Same code, `ml/results/baseline_susrota_alt16.json`. Measured: mean CER **5.69%**, mean WER 41.7%, SN-WER (proxy) 23.6%,
median CER 0.0%; P4a n=252 aksharas: 210 correct / **6 incorrect (2.38%)** / 36 unclear; P4b caught 100% (64 corrupted
positions: 0 correct / 60 incorrect / 4 unclear), untouched false-`incorrect` 2.13% (188 positions). P5 tallies identical
to above because they use the same synthetic/shared clips. This is a second tiny sample, not an independent test set
(same split, same model), but it shows the headline numbers (CER ≈ 5%, proxy false-positive ≈ 2%) are not an artefact of
which tied clips were picked.

## 4. AI4Bharat model — what is known without the gate

Fetched today from the public (ungated) metadata and README:

* Repo `ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large` (also resolves as `…_hybrid_rnnt_large`, the id used in the card's
  snippet): `gated: auto`, last modified 2024-11-04, tags include `license:mit`. Licence **quoted from the repo README
  front-matter: `license: mit`**. Only the repo-level licence is stated; the card says nothing separate about weights vs.
  training data (training data is not described at all) — that is a gap to record, not an assumption to fill.
* One file: `indicconformer_stt_sa_hybrid_rnnt_large.nemo`, **523,192,320 bytes — byte-for-byte the same size as both Su-śrotā
  checkpoints.** *Inference (not verified):* same architecture and vocabulary layout (22-language aggregate tokenizer, 5,633
  outputs). The Su-śrotā card itself says it is "an aggregate multilingual IndicConformer" fine-tune.
* Card claims: "conformer-Large … 120M parameters as the encoder … 17 conformer blocks with 512 as the model dimension" —
  matches the Su-śrotā config measured in `09`. The card says to use the **AI4Bharat NeMo fork**
  (`github.com/AI4Bharat/NeMo`, branch `nemo-v2`; GitHub API today reports it Apache-2.0, last push 2025-06-05) and decode with
  `model.cur_decoder = "ctc"` + `language_id='sa'`. That fork is where `multisoftmax` / `joint.multilingual` come from
  (read in its source, not copied): its CTC head selects the language's column subset, then applies `log_softmax`.
  This confirms report `09`'s fork hypothesis.
* **Gate attempt:** `hf download ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large …` unauthenticated →
  `Error: Access denied. Model '…' requires approval.` (expected). **Blocked on the owner.**

## 5. The harness (ready; dry-run-verified)

Files in `research/pronunciation-ai/scripts/mac/`:

| file | role |
|---|---|
| `safe_extract_nemo.py` | safe `.nemo` extraction (tar filter `data`) |
| `ctc_only_generic.py` | generic CTC-only reconstruction: reads the checkpoint's own `model_config.yaml` (preprocessor, encoder, tokenizer), detects aggregate vs monolingual tokenizer and hybrid vs pure-CTC layout, strips fork-only kwargs, requires zero missing/unexpected keys, **derives** Sanskrit offset/width/blank from the loaded model instead of hard-coding, reports whether they equal the Su-śrotā card's 4096/256/5632 |
| `run_model_eval.py` | the identical evaluation (same `common_text.py` normalisation, same `verify_against_text.py` consensus/abstain, same P4/P5 code) for any `.nemo`, diffed against a baseline JSON |
| `resume_after_gate.sh` | one command: checks login, downloads only the single `.nemo`, safe-extracts, prints layout, runs the evaluation |

**Dry run:** the whole `run_model_eval.py` pipeline on the Su-śrotā file reproduces `baseline_susrota_exact16.json` exactly
(16/16 identical hypotheses, all P4/P5 tallies equal; `ml/results/eval_susrota_via_generic_loader.json`). So the loader/eval
code path is verified; only the AI4Bharat weights are missing. If the AI4Bharat `.nemo` has a different layout the loader
fails loudly with the specific mismatch rather than guessing.

**To resume (owner):**
```sh
# 1. browser: accept the gate at https://huggingface.co/ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large
# 2. create a READ token at https://huggingface.co/settings/tokens
source ~/SlokaSteps/ml/env.sh && hf auth login        # token is stored under ~/SlokaSteps/ml/hf
sh /Users/bodas/conductor/workspaces/slokasteps/cambridge/research/pronunciation-ai/scripts/mac/resume_after_gate.sh
```
(~523 MB download, ~1–2 min of compute. Results land in `ml/results/eval_ai4bharat_sa.json`.)

**What the result will and will not tell us:** the base model has *not* been fine-tuned on chant, so expect it to look worse
than Su-śrotā (the Su-śrotā card claims large in-the-wild gains from fine-tuning — a claim, not measured by us). The
comparison is the "before" number for Path B. The CTC-only reconstruction drops the RNNT half, so any RNNT-decoder result from
the base model is out of scope.

## 6. Design note for step 5 (not a result)

In the fork source the CTC head masks the logits to the language's columns before `log_softmax`. For fine-tuning, the CTC loss
should therefore be computed on the sliced 257-way head (blank + Sanskrit 256) with targets = Sanskrit sub-token id + 1,
consistent with how the head is decoded. `bench_train_step.py` (see `14`) is built that way. Exact target-id conventions in
the fork's training data loader were not traced and should be confirmed before step 5.
