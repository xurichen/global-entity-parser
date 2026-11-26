#!/usr/bin/env python3
"""
AI subdivision of connected components using real LLM calls - Round 2.
Implements model fallback chain, hard validation contract, batching, concurrency.
Three-way F1 comparison: baseline / rule fallback / real LLM.
"""

import json
import os
import time
import random
import re
import threading
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, asdict
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.request
import urllib.error
import argparse

# Model fallback sequence
MODEL_SEQUENCE = [
    {
        "name": "google/gemma-4-31b-it:free",
        "provider": "openrouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "requires_key": "OPENROUTER_API_KEY"
    },
    {
        "name": "inclusionai/ling-3.2-flash:free",
        "provider": "openrouter",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "requires_key": "OPENROUTER_API_KEY"
    },
    {
        "name": "ant-ling-3.2-flash",
        "provider": "antling",
        "url": "https://api.ant-ling.com/v1/chat/completions",
        "requires_key": "ANTLING_API_KEY"
    }
]

MAX_RETRIES_PER_MODEL = 1
REQUEST_TIMEOUT = 120
DEFAULT_CONCURRENCY = 3
BACKOFF_BASE = 1  # seconds
BATCH_SIZE_SMALL = 8  # max components per batch for small components
SMALL_COMPONENT_MAX_SIZE = 20
MEDIUM_COMPONENT_MAX_SIZE = 100

# Validation contract constants
VALIDATION_RECORD_CONSERVATION = "record_conservation"
VALIDATION_KEY_CONSISTENCY = "key_consistency"


@dataclass
class SubdivideResult:
    component_id: int
    groups: List[List[str]]
    source: str  # "llm" | "rule_fallback"
    llm_model: Optional[str] = None
    fallback_reason: Optional[str] = None
    attempted_models: List[str] = None
    parse_failures: int = 0
    validation_failures: int = 0
    api_errors: int = 0
    batched: bool = False


@dataclass
class ModelStats:
    model_name: str
    calls: int = 0
    parse_failures: int = 0
    validation_failures: int = 0
    api_errors: int = 0
    fallbacks: int = 0
    successes: int = 0


def build_subdivide_prompt(component_records_list: List[List[Dict[str, Any]]]) -> str:
    """Build the prompt for LLM subdivision (supports multiple components)."""
    
    all_components_json = []
    for comp_records in component_records_list:
        records_simple = []
        for r in comp_records:
            records_simple.append({
                'id': r['record_id'],
                'name': r['name_key'],
                'addr': r['addr_key'],
                'phone': r['phone_key'],
                'account': r['account_key']
            })
        all_components_json.append(records_simple)
    
    components_json = json.dumps(all_components_json, ensure_ascii=False)
    
    if len(component_records_list) == 1:
        prompt = f"""Group these records by real-world entity. Rules:
1. Same account_key = same entity (strongest)
2. Same phone_key = same entity (strong)
3. Same name_key AND addr_key = same entity
4. Only name_key OR only addr_key may be different entities

Output ONLY valid JSON: {{"groups": [[record_ids...]]}}. No reasoning, no extra text, no markdown.

Records: {json.dumps(all_components_json[0], ensure_ascii=False)}"""
    else:
        prompt = f"""Group records for EACH component by real-world entity. Rules:
1. Same account_key = same entity (strongest)
2. Same phone_key = same entity (strong)
3. Same name_key AND addr_key = same entity
4. Only name_key OR only addr_key may be different entities

Output ONLY valid JSON: {{"components": [[[record_ids...]]]}}. No reasoning, no extra text, no markdown.
The output must be a list of groups for each component in the same order.

Components: {components_json}"""
    
    return prompt


