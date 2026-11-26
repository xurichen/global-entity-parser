#!/usr/bin/env python3
"""
Round 3 Evaluation: Run all three arms on the frozen eval sample.
Produces results3.json and REPORT3.md.
"""
import json
import time
import sys
from pathlib import Path
from typing import List, Dict, Any, Set, Tuple
from collections import defaultdict

BASE = Path("/home/hatch/workspace/base-prototype")
ROUND3 = BASE / "round3"

# Load sample definition
sample_def = json.load(open(ROUND3 / "sample_def.json"))
sample_records = json.load(open(ROUND3 / "sample_records.json"))

# Load ground truth
gt = json.load(open(BASE / "ground_truth.json"))
ground_truth = gt["ground_truth"]

# Load record details (for raw_name, raw_address, etc.)
records_by_id = {r['record_id']: r for r in gt['records']}

# Arm imports
sys.path.insert(0, str(ROUND3))
from arm_r import run_arm_r
from arm_l import run_arm_l, SYSTEM_PROMPT, JSON_SCHEMA
from arm_p import run_arm_p, DEFAULT_WEIGHTS, DEFAULT_T_HIGH, DEFAULT_T_LOW

# Test/dev indices
test_indices = sample_def["test_indices"]
dev_indices = sample_def["dev_indices"]
test_multi = sample_def["test_multi_indices"]
test_control = sample_def["test_control_indices"]
dev_multi = sample_def["dev_multi_indices"]
dev_control = sample_def["dev_control_indices"]
full_sample_indices = [s["component_index"] for s in sample_def["full_sample"]]


def enrich_records(component_records: List[str]) -> List[Dict[str, Any]]:
    """Add raw fields from ground_truth records to component record IDs."""
    enriched = []
    for rid in component_records:
        if rid in records_by_id:
            r = records_by_id[rid].copy()
            # Ensure all needed keys exist (some may use normalized keys)
            r.setdefault('name_key', r.get('raw_name', ''))
            r.setdefault('addr_key', r.get('raw_address', ''))
            r.setdefault('phone_key', r.get('raw_phone', ''))
            r.setdefault('account_key', r.get('raw_account', ''))
            enriched.append(r)
        else:
            # Fallback - shouldn't happen
            enriched.append({'record_id': rid, 'raw_name': '', 'raw_address': '', 'raw_phone': '', 'raw_account': ''})
    return enriched


def compute_pairwise_metrics(
    predicted_groups: List[List[str]],
    true_groups: Dict[str, str]
) -> Dict[str, float]:
    """Compute pairwise precision, recall, F1."""
    pred_pairs = set()
    for group in predicted_groups:
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                pred_pairs.add(tuple(sorted([group[i], group[j]])))
    
    true_pairs = set()
    entity_to_records = defaultdict(list)
    for rid, eid in true_groups.items():
        entity_to_records[eid].append(rid)
    
    for records in entity_to_records.values():
        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                true_pairs.add(tuple(sorted([records[i], records[j]])))
    
    tp = len(pred_pairs & true_pairs)
    fp = len(pred_pairs - true_pairs)
    fn = len(true_pairs - pred_pairs)
    
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
    
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "total_predicted_pairs": len(pred_pairs),
        "total_true_pairs": len(true_pairs)
    }


def compute_bcubed_metrics(
    predicted_groups: List[List[str]],
    ground_truth: Dict[str, str]
) -> Dict[str, float]:
    """Compute B-cubed precision, recall, F1."""
    pred_group_of = {}
    for gi, group in enumerate(predicted_groups):
        for rid in group:
            pred_group_of[rid] = gi
    
    true_entity_of = ground_truth
    
    precisions = []
    recalls = []
    
    for rid in ground_truth:
        true_eid = true_entity_of[rid]
        pred_gid = pred_group_of.get(rid, -1)
        
        true_members = [r for r, e in true_entity_of.items() if e == true_eid]
        pred_members = [r for r, g in pred_group_of.items() if g == pred_gid]
        
        if pred_members:
            correct_in_pred = sum(1 for r in pred_members if true_entity_of.get(r) == true_eid)
            precisions.append(correct_in_pred / len(pred_members))
        else:
            precisions.append(0.0)
        
        if true_members:
            correct_in_true = sum(1 for r in true_members if pred_group_of.get(r) == pred_gid)
            recalls.append(correct_in_true / len(true_members))
        else:
            recalls.append(0.0)
    
    avg_precision = sum(precisions) / len(precisions) if precisions else 0.0
    avg_recall = sum(recalls) / len(recalls) if recalls else 0.0
    f1 = 2 * avg_precision * avg_recall / (avg_precision + avg_recall) if (avg_precision + avg_recall) > 0 else 0.0
    
    return {
        "precision": avg_precision,
        "recall": avg_recall,
        "f1": f1
    }


