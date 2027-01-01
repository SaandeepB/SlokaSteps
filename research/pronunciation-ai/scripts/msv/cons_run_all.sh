#!/bin/zsh
# Re-run the whole consonant/juncture analysis. Logs go to MSV/analysis/consonants/logs (private).
source /Users/bodas/SlokaSteps/ml/env.sh
D=$(dirname "$0"); L=/Users/bodas/SlokaSteps/ml/msv/analysis/consonants/logs; mkdir -p $L
for s in cons_01_inventory cons_02_features cons_03_profiles cons_04_stops cons_05_stops_stats cons_06_breathy cons_07_sibilants cons_08_sibilants_stats cons_09_place cons_10_asr_hints cons_11_closures cons_12_approximants cons_13_jna_hcl cons_14_junctures cons_15_hint_check; do
  echo "== $s"; python -I $D/$s.py > $L/$s.log 2>&1 || echo "FAILED $s"
done
