#!/usr/bin/env python3
"""
Build the frozen eval sample for Round 3:
- 59 multi-entity components (all of them from round-2 data)
- 59 size-matched single-entity controls
- Dev/test split (seed 20261123), stratified by multi/control
"""
import json
import random
from pathlib import Path

BASE = Path("/home/hatch/workspace/base-prototype")
ROUND3 = BASE / "round3"

# Load data
comps = json.load(open(BASE / "components.json"))
gt = json.load(open(BASE / "ground_truth.json"))
true_ent = gt["ground_truth"]
components_new = comps["components_new"]

# Find all multi-entity components (>= 2 true entities)
multi_comps = []
single_comps = []

for idx, comp in enumerate(components_new):
    if len(comp) <= 1:
        continue
    ents = {true_ent[r] for r in comp if r in true_ent}
    n_entities = len(ents)
    if n_entities >= 2:
        multi_comps.append({"index": idx, "records": comp, "size": len(comp), "n_entities": n_entities})
    elif n_entities == 1:
        single_comps.append({"index": idx, "records": comp, "size": len(comp), "n_entities": n_entities})

print(f"Multi-entity components: {len(multi_comps)}")
print(f"Single-entity components: {len(single_comps)}")

# Size-match: for each multi component, find a single component with closest size
random.seed(20261123)

# Group single components by size for efficient matching
single_by_size = {}
for sc in single_comps:
    sz = sc["size"]
    if sz not in single_by_size:
        single_by_size[sz] = []
    single_by_size[sz].append(sc)

# For each multi, pick the closest available single
used_single_indices = set()
matched_controls = []

for mc in multi_comps:
    target_size = mc["size"]
    # Find available sizes, sorted by distance
    available_sizes = [sz for sz in single_by_size if single_by_size[sz]]
    available_sizes.sort(key=lambda sz: (abs(sz - target_size), sz))
    
    if not available_sizes:
        raise ValueError("Ran out of single-entity controls!")
    
    best_sz = available_sizes[0]
    control = single_by_size[best_sz].pop()
    matched_controls.append(control)
    used_single_indices.add(control["index"])

print(f"Matched {len(matched_controls)} controls")
print(f"Size differences: {[(mc['size'], c['size'], abs(mc['size'] - c['size'])) for mc, c in zip(multi_comps, matched_controls)]}")

# Build full sample: 59 multi + 59 controls = 118
sample = []
for mc in multi_comps:
    sample.append({
        "component_index": mc["index"],
        "records": mc["records"],
        "size": mc["size"],
        "n_true_entities": mc["n_entities"],
        "type": "multi"
    })
for c in matched_controls:
    sample.append({
        "component_index": c["index"],
        "records": c["records"],
        "size": c["size"],
        "n_true_entities": c["n_entities"],
        "type": "control"
    })

# Shuffle with seed, stratified split
random.seed(20261123)
multi_items = [s for s in sample if s["type"] == "multi"]
control_items = [s for s in sample if s["type"] == "control"]

random.shuffle(multi_items)
random.shuffle(control_items)

# Split each stratum in half: 29/30 each (59 is odd, so 29/30)
# Test half gets the first 29 multi + 30 control = 59
# Dev half gets the remaining 30 multi + 29 control = 59
test_multi = multi_items[:29]
dev_multi = multi_items[29:]
test_control = control_items[:30]
dev_control = control_items[30:]

test_sample = test_multi + test_control
dev_sample = dev_multi + dev_control

random.shuffle(test_sample)
random.shuffle(dev_sample)

print(f"Test half: {len(test_sample)} (multi={len(test_multi)}, control={len(test_control)})")
print(f"Dev half: {len(dev_sample)} (multi={len(dev_multi)}, control={len(dev_control)})")

# Save sample definition
sample_def = {
    "seed": 20261123,
    "multi_components": [s["index"] for s in multi_comps],
    "control_components": [s["index"] for s in matched_controls],
    "test_indices": [s["component_index"] for s in test_sample],
    "dev_indices": [s["component_index"] for s in dev_sample],
    "test_multi_indices": [s["component_index"] for s in test_multi],
    "test_control_indices": [s["component_index"] for s in test_control],
    "dev_multi_indices": [s["component_index"] for s in dev_multi],
    "dev_control_indices": [s["component_index"] for s in dev_control],
    "full_sample": [
        {"component_index": s["component_index"], "type": s["type"], "size": s["size"], "n_true_entities": s["n_true_entities"]}
        for s in sample
    ]
}

ROUND3.mkdir(exist_ok=True)
with open(ROUND3 / "sample_def.json", "w") as f:
    json.dump(sample_def, f, indent=2)

print("Saved sample_def.json to round3/")

# Also save component records for each index for easy loading
comp_records_by_idx = {s["component_index"]: s["records"] for s in sample}
with open(ROUND3 / "sample_records.json", "w") as f:
    json.dump(comp_records_by_idx, f)

print("Saved sample_records.json to round3/")