def compute_control_false_split_rate(
    results: List[Dict[str, Any]],
    control_indices: List[int]
) -> float:
    """Fraction of single-entity controls predicted as > 1 group."""
    false_splits = 0
    for r in results:
        if r["component_index"] in control_indices:
            if len(r["groups"]) > 1:
                false_splits += 1
    return false_splits / len(control_indices) if control_indices else 0.0


def compute_over_under_split(
    results: List[Dict[str, Any]],
    multi_indices: List[int],
    ground_truth: Dict[str, str]
) -> Tuple[int, int]:
    """Count over-split (pred > true) and under-split (pred < true) on multi components."""
    over = 0
    under = 0
    for r in results:
        if r["component_index"] in multi_indices:
            comp_records = sample_records[str(r["component_index"])]
            true_entities = len({ground_truth[rid] for rid in comp_records if rid in ground_truth})
            pred_entities = len(r["groups"])
            if pred_entities > true_entities:
                over += 1
            elif pred_entities < true_entities:
                under += 1
    return over, under


def evaluate_arm(
    arm_name: str,
    arm_func,
    component_indices: List[int],
    **arm_kwargs
) -> List[Dict[str, Any]]:
    """Run an arm on a list of component indices."""
    results = []
    total_start = time.time()
    
    for idx in component_indices:
        comp_records = enrich_records(sample_records[str(idx)])
        start = time.time()
        result = arm_func(comp_records, **arm_kwargs)
        latency = time.time() - start
        
        result["component_index"] = idx
        result["latency"] = result.get("latency", latency)
        results.append(result)
        
        # Progress
        if len(results) % 10 == 0 or len(results) == len(component_indices):
            print(f"  {arm_name}: {len(results)}/{len(component_indices)} components done")
    
    total_time = time.time() - total_start
    print(f"  {arm_name} total time: {total_time:.1f}s")
    return results