def call_llm(prompt: str, model_config: Dict[str, Any], api_key: str) -> Tuple[Optional[str], Optional[str]]:
    """Call LLM API. Returns (content, reasoning) or (None, error)."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    if model_config["provider"] == "openrouter":
        headers["HTTP-Referer"] = "https://github.com/entity-resolution-prototype"
        headers["X-Title"] = "Entity Resolution Prototype"
    
    payload = {
        "model": model_config["name"],
        "messages": [
            {"role": "system", "content": "Output ONLY valid JSON. No reasoning, no explanation."},
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.1,
        "max_tokens": 8000
    }
    
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(model_config["url"], data=data, headers=headers, method='POST')
    
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            result = json.loads(response.read().decode('utf-8'))
            message = result['choices'][0]['message']
            content = message.get('content')
            reasoning = message.get('reasoning', '')
            return content, reasoning
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8')
        return None, f"HTTP {e.code}: {error_body}"
    except Exception as e:
        return None, f"Request failed: {e}"


def parse_llm_response(response: str, valid_record_ids: Set[str], is_batch: bool = False) -> Tuple[Optional[List[List[List[str]]]], Optional[str]]:
    """Parse LLM response into groups. Returns (list_of_component_groups, error)."""
    # Try direct JSON parse
    try:
        data = json.loads(response)
        if is_batch:
            groups_list = data.get('components', [])
        else:
            groups = data.get('groups', [])
            groups_list = [groups]
        
        validated_all = []
        for groups in groups_list:
            validated = validate_groups(groups, valid_record_ids)
            validated_all.append(validated)
        return validated_all, None
    except json.JSONDecodeError:
        pass
    
    # Try to extract JSON from response (regex for {...})
    match = re.search(r'\{.*\}', response, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            if is_batch:
                groups_list = data.get('components', [])
            else:
                groups = data.get('groups', [])
                groups_list = [groups]
            
            validated_all = []
            for groups in groups_list:
                validated = validate_groups(groups, valid_record_ids)
                validated_all.append(validated)
            return validated_all, None
        except json.JSONDecodeError:
            pass
    
    return None, "parse_failed"


def validate_groups(groups: List[List[Any]], valid_record_ids: Set[str]) -> List[List[str]]:
    """Validate and filter groups to only include valid record IDs."""
    validated_groups = []
    seen = set()
    
    for group in groups:
        if not isinstance(group, list):
            continue
        valid_group = [str(rid) for rid in group if str(rid) in valid_record_ids and str(rid) not in seen]
        if valid_group:
            validated_groups.append(valid_group)
            seen.update(valid_group)
    
    # Add any missing records as singletons
    missing = valid_record_ids - seen
    for rid in missing:
        validated_groups.append([rid])
    
    return validated_groups


def validate_contract(
    input_record_ids: Set[str],
    output_groups: List[List[str]],
    component_records: List[Dict[str, Any]]
) -> Tuple[bool, Optional[str]]:
    """Hard validation contract:
    1. Record conservation: input IDs == output IDs union, no duplicates
    2. Key consistency: within each group, non-empty account/phone/(name,addr) must be consistent
    Returns (passed, failure_reason).
    """
    # 1. Record conservation
    output_ids = set()
    for group in output_groups:
        for rid in group:
            if rid in output_ids:
                return False, f"{VALIDATION_RECORD_CONSERVATION}: duplicate {rid}"
            output_ids.add(rid)
    
    if input_record_ids != output_ids:
        missing = input_record_ids - output_ids
        extra = output_ids - input_record_ids
        return False, f"{VALIDATION_RECORD_CONSERVATION}: missing={missing}, extra={extra}"
    
    # 2. Key consistency
    rec_map = {r['record_id']: r for r in component_records}
    
    for group in output_groups:
        if len(group) <= 1:
            continue
        
        # Check account_key consistency
        account_values = set()
        for rid in group:
            rec = rec_map.get(rid)
            if rec and rec.get('account_key'):
                account_values.add(rec['account_key'])
        if len(account_values) > 1:
            return False, f"{VALIDATION_KEY_CONSISTENCY}: account_key mismatch {account_values} in group {group}"
        
        # Check phone_key consistency
        phone_values = set()
        for rid in group:
            rec = rec_map.get(rid)
            if rec and rec.get('phone_key'):
                phone_values.add(rec['phone_key'])
        if len(phone_values) > 1:
            return False, f"{VALIDATION_KEY_CONSISTENCY}: phone_key mismatch {phone_values} in group {group}"
        
        # Check (name_key, addr_key) combo consistency
        name_addr_values = set()
        for rid in group:
            rec = rec_map.get(rid)
            if rec and rec.get('name_key') and rec.get('addr_key'):
                name_addr_values.add((rec['name_key'], rec['addr_key']))
        if len(name_addr_values) > 1:
            return False, f"{VALIDATION_KEY_CONSISTENCY}: name+addr mismatch {name_addr_values} in group {group}"
    
    return True, None


def rule_based_subdivide(component_records: List[Dict[str, Any]]) -> List[List[str]]:
    """Rule-based subdivision fallback: group by account_key, then phone_key, then name_key+addr_key."""
    account_groups = defaultdict(list)
    phone_groups = defaultdict(list)
    name_addr_groups = defaultdict(list)
    
    for rec in component_records:
        rid = rec['record_id']
        if rec.get('account_key'):
            account_groups[rec['account_key']].append(rid)
        if rec.get('phone_key'):
            phone_groups[rec['phone_key']].append(rid)
        if rec.get('name_key') and rec.get('addr_key'):
            name_addr_groups[(rec['name_key'], rec['addr_key'])].append(rid)
    
    # Build adjacency graph
    adj = defaultdict(set)
    all_ids = {r['record_id'] for r in component_records}
    
    for groups in [account_groups, phone_groups, name_addr_groups]:
        for key, ids in groups.items():
            if len(ids) > 1:
                for i in range(len(ids)):
                    for j in range(i + 1, len(ids)):
                        adj[ids[i]].add(ids[j])
                        adj[ids[j]].add(ids[i])
    
    for rid in all_ids:
        if rid not in adj:
            adj[rid] = set()
    
    # Find connected components
    visited = set()
    components = []
    
    for node in all_ids:
        if node not in visited:
            comp = []
            queue = [node]
            visited.add(node)
            while queue:
                curr = queue.pop(0)
                comp.append(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            components.append(comp)
    
    return components


def subdivide_batch_with_llm(
    component_records_list: List[List[Dict[str, Any]]],
    comp_indices: List[int],
    api_keys: Dict[str, str],
    model_stats: Dict[str, ModelStats],
    lock: threading.Lock
) -> List[SubdivideResult]:
    """Subdivide a batch of small components using LLM with fallback chain."""
    is_batch = len(component_records_list) > 1
    all_valid_ids = set()
    for comp_records in component_records_list:
        for r in comp_records:
            all_valid_ids.add(r['record_id'])
    
    attempted_models = []
    parse_failures = 0
    validation_failures = 0
    api_errors = 0
    
    prompt = build_subdivide_prompt(component_records_list)
    
    for model_config in MODEL_SEQUENCE:
        model_name = model_config["name"]
        attempted_models.append(model_name)
        key_name = model_config["requires_key"]
        api_key = api_keys.get(key_name)
        
        if not api_key:
            with lock:
                model_stats[model_name].api_errors += 1
            api_errors += 1
            continue
        
        for attempt in range(MAX_RETRIES_PER_MODEL + 1):
            with lock:
                model_stats[model_name].calls += 1
            
            content, reasoning_or_error = call_llm(prompt, model_config, api_key)
            
            if content is None:
                with lock:
                    model_stats[model_name].api_errors += 1
                api_errors += 1
                if attempt < MAX_RETRIES_PER_MODEL:
                    time.sleep(BACKOFF_BASE * (2 ** attempt))
                continue
            
            groups_list, parse_error = parse_llm_response(content, all_valid_ids, is_batch)
            
            if parse_error and reasoning_or_error:
                groups_list, parse_error = parse_llm_response(reasoning_or_error, all_valid_ids, is_batch)
            
            if parse_error:
                with lock:
                    model_stats[model_name].parse_failures += 1
                parse_failures += 1
                if attempt < MAX_RETRIES_PER_MODEL:
                    time.sleep(BACKOFF_BASE * (2 ** attempt))
                continue
            
            # Validate each component's groups
            all_passed = True
            for i, (groups, comp_records) in enumerate(zip(groups_list, component_records_list)):
                passed, val_error = validate_contract(
                    {r['record_id'] for r in comp_records}, groups, comp_records
                )
                if not passed:
                    all_passed = False
                    break
            
            if not all_passed:
                with lock:
                    model_stats[model_name].validation_failures += 1
                validation_failures += 1
                if attempt < MAX_RETRIES_PER_MODEL:
                    time.sleep(BACKOFF_BASE * (2 ** attempt))
                continue
            
            # Success for all components in batch!
            with lock:
                model_stats[model_name].successes += len(component_records_list)
            
            results = []
            for i, (groups, comp_idx) in enumerate(zip(groups_list, comp_indices)):
                results.append(SubdivideResult(
                    component_id=comp_idx,
                    groups=groups,
                    source="llm",
                    llm_model=model_name,
                    fallback_reason=None,
                    attempted_models=attempted_models.copy(),
                    parse_failures=parse_failures,
                    validation_failures=validation_failures,
                    api_errors=api_errors,
                    batched=is_batch
                ))
            return results
    
    # All models failed - rule fallback for all components in batch
    results = []
    for comp_records, comp_idx in zip(component_records_list, comp_indices):
        fallback_groups = rule_based_subdivide(comp_records)
        
        if parse_failures > 0:
            fallback_reason = "parse_failed"
        elif validation_failures > 0:
            fallback_reason = "validation_failed"
        else:
            fallback_reason = "api_error"
        
        with lock:
            for m in attempted_models:
                model_stats[m].fallbacks += 1
        
        results.append(SubdivideResult(
            component_id=comp_idx,
            groups=fallback_groups,
            source="rule_fallback",
            llm_model=None,
            fallback_reason=fallback_reason,
            attempted_models=attempted_models.copy(),
            parse_failures=parse_failures,
            validation_failures=validation_failures,
            api_errors=api_errors,
            batched=is_batch
        ))
    return results


def subdivide_single_with_llm(
    component_records: List[Dict[str, Any]],
    comp_idx: int,
    api_keys: Dict[str, str],
    model_stats: Dict[str, ModelStats],
    lock: threading.Lock
) -> SubdivideResult:
    """Subdivide a single component (medium/large) using LLM with fallback chain."""
    return subdivide_batch_with_llm([component_records], [comp_idx], api_keys, model_stats, lock)[0]


def compute_pairwise_metrics(
    predicted_groups: List[List[str]],
    ground_truth: Dict[str, str]
) -> Dict[str, float]:
    """Compute pairwise precision, recall, F1."""
    pred_pairs = set()
    for group in predicted_groups:
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                pred_pairs.add(tuple(sorted([group[i], group[j]])))
    
    true_pairs = set()
    entity_to_records = defaultdict(list)
    for rid, eid in ground_truth.items():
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


def analyze_by_trap_type(
    predicted_groups: List[List[str]],
    ground_truth: Dict[str, str],
    entities: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Analyze errors by trap type."""
    entity_map = {e['entity_id']: e for e in entities}
    record_to_entity = ground_truth
    
    pred_entity_of = {}
    for gi, group in enumerate(predicted_groups):
        for rid in group:
            pred_entity_of[rid] = f"PRED_{gi}"
    
    trap_stats = defaultdict(lambda: {
        "total_entities": 0,
        "correctly_split": 0,
        "over_split": 0,
        "under_split": 0,
        "records": 0
    })
    
    true_entity_records = defaultdict(list)
    for rid, eid in record_to_entity.items():
        true_entity_records[eid].append(rid)
    
    for eid, records in true_entity_records.items():
        entity_info = entity_map.get(eid, {})
        trap_type = entity_info.get('metadata', {}).get('trap', 'normal')
        
        trap_stats[trap_type]["total_entities"] += 1
        trap_stats[trap_type]["records"] += len(records)
        
        pred_groups_for_entity = set(pred_entity_of.get(r) for r in records)
        pred_groups_for_entity.discard(None)
        
        if len(pred_groups_for_entity) == 1:
            pred_gid = next(iter(pred_groups_for_entity))
            pred_records = [r for r, g in pred_entity_of.items() if g == pred_gid]
            other_entities = set(record_to_entity.get(r) for r in pred_records if r in record_to_entity)
            other_entities.discard(eid)
            
            if not other_entities:
                trap_stats[trap_type]["correctly_split"] += 1
            else:
                trap_stats[trap_type]["under_split"] += 1
        elif len(pred_groups_for_entity) > 1:
            trap_stats[trap_type]["over_split"] += 1
    
    return dict(trap_stats)


