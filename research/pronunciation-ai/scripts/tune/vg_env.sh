#!/bin/sh
# vg_env.sh -- run one command in the minimal environment used for the Vagdhenu-on-Mac study
# (research/pronunciation-ai/24-vagdhenu-on-mac-feasibility.md).
#
#   sh vg_env.sh python some_script.py ...          # private venv, offline, no keys
#   VG_ONLINE=1 sh vg_env.sh python vg_download_weights.py   # the only step that needs the network
#   VG_SHARED=1 sh vg_env.sh python vg_measure.py   # shared ml/.venv (read-only use: NeMo, parselmouth)
#
# Why a wrapper: third-party code is executed here, so the environment is rebuilt from nothing
# (env -i). No API key, no Hugging Face token and no shell profile variable reaches the process.
# HF_HUB_OFFLINE=1 unless VG_ONLINE=1, so a render cannot reach the network through huggingface_hub.
ML="${HOME}/SlokaSteps/ml"
VG="${ML}/tune/vagdhenu"
mkdir -p "${VG}/cache/tmp" "${VG}/cache/pycache" "${VG}/cache/mpl" "${VG}/cache/numba"
if [ "${VG_SHARED:-0}" = "1" ]; then VENV="${ML}/.venv"; else VENV="${VG}/.venv"; fi
if [ "${VG_ONLINE:-0}" = "1" ]; then OFFLINE=0; else OFFLINE=1; fi
exec env -i \
  HOME="${HOME}" USER="${USER:-user}" LANG="en_US.UTF-8" LC_ALL="en_US.UTF-8" \
  PATH="${VENV}/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
  VG_ROOT="${VG}" SS_ML="${ML}" \
  HF_HOME="${ML}/hf" HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_OFFLINE="${OFFLINE}" TRANSFORMERS_OFFLINE="${OFFLINE}" \
  TORCH_HOME="${ML}/torch-cache" \
  NEMO_CACHE_DIR="${ML}/cache/nemo" \
  XDG_CACHE_HOME="${VG}/cache" MPLCONFIGDIR="${VG}/cache/mpl" NUMBA_CACHE_DIR="${VG}/cache/numba" \
  PYTHONPYCACHEPREFIX="${VG}/cache/pycache" TMPDIR="${VG}/cache/tmp" \
  PYTHONUTF8=1 TOKENIZERS_PARALLELISM=false \
  ${VG_EXTRA_ENV:-} \
  "$@"