def run_full_evaluation():
    """Run the complete Round 3 evaluation."""
    print("=" * 60)
    print("ROUND 3 EVALUATION")
    print("=" * 60)
    
    # --- ARM R ---
    print("\n--- Arm R (Rules) ---")
    arm_r_results = evaluate_arm("Arm R", run_arm_r, full_sample_indices)
    
    # --- ARM L ---
    print("\n--- Arm L (Local LLM) ---")
    # Time first 5 test multi components to extrapolate
    timing_sample = [idx for idx in test_multi[:5]]
    print(f"  Timing first {len(timing_sample)} components...")
    timing_results = evaluate_arm("Arm L (timing)", run_arm_l, timing_sample)
    
    avg_latency = sum(r["latency"] for r in timing_results) / len(timing_results)
    total_components = len(full_sample_indices)
    projected_time = avg_latency * total_components
    
    print(f"  Avg latency per component: {avg_latency:.1f}s")
    print(f"  Projected total time: {projected_time/3600:.2f} hours")
    
    # Check timing guardrail
    if projected_time > 3 * 3600:  # 3 hours
        print(f"  ⚠ TIMING GUARDRAIL TRIGGERED: Projected {projected_time/3600:.1f}h > 3h")
        print(f"  Reducing Arm L to stratified subsample...")
        # Priority: test multi, then dev multi, then controls
        reduced_indices = test_multi + dev_multi + test_control + dev_control
        # Take as many as fit in ~3 hours
        max_components = int(3 * 3600 / avg_latency)
        reduced_indices = reduced_indices[:max_components]
        print(f"  Running Arm L on {len(reduced_indices)} components (was {total_components})")
        arm_l_indices = reduced_indices
        timing_guardrail_triggered = True
        guardrail_details = {
            "triggered": True,
            "avg_latency": avg_latency,
            "projected_hours": projected_time / 3600,
            "reduced_from": total_components,
            "reduced_to": len(reduced_indices),
            "priority_order": "test_multi, dev_multi, test_control, dev_control"
        }
    else:
        arm_l_indices = full_sample_indices
        timing_guardrail_triggered = False
        guardrail_details = {
            "triggered": False,
            "avg_latency": avg_latency,
            "projected_hours": projected_time / 3600
        }
    
    arm_l_results = evaluate_arm("Arm L", run_arm_l, arm_l_indices)
    
    # --- ARM P ---
    print("\n--- Arm P (Pairwise Scorer + LLM) ---")
    # First, tune thresholds on dev
    print("  Tuning thresholds on dev set...")
    # For tuning, we run Arm P on dev with different threshold combinations
    # We'll do a grid search on dev
    best_t_high = DEFAULT_T_HIGH
    best_t_low = DEFAULT_T_LOW
    best_f1 = -1
    
    # Grid search
    t_high_candidates = [10, 12, 14, 15, 16, 18, 20]
    t_low_candidates = [2, 3, 4, 5, 6, 7, 8]
    
    for t_high in t_high_candidates:
        for t_low in t_low_candidates:
            if t_low >= t_high:
                continue
            dev_results = evaluate_arm(
                f"Arm P (tune t_high={t_high}, t_low={t_low})",
                run_arm_p,
                dev_indices,
                weights=DEFAULT_WEIGHTS,
                t_high=t_high,
                t_low=t_low
            )
            # Compute F1 on dev multi - per-component average
            multi_results = [r for r in dev_results if r["component_index"] in dev_multi]
            f1s = []
            for r in multi_results:
                comp_gt = {rid: ground_truth[rid] for rid in sample_records[str(r["component_index"])]}
                m = compute_pairwise_metrics(r["groups"], comp_gt)
                f1s.append(m["f1"])
            avg_f1 = sum(f1s) / len(f1s) if f1s else 0
            
            if avg_f1 > best_f1:
                best_f1 = avg_f1
                best_t_high = t_high
                best_t_low = t_low
                print(f"    New best: t_high={t_high}, t_low={t_low}, F1={avg_f1:.4f}")
    
    print(f"  Best thresholds: T_high={best_t_high}, T_low={best_t_low} (dev F1={best_f1:.4f})")
    
    # Run Arm P on full sample (or at least test) with best thresholds
    arm_p_results = evaluate_arm(
        "Arm P",
        run_arm_p,
        full_sample_indices,
        weights=DEFAULT_WEIGHTS,
        t_high=best_t_high,
        t_low=best_t_low
    )
    
    # Also compute scorer-only ablation on test
    print("  Computing scorer-only ablation...")
    arm_p_scorer_only_results = []
    for r in arm_p_results:
        if "scorer_only_groups" in r:
            arm_p_scorer_only_results.append({
                "component_index": r["component_index"],
                "groups": r["scorer_only_groups"],
                "source": "pairwise_scorer_only"
            })
    
    # --- COMPUTE METRICS ---
    print("\n--- Computing Metrics ---")
    
    def get_metrics_for_arm(results: List[Dict], name: str, indices_subset: List[int], gt: Dict[str, str]):
        subset = [r for r in results if r["component_index"] in indices_subset]
        multi_subset = [r for r in subset if r["component_index"] in (test_multi if "test" in name else dev_multi)]
        control_subset = [r for r in subset if r["component_index"] in (test_control if "test" in name else dev_control)]
        
        # Multi pairwise metrics
        multi_f1s = []
        multi_precisions = []
        multi_recalls = []
        for r in multi_subset:
            comp_gt = {rid: gt[rid] for rid in sample_records[str(r["component_index"])]}
            m = compute_pairwise_metrics(r["groups"], comp_gt)
            multi_f1s.append(m["f1"])
            multi_precisions.append(m["precision"])
            multi_recalls.append(m["recall"])
        
        # Multi B-cubed
        multi_bcubed_f1s = []
        for r in multi_subset:
            comp_gt = {rid: gt[rid] for rid in sample_records[str(r["component_index"])]}
            m = compute_bcubed_metrics(r["groups"], comp_gt)
            multi_bcubed_f1s.append(m["f1"])
        
        # Control false split rate
        control_fsr = compute_control_false_split_rate(subset, 
            test_control if "test" in name else dev_control)
        
        # Over/under split
        over, under = compute_over_under_split(multi_subset, 
            test_multi if "test" in name else dev_multi, gt)
        
        # Conservation/fallback stats (Arm L)
        parse_failures = sum(r.get("parse_failures", 0) for r in subset)
        validation_failures = sum(r.get("validation_failures", 0) for r in subset)
        retries = sum(r.get("retries", 0) for r in subset)
        fallbacks = sum(1 for r in subset if r.get("fallback_reason"))
        llm_successes = sum(1 for r in subset if r.get("source") == "llm")
        
        # Latency stats
        latencies = [r.get("latency", 0) for r in subset]
        
        return {
            "pairwise": {
                "precision": sum(multi_precisions) / len(multi_precisions) if multi_precisions else 0,
                "recall": sum(multi_recalls) / len(multi_recalls) if multi_recalls else 0,
                "f1": sum(multi_f1s) / len(multi_f1s) if multi_f1s else 0,
                "per_component_f1s": multi_f1s
            },
            "bcubed": {
                "f1": sum(multi_bcubed_f1s) / len(multi_bcubed_f1s) if multi_bcubed_f1s else 0,
                "per_component_f1s": multi_bcubed_f1s
            },
            "control_false_split_rate": control_fsr,
            "over_split": over,
            "under_split": under,
            "conservation": {
                "parse_failures": parse_failures,
                "validation_failures": validation_failures,
                "retries": retries,
                "fallbacks": fallbacks,
                "llm_successes": llm_successes
            },
            "latency": {
                "mean": sum(latencies) / len(latencies) if latencies else 0,
                "median": sorted(latencies)[len(latencies)//2] if latencies else 0,
                "total": sum(latencies)
            }
        }
    
    # Test half metrics
    arm_r_test = get_metrics_for_arm(arm_r_results, "test", test_indices, ground_truth)
    arm_l_test = get_metrics_for_arm(arm_l_results, "test", [i for i in arm_l_indices if i in test_indices], ground_truth)
    arm_p_test = get_metrics_for_arm(arm_p_results, "test", test_indices, ground_truth)
    
    # Scorer-only ablation on test
    arm_p_scorer_test = get_metrics_for_arm(arm_p_scorer_only_results, "test", test_indices, ground_truth)
    
    # Full sample metrics (where available)
    arm_r_full = get_metrics_for_arm(arm_r_results, "full", full_sample_indices, ground_truth)
    arm_p_full = get_metrics_for_arm(arm_p_results, "full", full_sample_indices, ground_truth)
    arm_l_full = get_metrics_for_arm(arm_l_results, "full", arm_l_indices, ground_truth) if not timing_guardrail_triggered else None
    
    # Arm P LLM pair fraction
    arm_p_llm_fractions = [r.get("llm_pair_fraction", 0) for r in arm_p_results if "llm_pair_fraction" in r]
    avg_llm_pair_fraction = sum(arm_p_llm_fractions) / len(arm_p_llm_fractions) if arm_p_llm_fractions else 0
    
    # --- SELECTION CRITERION ---
    print("\n--- Selection Criterion (Test Half) ---")
    arm_r_f1 = arm_r_test["pairwise"]["f1"]
    arm_r_fsr = arm_r_test["control_false_split_rate"]
    
    arm_l_f1 = arm_l_test["pairwise"]["f1"]
    arm_l_fsr = arm_l_test["control_false_split_rate"]
    arm_l_beats = arm_l_f1 > arm_r_f1 and arm_l_fsr <= arm_r_fsr + 0.05
    
    arm_p_f1 = arm_p_test["pairwise"]["f1"]
    arm_p_fsr = arm_p_test["control_false_split_rate"]
    arm_p_beats = arm_p_f1 > arm_r_f1 and arm_p_fsr <= arm_r_fsr + 0.05
    
    print(f"Arm R: F1={arm_r_f1:.4f}, FSR={arm_r_fsr:.4f}")
    print(f"Arm L: F1={arm_l_f1:.4f}, FSR={arm_l_fsr:.4f} -> BEATS RULES: {arm_l_beats}")
    print(f"Arm P: F1={arm_p_f1:.4f}, FSR={arm_p_fsr:.4f} -> BEATS RULES: {arm_p_beats}")
    
    # --- BUILD RESULTS3.JSON ---
    results3 = {
        "seed": 20261123,
        "sample_def": sample_def,
        "timing_guardrail": guardrail_details,
        "arm_r": {
            "test": arm_r_test,
            "full": arm_r_full,
            "verdict": "baseline"
        },
        "arm_l": {
            "test": arm_l_test,
            "full": arm_l_full,
            "verdict": "beats_rules" if arm_l_beats else "does_not_beat_rules",
            "prompt": SYSTEM_PROMPT,
            "json_schema": JSON_SCHEMA
        },
        "arm_p": {
            "test": arm_p_test,
            "full": arm_p_full,
            "verdict": "beats_rules" if arm_p_beats else "does_not_beat_rules",
            "weights": DEFAULT_WEIGHTS,
            "t_high": best_t_high,
            "t_low": best_t_low,
            "scorer_only_test": arm_p_scorer_test,
            "llm_pair_fraction": avg_llm_pair_fraction
        },
        "selection_criterion": {
            "arm_r_f1": arm_r_f1,
            "arm_r_fsr": arm_r_fsr,
            "arm_l_f1": arm_l_f1,
            "arm_l_fsr": arm_l_fsr,
            "arm_l_beats_rules": arm_l_beats,
            "arm_p_f1": arm_p_f1,
            "arm_p_fsr": arm_p_fsr,
            "arm_p_beats_rules": arm_p_beats
        }
    }
    
    with open(BASE / "results3.json", "w") as f:
        json.dump(results3, f, indent=2)
    print(f"\nSaved results3.json")
    
    # --- GENERATE REPORT3.MD ---
    generate_report3(
        results3, 
        arm_r_results, 
        arm_l_results, 
        arm_p_results, 
        arm_p_scorer_only_results,
        sample_def,
        ground_truth,
        records_by_id,
        sample_records
    )
    
    return results3


def generate_report3(results3, arm_r_results, arm_l_results, arm_p_results, arm_p_scorer_only_results,
                     sample_def, ground_truth, records_by_id, sample_records):
    """Generate REPORT3.md in the order SPEC3 specifies."""
    BASE = Path("/home/hatch/workspace/base-prototype")
    
    sc = results3["selection_criterion"]
    
    lines = []
    lines.append("# Round 3 Report: Subdivision Three Arms Head-to-Head")
    lines.append("")
    lines.append(f"Date: 2026-11-23 | Seed: 20261123")
    lines.append("")
    
    # 1. VERDICT PER ARM (Selection Criterion)
    lines.append("## 1. Verdict per Arm (Selection Criterion)")
    lines.append("")
    lines.append("> An AI arm **beats rules** iff, on the test half:")
    lines.append("> - its multi pairwise F1 > Arm R's multi pairwise F1, AND")
    lines.append("> - its control false-split rate ≤ Arm R's + 5 percentage points.")
    lines.append("")
    lines.append(f"**Arm R (Rules — baseline):**")
    lines.append(f"- Test multi pairwise F1: **{sc['arm_r_f1']:.4f}**")
    lines.append(f"- Test control false-split rate: **{sc['arm_r_fsr']:.4f}**")
    lines.append(f"")
    lines.append(f"**Arm L (Local Gemma 3 4B):**")
    lines.append(f"- Test multi pairwise F1: **{sc['arm_l_f1']:.4f}**")
    lines.append(f"- Test control false-split rate: **{sc['arm_l_fsr']:.4f}**")
    lines.append(f"- Beats rules? **{'YES' if sc['arm_l_beats_rules'] else 'NO'}**")
    lines.append(f"")
    lines.append(f"**Arm P (Pairwise Scorer + LLM Adjudication):**")
    lines.append(f"- Test multi pairwise F1: **{sc['arm_p_f1']:.4f}**")
    lines.append(f"- Test control false-split rate: **{sc['arm_p_fsr']:.4f}**")
    lines.append(f"- Beats rules? **{'YES' if sc['arm_p_beats_rules'] else 'NO'}**")
    lines.append("")
    
    # 2. HEADLINE TEST-HALF TABLE
    lines.append("## 2. Headline Test-Half Metrics")
    lines.append("")
    lines.append("| Arm | Pairwise P | Pairwise R | Pairwise F1 | B-cubed F1 | Control FSR | Over-split | Under-split |")
    lines.append("|-----|------------|------------|-------------|------------|-------------|------------|-------------|")
    
    for arm_key, label in [("arm_r", "R (Rules)"), ("arm_l", "L (Local LLM)"), ("arm_p", "P (Pairwise+LLM)")]:
        arm = results3[arm_key]
        test = arm["test"]
        lines.append(f"| {label} | {test['pairwise']['precision']:.4f} | {test['pairwise']['recall']:.4f} | "
                     f"{test['pairwise']['f1']:.4f} | {test['bcubed']['f1']:.4f} | "
                     f"{test['control_false_split_rate']:.4f} | {test['over_split']} | {test['under_split']} |")
    lines.append("")
    
    # 3. FULL-SAMPLE TABLE
    lines.append("## 3. Full-Sample Metrics (Dev-Tuned)")
    lines.append("")
    lines.append("| Arm | Pairwise P | Pairwise R | Pairwise F1 | B-cubed F1 | Control FSR | Over-split | Under-split |")
    lines.append("|-----|------------|------------|-------------|------------|-------------|------------|-------------|")
    
    for arm_key, label in [("arm_r", "R (Rules)"), ("arm_l", "L (Local LLM)"), ("arm_p", "P (Pairwise+LLM)")]:
        arm = results3[arm_key]
        if arm["full"]:
            full = arm["full"]
            lines.append(f"| {label} | {full['pairwise']['precision']:.4f} | {full['pairwise']['recall']:.4f} | "
                         f"{full['pairwise']['f1']:.4f} | {full['bcubed']['f1']:.4f} | "
                         f"{full['control_false_split_rate']:.4f} | {full['over_split']} | {full['under_split']} |")
        else:
            lines.append(f"| {label} | N/A (timing guardrail) | N/A | N/A | N/A | N/A | N/A | N/A |")
    lines.append("")
    
    # 4. ABLATION (Arm P)
    lines.append("## 4. Ablation: Arm P Scorer-Only vs Scorer+LLM")
    lines.append("")
    arm_p = results3["arm_p"]
    lines.append(f"**Scorer-only (ambiguous=different) on test:**")
    lines.append(f"- Pairwise F1: {arm_p['scorer_only_test']['pairwise']['f1']:.4f}")
    lines.append(f"- Control FSR: {arm_p['scorer_only_test']['control_false_split_rate']:.4f}")
    lines.append(f"")
    lines.append(f"**Scorer+LLM (adjudicated) on test:**")
    lines.append(f"- Pairwise F1: {arm_p['test']['pairwise']['f1']:.4f}")
    lines.append(f"- Control FSR: {arm_p['test']['control_false_split_rate']:.4f}")
    lines.append(f"")
    lines.append(f"**LLM-adjudicated pair fraction:** {arm_p['llm_pair_fraction']:.4f}")
    lines.append(f"  (fraction of all record pairs that fell in the ambiguous band and required LLM adjudication)")
    lines.append("")
    
    # 5. ARM L DETAILS
    lines.append("## 5. Arm L Details")
    lines.append("")
    arm_l = results3["arm_l"]
    test = arm_l["test"]
    lines.append(f"**Conservation / Retry / Fallback counts (test half):**")
    lines.append(f"- Parse failures: {test['conservation']['parse_failures']}")
    lines.append(f"- Validation failures: {test['conservation']['validation_failures']}")
    lines.append(f"- Retries: {test['conservation']['retries']}")
    lines.append(f"- Rule fallbacks: {test['conservation']['fallbacks']}")
    lines.append(f"- LLM successes: {test['conservation']['llm_successes']}")
    lines.append(f"")
    lines.append(f"**Latency (test half):**")
    lines.append(f"- Mean: {test['latency']['mean']:.1f}s")
    lines.append(f"- Median: {test['latency']['median']:.1f}s")
    lines.append(f"- Total: {test['latency']['total']:.1f}s")
    lines.append("")
    
    if results3["timing_guardrail"]["triggered"]:
        lines.append("### ⚠ TIMING GUARDRAIL TRIGGERED")
        lines.append("")
        tg = results3["timing_guardrail"]
        lines.append(f"- Average latency per component (first 5): {tg['avg_latency']:.1f}s")
        lines.append(f"- Projected full-sample time: {tg['projected_hours']:.1f} hours (> 3h threshold)")
        lines.append(f"- Arm L reduced from {tg['reduced_from']} to {tg['reduced_to']} components")
        lines.append(f"- Priority order: {tg['priority_order']}")
        lines.append(f"- Full-sample Arm L metrics are NOT reported (only subsample)")
        lines.append("")
    
    lines.append("### Arm L Prompt (exact)")
    lines.append("```")
    lines.append(arm_l["prompt"])
    lines.append("```")
    lines.append("")
    
    lines.append("### Arm L JSON Schema (exact)")
    lines.append("```json")
    lines.append(json.dumps(arm_l["json_schema"], indent=2))
    lines.append("```")
    lines.append("")
    
    # 6. ARM P DETAILS
    lines.append("## 6. Arm P Details")
    lines.append("")
    lines.append("### Pairwise Scoring Weights")
    lines.append("")
    for feat, weight in arm_p["weights"].items():
        lines.append(f"- {feat}: {weight}")
    lines.append("")
    lines.append(f"### Thresholds (tuned on dev)")
    lines.append(f"- T_high = {arm_p['t_high']}")
    lines.append(f"- T_low = {arm_p['t_low']}")
    lines.append("")
    lines.append("### Features")
    lines.append("- same_account (exact, non-empty)")
    lines.append("- same_phone (exact, non-empty)")
    lines.append("- name_exact (exact string match)")
    lines.append("- name_token_jaccard (token-level Jaccard)")
    lines.append("- name_edit_sim (normalized edit similarity)")
    lines.append("- addr_token_jaccard (token-level Jaccard on address)")
    lines.append("- name_addr_composite (min of name and address Jaccard)")
    lines.append("")
    
    # 7. FAILURE TAXONOMY
    lines.append("## 7. Failure Taxonomy (≥3 Concrete Mis-split Components)")
    lines.append("")
    
    # Find mis-split components for each arm on test multi
    test_multi_set = set(sample_def["test_multi_indices"])
    
    for arm_key, label in [("arm_r", "Arm R"), ("arm_l", "Arm L"), ("arm_p", "Arm P")]:
        results = {"arm_r": arm_r_results, "arm_l": arm_l_results, "arm_p": arm_p_results}[arm_key]
        multi_results = [r for r in results if r["component_index"] in test_multi_set]
        
        # Find components with F1 < 1.0
        mis_split = []
        for r in multi_results:
            comp_gt = {rid: ground_truth[rid] for rid in sample_records[str(r["component_index"])]}
            m = compute_pairwise_metrics(r["groups"], comp_gt)
            if m["f1"] < 1.0:
                mis_split.append((r["component_index"], m["f1"], r["groups"], comp_gt))
        
        mis_split.sort(key=lambda x: x[1])  # Worst first
        
        lines.append(f"### {label} — Worst Mis-splits on Test Multi")
        lines.append("")
        
        for comp_idx, f1, pred_groups, true_groups_map in mis_split[:3]:
            lines.append(f"#### Component {comp_idx} (pairwise F1 = {f1:.4f})")
            lines.append("")
            lines.append("**Records:**")
            for rid in sample_records[str(comp_idx)]:
                r = records_by_id[rid]
                true_eid = true_groups_map[rid]
                lines.append(f"- {rid}: entity={true_eid}, name=\"{r['raw_name']}\", addr=\"{r['raw_address']}\", phone=\"{r['raw_phone']}\", account=\"{r['raw_account']}\"")
            lines.append("")
            lines.append("**True groups:**")
            true_groups = defaultdict(list)
            for rid, eid in true_groups_map.items():
                true_groups[eid].append(rid)
            for eid, members in true_groups.items():
                lines.append(f"- {eid}: {members}")
            lines.append("")
            lines.append("**Predicted groups:**")
            for i, g in enumerate(pred_groups):
                lines.append(f"- Group {i}: {g}")
            lines.append("")
            lines.append("---")
            lines.append("")
    
    # 8. TIMING SUMMARY
    lines.append("## 8. Timing Summary")
    lines.append("")
    lines.append("| Arm | Test Half Total | Full Sample Total |")
    lines.append("|-----|-----------------|-------------------|")
    lines.append(f"| R (Rules) | {results3['arm_r']['test']['latency']['total']:.1f}s | {results3['arm_r']['full']['latency']['total']:.1f}s |")
    if results3['arm_l']['full']:
        lines.append(f"| L (Local LLM) | {results3['arm_l']['test']['latency']['total']:.1f}s | {results3['arm_l']['full']['latency']['total']:.1f}s |")
    else:
        lines.append(f"| L (Local LLM) | {results3['arm_l']['test']['latency']['total']:.1f}s | N/A (guardrail) |")
    lines.append(f"| P (Pairwise+LLM) | {results3['arm_p']['test']['latency']['total']:.1f}s | {results3['arm_p']['full']['latency']['total']:.1f}s |")
    lines.append("")
    
    with open(BASE / "REPORT3.md", "w") as f:
        f.write("\n".join(lines))
    
    print(f"Saved REPORT3.md")


if __name__ == "__main__":
    run_full_evaluation()