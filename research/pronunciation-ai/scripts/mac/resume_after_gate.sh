#!/bin/sh
# Resume the AI4Bharat baseline once the owner has (1) accepted the HF gate in a browser and
# (2) run `source ~/SlokaSteps/ml/env.sh && hf auth login`.
#   usage:  sh resume_after_gate.sh
# Downloads ONLY the single .nemo (~523 MB) into ml/models/ai4bharat_sa, then runs the same
# 16-clip + P4/P5 evaluation through the generic CTC-only loader. Never prints or stores a token.
set -eu
. "$HOME/SlokaSteps/ml/env.sh"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO=ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large
FILE=indicconformer_stt_sa_hybrid_rnnt_large.nemo
hf auth whoami >/dev/null 2>&1 || { echo "[blocked] not logged in: run  source ~/SlokaSteps/ml/env.sh && hf auth login"; exit 2; }
hf download "$REPO" "$FILE" README.md --local-dir "$SS_ML/models/ai4bharat_sa"
cd "$SS_ML"
python -I "$HERE/safe_extract_nemo.py" "$SS_ML/models/ai4bharat_sa/$FILE"
python "$HERE/ctc_only_generic.py" "$SS_ML/models/ai4bharat_sa/$FILE" | tee results/ai4bharat_sa_layout.txt
python "$HERE/run_model_eval.py" --ml-root "$SS_ML" --nemo "models/ai4bharat_sa/$FILE" --label ai4bharat_sa \
  2>&1 | tee results/eval_ai4bharat_sa.log
