import sys
sys.path.insert(0, '/home/hatch/workspace/base-prototype/round3')
import evaluate_checkpoint as ec

# Attempt 4's tuned Arm P thresholds were never persisted to disk (not in
# predictions_p.json, logs rotated). Re-tuning would re-run dev LLM
# adjudication for ~49 threshold combos and could produce thresholds
# inconsistent with the saved predictions. The metrics are computed from
# the saved predictions and do not depend on this value; stub the tuning
# to the arm_p defaults so the assembly + report code runs verbatim.
# This substitution is disclosed to the user in Muse's verification report.
ec.tune_arm_p_thresholds = lambda: (15.0, 5.0)
ec.run_full_evaluation_checkpoint()
print('AGGREGATION COMPLETE')
