# SUMMARY — pronunciation-AI research (read this first)

_Updated 2026-10-24. Detail lives in `00-INDEX.md` and reports `01`–`14`. Rule throughout: every number was measured by running a named script,
or is labelled a quoted claim (with source), or is labelled an extrapolation._

## Where we are
Plan "Path B": fine-tune AI4Bharat's MIT-licensed `ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large` on the CC BY 4.0 dataset
`prathoshap/sushrota-sanskrit-asr-data` (+ later our own consented adult recordings). Su-śrotā weights are for local comparison only, never shipped.
Never copy code from `github.com/prathoshap/sushrota-sanskrit-asr` (no licence).

## Settled (measured)
* ML environment on the Mac works, all inside `~/SlokaSteps/ml` (`12`).
* The earlier Windows Su-śrotā measurements **reproduce exactly** on macOS (16/16 identical decodes; same CER 5.34%, proxy false-positive 2.1%, wrong-sloka = 100% false `incorrect`) (`13`).
* Local fine-tuning of the ~118M-parameter Conformer-CTC is **practical**: 85–97 (fp32) to 110–173 (bf16/fp16) audio-seconds per wall-second on MPS, 14 on CPU; no CPU fallbacks (`14`). Extrapolated (not measured): ~6–11 min per epoch on the real 17.4 h dataset.
* Licence facts re-checked today: AI4Bharat repo front-matter `license: mit` (gated "auto"); Su-śrotā weights still carry no `license:` field; dataset `license: cc-by-4.0`; AI4Bharat NeMo fork Apache-2.0 per GitHub API.

## Blocked
* **AI4Bharat base-model baseline** — blocked on the owner: accept the HF gate in a browser, then `source ~/SlokaSteps/ml/env.sh && hf auth login`, then
  `sh research/pronunciation-ai/scripts/mac/resume_after_gate.sh` (harness already dry-run-verified on the Su-śrotā file).
* Product-accuracy numbers on children's voices — no consented child corpus exists (D1; unchanged).
* A real cloud-GPU speed number (4090/A100) — never measured; ~1 h rental of a 4090 running `bench_train_step.py --device cuda` (path written, untested) would settle it.
* Convergence/quality of bf16/fp16 fine-tuning — not tested (single-batch gradients differ 7.7% fp16 / 30% bf16 from fp32).

## Open decisions (owner)
Local vs cloud for step 5 (recommendation in `14` §6: local, bf16/fp16, 120–240 s batches, validate low precision first); D1/D5/D6/D7 from `00-INDEX.md` unchanged;
D7 (coverage gate before per-akṣara scoring) is re-confirmed on a second platform.

## Known defects in earlier material
`extract_held_out_clips.py` is not reproducible (use `scripts/mac/extract_exact_held_out_clips.py`); `10` quotes median CER 3.85%, true median of its data is 2.99%.
