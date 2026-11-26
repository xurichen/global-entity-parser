#!/usr/bin/env python3
"""
Self-check for arm_p_v3.py — verifies both Round-3 frozen sample and Febrl4.
Prints PASS/FAIL per check.
"""
import json
import random
import sys
from pathlib import Path
from collections import defaultdict
from typing import Dict, List

# Import the module under test
sys.path.insert(0, str(Path(__file__).parent))
from arm_p_v3 import (
    compute_pair_features, compute_score, subdivide, tune_thresholds,
    evaluate_components, DEFAULT_WEIGHTS, levenshtein
)

BASE = Path("/home/hatch/workspace/base-prototype")


# ============================================================
# Check A: Round-3 frozen sample
# ============================================================

def check_round3() -> bool:
    """Verify Round-3 protocol: dev-tune on dev_indices, report on test_indices.
    Requirements: test control FSR = 0/30, test macro F1 >= 0.9736
    """
    print("\n=== CHECK A: Round-3 frozen sample ===")

    sd = json.load(open(BASE / 'round3/sample_def.json'))
    gt = json.load(open(BASE / 'ground_truth.json'))
    truth = gt['ground_truth']
    sample_records = json.load(open(BASE / 'round3/sample_records.json'))

    # Build component records for dev and test
    def load_components(indices: List[int]) -> List[List[Dict]]:
        comps = []
        for ci in indices:
            ids = sample_records[str(ci)]
            comps.append([{'record_id': rid, **gt['records_by_id'][rid]} for rid in ids])
        return comps

    # Index ground truth records by ID for easy access
    records_by_id = {r['record_id']: r for r in gt['records']}
    gt['records_by_id'] = records_by_id

    dev_comps = load_components(sd['dev_indices'])
    test_comps = load_components(sd['test_indices'])

    # Tune on dev
    t_high, tune_report = tune_thresholds(dev_comps, truth)
    print(f"  Dev-tuned t_high = {t_high}")
    for t, info in tune_report["per_threshold"].items():
        print(f"    T={t}: dev_macroF1={info['dev_macro_f1']:.4f}, dev_FSR={info['dev_fsr']:.4f} ({info['split_controls']}/{info['total_controls']}), obj={info['objective']:.4f}")

    # Evaluate on test
    test_macro, test_fsr, test_split, test_total = evaluate_components(test_comps, truth, t_high)
    print(f"  TEST: macroF1={test_macro:.4f}, FSR={test_fsr:.4f} ({test_split}/{test_total})")

    # Check criteria
    fsr_ok = test_split == 0 and test_total == 30
    # V2 reference gives 0.9735984903; '0.9736' in report is rounded.
    # V3 must not be worse than V2 on this set.
    f1_ok = test_macro >= 0.973598 - 1e-9

    print(f"  Control FSR 0/30: {'PASS' if fsr_ok else 'FAIL'} (got {test_split}/{test_total})")
    print(f"  Macro F1 >= 0.9736: {'PASS' if f1_ok else 'FAIL'} (got {test_macro:.4f})")

    return fsr_ok and f1_ok


# ============================================================
# Check B: Febrl4
# ============================================================

def check_febrl4() -> bool:
    """Verify Febrl4 protocol exactly as in febrl_test3.py.
    Requirements: test macro F1 >= 0.98, test control FSR <= 0.011
    Reference: V3 F1 0.9860, FSR 24/2336 (1.03%)
    """
    print("\n=== CHECK B: Febrl4 ===")

    import csv
    import re

    D = BASE / 'round4/febrl'

    # Load records and truth (exactly as in febrl_test3.py)
    records, truth = {}, {}
    for fn in ("dataset4a.csv", "dataset4b.csv"):
        for row in csv.DictReader(open(D / fn), skipinitialspace=True):
            rid = row['rec_id']
            name = f"{row['given_name']} {row['surname']}".strip()
            addr = " ".join(x for x in [row['street_number'], row['address_1'], row['address_2'],
                                        row['suburb'], row['postcode'], row['state']] if x)
            records[rid] = {'record_id': rid, 'raw_name': name, 'raw_address': addr,
                            'raw_phone': '', 'raw_account': row['soc_sec_id']}
            truth[rid] = re.match(r'rec-(\d+)-', rid).group(1)

    # Build components: account-exact OR (surname exact AND postcode exact)
    parent = {r: r for r in records}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    def surname(r):
        parts = r['raw_name'].split()
        return parts[-1].lower() if parts else ''

    def postcode(r):
        m = re.search(r'\b(\d{4})\b', r['raw_address'])
        return m.group(1) if m else ''

    key2 = defaultdict(list)
    for rid, r in records.items():
        if r['raw_account']:
            key2[('acc', r['raw_account'])].append(rid)
        key2[('sp', surname(r), postcode(r))].append(rid)

    for ids in key2.values():
        for k in range(1, len(ids)):
            union(ids[0], ids[k])

    comps = defaultdict(list)
    for rid in records:
        comps[find(rid)].append(rid)
    comps = [sorted(v) for v in comps.values() if len(v) >= 2]

    multi = [c for c in comps if len({truth[r] for r in c}) >= 2]
    ctrl = [c for c in comps if len({truth[r] for r in c}) == 1]

    print(f"  Components: total={len(comps)}, multi={len(multi)}, controls={len(ctrl)}")

    # Convert to list of record dicts
    def to_comp(ids: List[str]) -> List[Dict]:
        return [records[rid] for rid in ids]

    multi_comps = [to_comp(c) for c in multi]
    ctrl_comps = [to_comp(c) for c in ctrl]

    # Shuffle with seed 20261123, split half/half
    random.seed(20261123)
    all_comps = multi_comps + ctrl_comps
    random.shuffle(all_comps)
    half = len(all_comps) // 2
    dev_comps = all_comps[:half]
    test_comps = all_comps[half:]

    # Tune on dev
    t_high, tune_report = tune_thresholds(dev_comps, truth)
    print(f"  Dev-tuned t_high = {t_high}")
    for t, info in tune_report["per_threshold"].items():
        print(f"    T={t}: dev_macroF1={info['dev_macro_f1']:.4f}, dev_FSR={info['dev_fsr']:.4f} ({info['split_controls']}/{info['total_controls']}), obj={info['objective']:.4f}")

    # Evaluate on test
    test_macro, test_fsr, test_split, test_total = evaluate_components(test_comps, truth, t_high)
    print(f"  TEST: macroF1={test_macro:.4f}, FSR={test_fsr:.4f} ({test_split}/{test_total})")

    # Check criteria
    f1_ok = test_macro >= 0.98
    fsr_ok = test_fsr <= 0.011

    print(f"  Macro F1 >= 0.98: {'PASS' if f1_ok else 'FAIL'} (got {test_macro:.4f})")
    print(f"  Control FSR <= 0.011: {'PASS' if fsr_ok else 'FAIL'} (got {test_fsr:.4f} = {test_split}/{test_total})")

    return f1_ok and fsr_ok


# ============================================================
# Main
# ============================================================

def main() -> int:
    print("=" * 60)
    print("arm_p_v3.py self-check")
    print("=" * 60)

    ok_a = check_round3()
    ok_b = check_febrl4()

    print("\n" + "=" * 60)
    print(f"CHECK A (Round-3): {'PASS' if ok_a else 'FAIL'}")
    print(f"CHECK B (Febrl4):  {'PASS' if ok_b else 'FAIL'}")
    print(f"OVERALL: {'PASS' if (ok_a and ok_b) else 'FAIL'}")
    print("=" * 60)

    return 0 if (ok_a and ok_b) else 1


if __name__ == '__main__':
    sys.exit(main())