def run_subdivide(
    components_path: str = "components.json",
    ground_truth_path: str = "ground_truth.json",
    output_path: str = "entities.json",
    max_concurrent: int = DEFAULT_CONCURRENCY
) -> Dict[str, Any]:
    """Run the subdivision pipeline with real LLM calls and batching."""
    
    # Load API keys
    api_keys = {
        "OPENROUTER_API_KEY": os.environ.get('OPENROUTER_API_KEY'),
        "ANTLING_API_KEY": os.environ.get('ANTLING_API_KEY')
    }
    
    if not any(api_keys.values()):
        raise ValueError("No API keys set. Need OPENROUTER_API_KEY and/or ANTLING_API_KEY")
    
    print(f"API keys available: {[k for k, v in api_keys.items() if v]}")
    
    # Load data
    with open(components_path, 'r') as f:
        comp_data = json.load(f)
    
    with open(ground_truth_path, 'r') as f:
        gt_data = json.load(f)
    
    ground_truth = gt_data['ground_truth']
    norm_records = {r['record_id']: r for r in comp_data['normalized_records']}
    suspect_components = comp_data['suspect_components_new']
    all_components = comp_data['components_new']
    
    print(f"Total components (new rules): {len(all_components)}")
    print(f"Suspect components (to subdivide): {len(suspect_components)}")
    
    # Map component index to its records for suspect components
    suspect_set = set(tuple(sorted(c)) for c in suspect_components)
    
    # Categorize suspect components by size
    small_components = []   # ≤20 records
    medium_components = []  # 21-100 records
    large_components = []   # >100 records
    
    for comp_idx, component in enumerate(all_components):
        comp_tuple = tuple(sorted(component))
        is_suspect = comp_tuple in suspect_set
        
        comp_records = [norm_records[rid] for rid in component if rid in norm_records]
        
        for r in comp_records:
            r['_comp_idx'] = comp_idx
        
        if is_suspect and len(component) > 1:
            if len(comp_records) <= SMALL_COMPONENT_MAX_SIZE:
                small_components.append((comp_idx, comp_records))
            elif len(comp_records) <= MEDIUM_COMPONENT_MAX_SIZE:
                medium_components.append((comp_idx, comp_records))
            else:
                large_components.append((comp_idx, comp_records))
        # Non-suspect and singletons handled later
    
    print(f"Component size distribution:")
    print(f"  Small (≤{SMALL_COMPONENT_MAX_SIZE}): {len(small_components)}")
    print(f"  Medium ({SMALL_COMPONENT_MAX_SIZE+1}-{MEDIUM_COMPONENT_MAX_SIZE}): {len(medium_components)}")
    print(f"  Large (>{MEDIUM_COMPONENT_MAX_SIZE}): {len(large_components)}")
    
    # Process components with concurrency
    model_stats = {m["name"]: ModelStats(model_name=m["name"]) for m in MODEL_SEQUENCE}
    lock = threading.Lock()
    
    all_predicted_groups = []
    subdivide_results = []
    llm_called_total = 0
    rule_fallback_total = 0
    
    # --- Process SMALL components in batches ---
    if small_components:
        print(f"\nProcessing {len(small_components)} small components in batches of up to {BATCH_SIZE_SMALL}...")
        
        # Create batches
        batches = []
        for i in range(0, len(small_components), BATCH_SIZE_SMALL):
            batch = small_components[i:i+BATCH_SIZE_SMALL]
            batches.append(batch)
        
        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            future_to_batch = {}
            for batch in batches:
                comp_indices = [ci for ci, _ in batch]
                comp_records_list = [cr for _, cr in batch]
                future = executor.submit(
                    subdivide_batch_with_llm, comp_records_list, comp_indices,
                    api_keys, model_stats, lock
                )
                future_to_batch[future] = batch
            
            processed = 0
            for future in as_completed(future_to_batch):
                batch = future_to_batch[future]
                try:
                    results = future.result()
                    for result in results:
                        subdivide_results.append(result)
                        all_predicted_groups.extend(result.groups)
                        if result.source == "llm":
                            llm_called_total += 1
                        else:
                            rule_fallback_total += 1
                    processed += len(batch)
                    if processed % 50 == 0:
                        print(f"  Processed {processed}/{len(small_components)} small components...")
                except Exception as e:
                    print(f"Error processing batch: {e}")
                    for comp_idx, comp_records in batch:
                        fallback_groups = rule_based_subdivide(comp_records)
                        result = SubdivideResult(
                            component_id=comp_idx,
                            groups=fallback_groups,
                            source="rule_fallback",
                            llm_model=None,
                            fallback_reason="exception",
                            attempted_models=[m["name"] for m in MODEL_SEQUENCE],
                            parse_failures=0, validation_failures=0, api_errors=1
                        )
                        subdivide_results.append(result)
                        all_predicted_groups.extend(fallback_groups)
                        rule_fallback_total += 1
    
    # --- Process MEDIUM components (one per call) ---
    if medium_components:
        print(f"\nProcessing {len(medium_components)} medium components...")
        
        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            future_to_idx = {}
            for comp_idx, comp_records in medium_components:
                future = executor.submit(
                    subdivide_single_with_llm, comp_records, comp_idx,
                    api_keys, model_stats, lock
                )
                future_to_idx[future] = comp_idx
            
            for future in as_completed(future_to_idx):
                comp_idx = future_to_idx[future]
                try:
                    result = future.result()
                    subdivide_results.append(result)
                    all_predicted_groups.extend(result.groups)
                    if result.source == "llm":
                        llm_called_total += 1
                    else:
                        rule_fallback_total += 1
                except Exception as e:
                    print(f"Error processing component {comp_idx}: {e}")
                    comp_records = [cr for ci, cr in medium_components if ci == comp_idx][0]
                    fallback_groups = rule_based_subdivide(comp_records)
                    result = SubdivideResult(
                        component_id=comp_idx,
                        groups=fallback_groups,
                        source="rule_fallback",
                        llm_model=None,
                        fallback_reason="exception",
                        attempted_models=[m["name"] for m in MODEL_SEQUENCE],
                        parse_failures=0, validation_failures=0, api_errors=1
                    )
                    subdivide_results.append(result)
                    all_predicted_groups.extend(fallback_groups)
                    rule_fallback_total += 1
    
    # --- Process LARGE components (one per call) ---
    if large_components:
        print(f"\nProcessing {len(large_components)} large components...")
        
        with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
            future_to_idx = {}
            for comp_idx, comp_records in large_components:
                future = executor.submit(
                    subdivide_single_with_llm, comp_records, comp_idx,
                    api_keys, model_stats, lock
                )
                future_to_idx[future] = comp_idx
            
            for future in as_completed(future_to_idx):
                comp_idx = future_to_idx[future]
                try:
                    result = future.result()
                    subdivide_results.append(result)
                    all_predicted_groups.extend(result.groups)
                    if result.source == "llm":
                        llm_called_total += 1
                    else:
                        rule_fallback_total += 1
                except Exception as e:
                    print(f"Error processing component {comp_idx}: {e}")
                    comp_records = [cr for ci, cr in large_components if ci == comp_idx][0]
                    fallback_groups = rule_based_subdivide(comp_records)
                    result = SubdivideResult(
                        component_id=comp_idx,
                        groups=fallback_groups,
                        source="rule_fallback",
                        llm_model=None,
                        fallback_reason="exception",
                        attempted_models=[m["name"] for m in MODEL_SEQUENCE],
                        parse_failures=0, validation_failures=0, api_errors=1
                    )
                    subdivide_results.append(result)
                    all_predicted_groups.extend(fallback_groups)
                    rule_fallback_total += 1
    
    # --- Non-suspect components (singletons or not suspect) ---
    for comp_idx, component in enumerate(all_components):
        comp_tuple = tuple(sorted(component))
        is_suspect = comp_tuple in suspect_set
        
        if not is_suspect or len(component) <= 1:
            comp_records = [norm_records[rid] for rid in component if rid in norm_records]
            if len(comp_records) == 1:
                groups = [[comp_records[0]['record_id']]]
            else:
                groups = [[r['record_id'] for r in comp_records]]
            subdivide_results.append(SubdivideResult(
                component_id=comp_idx,
                groups=groups,
                source="rule_fallback",
                llm_model=None,
                fallback_reason="not_suspect",
                attempted_models=[],
                parse_failures=0, validation_failures=0, api_errors=0
            ))
            all_predicted_groups.extend(groups)
    
    print(f"\nSubdivision complete:")
    print(f"  LLM successful: {llm_called_total}")
    print(f"  Rule fallback: {rule_fallback_total}")
    print(f"  Total predicted entities: {len(all_predicted_groups)}")
    
    # ===== THREE-WAY F1 COMPARISON =====
    
    # 1. Baseline: components as entities (new rules)
    baseline_groups = [c for c in all_components if c]
    
    # 2. Rule fallback: all components subdivided by rules only
    rule_fallback_groups = []
    for component in all_components:
        comp_records = [norm_records[rid] for rid in component if rid in norm_records]
        if len(comp_records) <= 1:
            rule_fallback_groups.append([r['record_id'] for r in comp_records])
        else:
            rule_groups = rule_based_subdivide(comp_records)
            rule_fallback_groups.extend(rule_groups)
    
    # 3. Real LLM: actual output (already in all_predicted_groups)
    real_llm_groups = all_predicted_groups
    
    baseline_pairwise = compute_pairwise_metrics(baseline_groups, ground_truth)
    rule_fallback_pairwise = compute_pairwise_metrics(rule_fallback_groups, ground_truth)
    real_llm_pairwise = compute_pairwise_metrics(real_llm_groups, ground_truth)
    
    baseline_bcubed = compute_bcubed_metrics(baseline_groups, ground_truth)
    rule_fallback_bcubed = compute_bcubed_metrics(rule_fallback_groups, ground_truth)
    real_llm_bcubed = compute_bcubed_metrics(real_llm_groups, ground_truth)
    
    print(f"\n=== THREE-WAY PAIRWISE F1 ===")
    print(f"Baseline (components):      {baseline_pairwise['f1']:.4f}")
    print(f"Rule Fallback:              {rule_fallback_pairwise['f1']:.4f}")
    print(f"Real LLM (with fallbacks):  {real_llm_pairwise['f1']:.4f}")
    
    print(f"\n=== THREE-WAY B-CUBED F1 ===")
    print(f"Baseline (components):      {baseline_bcubed['f1']:.4f}")
    print(f"Rule Fallback:              {rule_fallback_bcubed['f1']:.4f}")
    print(f"Real LLM (with fallbacks):  {real_llm_bcubed['f1']:.4f}")
    
    # Per-trap analysis for real LLM
    trap_analysis = analyze_by_trap_type(real_llm_groups, ground_truth, gt_data.get('entities', []))
    
    # Model stats summary
    model_stats_summary = {}
    for name, stats in model_stats.items():
        model_stats_summary[name] = {
            "calls": stats.calls,
            "parse_failures": stats.parse_failures,
            "validation_failures": stats.validation_failures,
            "api_errors": stats.api_errors,
            "fallbacks": stats.fallbacks,
            "successes": stats.successes
        }
    
    # Prepare output
    output = {
        "entities": real_llm_groups,
        "subdivide_results": [asdict(r) for r in subdivide_results],
        "llm_calls": llm_called_total,
        "rule_fallbacks": rule_fallback_total,
        "model_stats": model_stats_summary,
        "baseline_pairwise": baseline_pairwise,
        "rule_fallback_pairwise": rule_fallback_pairwise,
        "real_llm_pairwise": real_llm_pairwise,
        "baseline_bcubed": baseline_bcubed,
        "rule_fallback_bcubed": rule_fallback_bcubed,
        "real_llm_bcubed": real_llm_bcubed,
        "trap_analysis": trap_analysis
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"Wrote entities to {output_path}")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--components", type=str, default="components.json")
    parser.add_argument("--ground-truth", type=str, default="ground_truth.json")
    parser.add_argument("--output", type=str, default="entities.json")
    parser.add_argument("--max-concurrent", type=int, default=DEFAULT_CONCURRENCY)
    args = parser.parse_args()
    
    run_subdivide(
        components_path=args.components,
        ground_truth_path=args.ground_truth,
        output_path=args.output,
        max_concurrent=args.max_concurrent
    )


if __name__ == "__main__":
    main()