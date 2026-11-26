#!/usr/bin/env python3
"""
Normalization and connected components for entity resolution - Round 2.
Implements revised edge rules, diversity hub suppression, sentinel stripping.
Outputs both new and old rule versions for comparison.
"""

import json
import re
from dataclasses import dataclass, asdict
from typing import List, Dict, Set, Tuple, Any, Optional
from collections import defaultdict, Counter
import argparse

# Configuration
DEFAULT_HUB_THRESHOLD = 20

# Sentinel values to strip
SENTINEL_NAME_ADDR = {"", "UNKNOWN", "N/A", "NULL", "NA", "NONE"}
SENTINEL_ACCOUNT = {"", "UNKNOWN"}  # plus all-zero check
SENTINEL_PHONE = {""}  # plus all-zero check

# Legal forms by country (for stripping)
LEGAL_FORMS_BY_COUNTRY = {
    "indonesia": ["PT", "CV", "UD", "KOPERASI", "YAYASAN", "PERUM", "PERJAN"],
    "germany": ["GMBH", "AG", "KG", "OHG", "GBR", "PARTG", "UG", "EV"],
    "brazil": ["LTDA", "SA", "EIRELI", "MEI", "SCP"],
    "japan": ["株式会社", "有限会社", "合同会社", "合名会社", "合資会社"],
    "china": ["有限公司", "股份有限公司", "集团有限公司"],
    "france": ["SARL", "SA", "SAS", "SCI", "EURL"],
    "uk": ["LTD", "PLC", "LLP", "LLLP"],
    "us": ["INC", "LLC", "CORP", "LTD", "LP", "LLP", "PC", "PLLC"],
}

ALL_LEGAL_FORMS = set()
for forms in LEGAL_FORMS_BY_COUNTRY.values():
    ALL_LEGAL_FORMS.update(forms)

# Address abbreviation expansions
ADDR_ABBREV_EXPANSIONS = {
    "ST": "STREET", "ST.": "STREET", "STR": "STREET", "STR.": "STREET", "JL": "JALAN", "JL.": "JALAN", "JALAN": "JALAN",
    "AVE": "AVENUE", "AVE.": "AVENUE", "AV": "AVENUE", "AV.": "AVENUE",
    "RD": "ROAD", "RD.": "ROAD",
    "BLVD": "BOULEVARD", "BLVD.": "BOULEVARD", "BL": "BOULEVARD", "BL.": "BOULEVARD",
    "DR": "DRIVE", "DR.": "DRIVE",
    "LN": "LANE", "LN.": "LANE",
}

PUNCTUATION_RE = re.compile(r'[^\w\s]')
WHITESPACE_RE = re.compile(r'\s+')


def normalize_case_punct(text: str) -> str:
    """Normalize case and remove punctuation."""
    text = text.upper()
    text = PUNCTUATION_RE.sub(' ', text)
    text = WHITESPACE_RE.sub(' ', text).strip()
    return text


def strip_legal_forms(name: str) -> Tuple[str, Optional[str]]:
    """Strip legal form from company name, return (core_name, legal_form)."""
    words = name.split()
    if not words:
        return name, None
    
    # Check prefix (Indonesia, Japan, China style)
    if words[0] in ALL_LEGAL_FORMS:
        return ' '.join(words[1:]), words[0]
    
    # Check suffix (Germany, Brazil, US, UK, France style)
    if words[-1] in ALL_LEGAL_FORMS:
        return ' '.join(words[:-1]), words[-1]
    
    # Check suffix with dot
    if words[-1].rstrip('.') in ALL_LEGAL_FORMS:
        return ' '.join(words[:-1]), words[-1].rstrip('.')
    
    return name, None


def expand_address_abbreviations(addr: str) -> str:
    """Expand address abbreviations to full forms."""
    words = addr.split()
    expanded = [ADDR_ABBREV_EXPANSIONS.get(w, w) for w in words]
    return ' '.join(expanded)


def normalize_name(raw_name: str) -> Tuple[str, Optional[str]]:
    """Normalize a name (person or company), return (name_key, legal_form)."""
    normalized = normalize_case_punct(raw_name)
    core, legal_form = strip_legal_forms(normalized)
    return core, legal_form


def normalize_address(raw_addr: str) -> str:
    """Normalize an address."""
    normalized = normalize_case_punct(raw_addr)
    expanded = expand_address_abbreviations(normalized)
    return expanded


def normalize_phone(raw_phone: str) -> str:
    """Normalize a phone number."""
    # Keep only digits and plus
    cleaned = re.sub(r'[^\d+]', '', raw_phone)
    # Standardize format: +CC-AAA-NNNNNNN
    if cleaned.startswith('+'):
        digits = cleaned[1:]
        if len(digits) >= 10:
            cc = digits[:2] if digits[:2] in ['62', '49', '55', '81', '86', '33', '44'] else digits[:1]
            if cc == '1':  # US/Canada
                cc = '1'
                area = digits[1:4]
                num = digits[4:11]
            else:
                area = digits[len(cc):len(cc)+3]
                num = digits[len(cc)+3:len(cc)+10]
            return f"+{cc}-{area}-{num}"
    return cleaned


def normalize_account(raw_account: str) -> str:
    """Normalize an account number."""
    return re.sub(r'[^\w]', '', raw_account).upper()


def strip_sentinels(name_key: str, addr_key: str, phone_key: str, account_key: str) -> Tuple[str, str, str, str]:
    """Strip sentinel values from keys before building edges."""
    # name_key / addr_key
    if name_key in SENTINEL_NAME_ADDR:
        name_key = ""
    if addr_key in SENTINEL_NAME_ADDR:
        addr_key = ""
    
    # account_key: all zeros or UNKNOWN
    if account_key in SENTINEL_ACCOUNT or (account_key.isdigit() and set(account_key) == {'0'}):
        account_key = ""
    
    # phone_key: all zeros
    if phone_key in SENTINEL_PHONE:
        phone_key = ""
    # Check if phone is all zeros after cleaning
    phone_digits = re.sub(r'[^\d]', '', phone_key)
    if phone_digits and set(phone_digits) == {'0'}:
        phone_key = ""
    
    return name_key, addr_key, phone_key, account_key


@dataclass
class NormalizedRecord:
    record_id: str
    name_key: str
    legal_form: Optional[str]
    addr_key: str
    phone_key: str
    account_key: str
    amount: float
    document_id: str


def normalize_records(records: List[Dict[str, Any]]) -> List[NormalizedRecord]:
    """Normalize a list of raw records with sentinel stripping."""
    normalized = []
    for rec in records:
        name_key, legal_form = normalize_name(rec['raw_name'])
        addr_key = normalize_address(rec['raw_address'])
        phone_key = normalize_phone(rec['raw_phone'])
        account_key = normalize_account(rec['raw_account'])
        
        # Strip sentinels
        name_key, addr_key, phone_key, account_key = strip_sentinels(
            name_key, addr_key, phone_key, account_key
        )
        
        norm = NormalizedRecord(
            record_id=rec['record_id'],
            name_key=name_key,
            legal_form=legal_form,
            addr_key=addr_key,
            phone_key=phone_key,
            account_key=account_key,
            amount=rec['amount'],
            document_id=rec['document_id']
        )
        normalized.append(norm)
    return normalized


def build_key_indices(norm_records: List[NormalizedRecord]) -> Tuple[
    Dict[str, List[str]],  # name_key -> record_ids
    Dict[str, List[str]],  # addr_key -> record_ids
    Dict[str, List[str]],  # phone_key -> record_ids
    Dict[str, List[str]]   # account_key -> record_ids
]:
    """Build indices from keys to record IDs."""
    name_index = defaultdict(list)
    addr_index = defaultdict(list)
    phone_index = defaultdict(list)
    account_index = defaultdict(list)
    
    for rec in norm_records:
        if rec.name_key:
            name_index[rec.name_key].append(rec.record_id)
        if rec.addr_key:
            addr_index[rec.addr_key].append(rec.record_id)
        if rec.phone_key:
            phone_index[rec.phone_key].append(rec.record_id)
        if rec.account_key:
            account_index[rec.account_key].append(rec.record_id)
    
    return dict(name_index), dict(addr_index), dict(phone_index), dict(account_index)


def identify_hub_keys_diversity(
    norm_records: List[NormalizedRecord],
    name_index: Dict[str, List[str]],
    addr_index: Dict[str, List[str]],
    phone_index: Dict[str, List[str]],
    account_index: Dict[str, List[str]]
) -> Tuple[Set[str], Set[str], Set[str], Set[str]]:
    """Identify hub keys using diversity-based suppression (NEW RULES).
    
    For each key value, count distinct name_keys (identity proxies) associated.
    """
    # Build record_id -> name_key map
    rec_to_name = {r.record_id: r.name_key for r in norm_records if r.name_key}
    
    hub_names = set()
    hub_addrs = set()
    hub_phones = set()
    hub_accounts = set()
    
    # phone_key: >=50 distinct name_keys -> suppress
    for phone, rec_ids in phone_index.items():
        distinct_names = set(rec_to_name.get(rid) for rid in rec_ids if rec_to_name.get(rid))
        if len(distinct_names) >= 50:
            hub_phones.add(phone)
    
    # account_key: >=10 distinct name_keys -> suppress
    for account, rec_ids in account_index.items():
        distinct_names = set(rec_to_name.get(rid) for rid in rec_ids if rec_to_name.get(rid))
        if len(distinct_names) >= 10:
            hub_accounts.add(account)
    
    # name_key: >=100 records AND >=20 distinct addr_keys -> suppress
    for name, rec_ids in name_index.items():
        if len(rec_ids) >= 100:
            distinct_addrs = set()
            for rid in rec_ids:
                rec = next((r for r in norm_records if r.record_id == rid), None)
                if rec and rec.addr_key:
                    distinct_addrs.add(rec.addr_key)
            if len(distinct_addrs) >= 20:
                hub_names.add(name)
    
    # addr_key: >=80 records AND >=30 distinct name_keys -> suppress
    for addr, rec_ids in addr_index.items():
        if len(rec_ids) >= 80:
            distinct_names = set(rec_to_name.get(rid) for rid in rec_ids if rec_to_name.get(rid))
            if len(distinct_names) >= 30:
                hub_addrs.add(addr)
    
    return hub_names, hub_addrs, hub_phones, hub_accounts


def identify_hub_keys_count(
    name_index: Dict[str, List[str]],
    addr_index: Dict[str, List[str]],
    phone_index: Dict[str, List[str]],
    account_index: Dict[str, List[str]],
    threshold: int = DEFAULT_HUB_THRESHOLD
) -> Tuple[Set[str], Set[str], Set[str], Set[str]]:
    """Identify hub keys using simple count threshold (OLD RULES - Round 1)."""
    hub_names = {k for k, v in name_index.items() if len(v) > threshold}
    hub_addrs = {k for k, v in addr_index.items() if len(v) > threshold}
    hub_phones = {k for k, v in phone_index.items() if len(v) > threshold}
    hub_accounts = {k for k, v in account_index.items() if len(v) > threshold}
    return hub_names, hub_addrs, hub_phones, hub_accounts


def build_graph_new_rules(
    norm_records: List[NormalizedRecord],
    hub_names: Set[str],
    hub_addrs: Set[str],
    hub_phones: Set[str],
    hub_accounts: Set[str]
) -> Dict[str, Set[str]]:
    """Build adjacency graph using NEW edge rules:
    - account_key: strong key -> direct edge
    - phone_key: strong key -> direct edge
    - (name_key, addr_key) tuple: weak key combo -> edge only when both present
    - name_key alone: NO edge
    - addr_key alone: NO edge
    - Hub keys: no edges
    """
    id_to_idx = {rec.record_id: i for i, rec in enumerate(norm_records)}
    idx_to_id = {i: rec.record_id for i, rec in enumerate(norm_records)}
    n = len(norm_records)
    
    adj = defaultdict(set)
    
    # Group records by each key type (excluding hub keys)
    account_groups = defaultdict(list)
    phone_groups = defaultdict(list)
    name_addr_groups = defaultdict(list)  # (name_key, addr_key) tuple
    
    for rec in norm_records:
        if rec.account_key and rec.account_key not in hub_accounts:
            account_groups[rec.account_key].append(rec.record_id)
        if rec.phone_key and rec.phone_key not in hub_phones:
            phone_groups[rec.phone_key].append(rec.record_id)
        if rec.name_key and rec.addr_key and rec.name_key not in hub_names and rec.addr_key not in hub_addrs:
            name_addr_groups[(rec.name_key, rec.addr_key)].append(rec.record_id)
        # NOTE: name_key alone and addr_key alone do NOT create edges
    
    # Connect records sharing a key (clique within each group)
    for groups in [account_groups, phone_groups, name_addr_groups]:
        for key, record_ids in groups.items():
            if len(record_ids) > 1:
                for i in range(len(record_ids)):
                    for j in range(i + 1, len(record_ids)):
                        adj[record_ids[i]].add(record_ids[j])
                        adj[record_ids[j]].add(record_ids[i])
    
    # Ensure all records have an entry
    for rec in norm_records:
        if rec.record_id not in adj:
            adj[rec.record_id] = set()
    
    return dict(adj)


def build_graph_old_rules(
    norm_records: List[NormalizedRecord],
    hub_names: Set[str],
    hub_addrs: Set[str],
    hub_phones: Set[str],
    hub_accounts: Set[str]
) -> Dict[str, Set[str]]:
    """Build adjacency graph using OLD edge rules (Round 1):
    - All keys create edges (name, addr, phone, account)
    - Hub keys suppressed by count threshold
    - No weak key combo requirement
    """
    adj = defaultdict(set)
    
    name_groups = defaultdict(list)
    addr_groups = defaultdict(list)
    phone_groups = defaultdict(list)
    account_groups = defaultdict(list)
    
    for rec in norm_records:
        if rec.name_key and rec.name_key not in hub_names:
            name_groups[rec.name_key].append(rec.record_id)
        if rec.addr_key and rec.addr_key not in hub_addrs:
            addr_groups[rec.addr_key].append(rec.record_id)
        if rec.phone_key and rec.phone_key not in hub_phones:
            phone_groups[rec.phone_key].append(rec.record_id)
        if rec.account_key and rec.account_key not in hub_accounts:
            account_groups[rec.account_key].append(rec.record_id)
    
    for groups in [name_groups, addr_groups, phone_groups, account_groups]:
        for key, record_ids in groups.items():
            if len(record_ids) > 1:
                for i in range(len(record_ids)):
                    for j in range(i + 1, len(record_ids)):
                        adj[record_ids[i]].add(record_ids[j])
                        adj[record_ids[j]].add(record_ids[i])
    
    for rec in norm_records:
        if rec.record_id not in adj:
            adj[rec.record_id] = set()
    
    return dict(adj)


def connected_components(adj: Dict[str, Set[str]]) -> List[List[str]]:
    """Find connected components in the graph."""
    visited = set()
    components = []
    
    for node in adj:
        if node not in visited:
            component = []
            queue = [node]
            visited.add(node)
            
            while queue:
                curr = queue.pop(0)
                component.append(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            
            components.append(component)
    
    return components


def compute_component_metrics(
    components: List[List[str]],
    ground_truth: Dict[str, str]
) -> Dict[str, Any]:
    """Compute metrics comparing components to ground truth."""
    num_components = len(components)
    max_size = max(len(c) for c in components) if components else 0
    
    pure_count = 0
    multi_entity_count = 0
    total_records_in_multi = 0
    
    for comp in components:
        entity_ids = set(ground_truth.get(rid) for rid in comp if rid in ground_truth)
        if len(entity_ids) == 1:
            pure_count += 1
        elif len(entity_ids) >= 2:
            multi_entity_count += 1
            total_records_in_multi += len(comp)
    
    pure_ratio = pure_count / num_components if num_components > 0 else 0
    chain_merge_rate = multi_entity_count / num_components if num_components > 0 else 0
    
    return {
        "num_components": num_components,
        "max_component_size": max_size,
        "pure_component_ratio": pure_ratio,
        "chain_merge_rate": chain_merge_rate,
        "pure_components": pure_count,
        "multi_entity_components": multi_entity_count,
        "records_in_multi_entity_components": total_records_in_multi
    }


def find_suspect_components(
    components: List[List[str]],
    norm_records: List[NormalizedRecord],
    ground_truth: Dict[str, str]
) -> List[List[str]]:
    """Find components that likely contain multiple entities.
    Heuristic: component has >=2 distinct name_keys or >=2 distinct addr_keys.
    """
    rec_map = {rec.record_id: rec for rec in norm_records}
    suspect = []
    
    for comp in components:
        name_keys = set()
        addr_keys = set()
        for rid in comp:
            if rid in rec_map:
                rec = rec_map[rid]
                if rec.name_key:
                    name_keys.add(rec.name_key)
                if rec.addr_key:
                    addr_keys.add(rec.addr_key)
        
        if len(name_keys) >= 2 or len(addr_keys) >= 2:
            suspect.append(comp)
    
    return suspect


def run_components(
    ground_truth_path: str = "ground_truth.json",
    output_path: str = "components.json",
    hub_threshold: int = DEFAULT_HUB_THRESHOLD
) -> Dict[str, Any]:
    """Run the full components pipeline with both NEW and OLD rules."""
    
    # Load ground truth
    with open(ground_truth_path, 'r') as f:
        data = json.load(f)
    
    ground_truth = data['ground_truth']
    records = data['records']
    
    print(f"Loaded {len(records)} records")
    
    # Normalize (same for both versions)
    norm_records = normalize_records(records)
    print(f"Normalized {len(norm_records)} records")
    
    # Build indices (same for both versions)
    name_index, addr_index, phone_index, account_index = build_key_indices(norm_records)
    
    # ===== NEW RULES =====
    print("\n=== NEW RULES (Revised) ===")
    hub_names_new, hub_addrs_new, hub_phones_new, hub_accounts_new = identify_hub_keys_diversity(
        norm_records, name_index, addr_index, phone_index, account_index
    )
    
    print(f"Hub keys (diversity-based):")
    print(f"  Names: {len(hub_names_new)}, Addrs: {len(hub_addrs_new)}, Phones: {len(hub_phones_new)}, Accounts: {len(hub_accounts_new)}")
    
    adj_new = build_graph_new_rules(norm_records, hub_names_new, hub_addrs_new, hub_phones_new, hub_accounts_new)
    components_new = connected_components(adj_new)
    metrics_new = compute_component_metrics(components_new, ground_truth)
    suspect_new = find_suspect_components(components_new, norm_records, ground_truth)
    
    print(f"Components: {metrics_new['num_components']}")
    print(f"Max size: {metrics_new['max_component_size']}")
    print(f"Pure ratio: {metrics_new['pure_component_ratio']:.3f}")
    print(f"Chain merge rate: {metrics_new['chain_merge_rate']:.3f}")
    print(f"Suspect components: {len(suspect_new)}")
    
    # ===== OLD RULES (Round 1 baseline) =====
    print("\n=== OLD RULES (Round 1) ===")
    hub_names_old, hub_addrs_old, hub_phones_old, hub_accounts_old = identify_hub_keys_count(
        name_index, addr_index, phone_index, account_index, hub_threshold
    )
    
    print(f"Hub keys (count threshold={hub_threshold}):")
    print(f"  Names: {len(hub_names_old)}, Addrs: {len(hub_addrs_old)}, Phones: {len(hub_phones_old)}, Accounts: {len(hub_accounts_old)}")
    
    adj_old = build_graph_old_rules(norm_records, hub_names_old, hub_addrs_old, hub_phones_old, hub_accounts_old)
    components_old = connected_components(adj_old)
    metrics_old = compute_component_metrics(components_old, ground_truth)
    suspect_old = find_suspect_components(components_old, norm_records, ground_truth)
    
    print(f"Components: {metrics_old['num_components']}")
    print(f"Max size: {metrics_old['max_component_size']}")
    print(f"Pure ratio: {metrics_old['pure_component_ratio']:.3f}")
    print(f"Chain merge rate: {metrics_old['chain_merge_rate']:.3f}")
    print(f"Suspect components: {len(suspect_old)}")
    
    # ===== HUB COMPARISON =====
    hub_comparison = {
        "new_rules": {
            "names": len(hub_names_new),
            "addresses": len(hub_addrs_new),
            "phones": len(hub_phones_new),
            "accounts": len(hub_accounts_new),
            "details": {
                "names": list(hub_names_new),
                "addresses": list(hub_addrs_new),
                "phones": list(hub_phones_new),
                "accounts": list(hub_accounts_new)
            }
        },
        "old_rules": {
            "names": len(hub_names_old),
            "addresses": len(hub_addrs_old),
            "phones": len(hub_phones_old),
            "accounts": len(hub_accounts_old),
            "details": {
                "names": list(hub_names_old),
                "addresses": list(hub_addrs_old),
                "phones": list(hub_phones_old),
                "accounts": list(hub_accounts_old)
            }
        }
    }
    
    # ===== TRAP ANALYSIS =====
    trap_analysis = analyze_trap_structures(components_new, components_old, ground_truth, data.get('entities', []))
    
    # Prepare output
    output = {
        "hub_threshold": hub_threshold,
        "hub_keys_new": {
            "names": list(hub_names_new),
            "addresses": list(hub_addrs_new),
            "phones": list(hub_phones_new),
            "accounts": list(hub_accounts_new)
        },
        "hub_keys_old": {
            "names": list(hub_names_old),
            "addresses": list(hub_addrs_old),
            "phones": list(hub_phones_old),
            "accounts": list(hub_accounts_old)
        },
        "components_new": components_new,
        "components_old": components_old,
        "suspect_components_new": suspect_new,
        "suspect_components_old": suspect_old,
        "metrics_new": metrics_new,
        "metrics_old": metrics_old,
        "hub_comparison": hub_comparison,
        "trap_analysis": trap_analysis,
        "normalized_records": [asdict(r) for r in norm_records]
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"\nWrote components to {output_path}")
    return output


def analyze_trap_structures(
    components_new: List[List[str]],
    components_old: List[List[str]],
    ground_truth: Dict[str, str],
    entities: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """Analyze how each trap structure is handled under new vs old rules."""
    entity_map = {e['entity_id']: e for e in entities}
    rec_to_entity = ground_truth
    
    def analyze(components, label):
        result = {}
        for trap_type in ["same_addr_diff_person", "hub_phone", "hub_addr", "common_name", "normal", "poison_bridge"]:
            trap_entities = [e['entity_id'] for e in entities if e.get('metadata', {}).get('trap') == trap_type]
            if not trap_entities:
                continue
            
            # Find components containing these entities
            comp_sizes = []
            multi_entity = 0
            for comp in components:
                comp_entities = set(rec_to_entity.get(rid) for rid in comp if rid in rec_to_entity)
                trap_comp_entities = comp_entities & set(trap_entities)
                if trap_comp_entities:
                    comp_sizes.append(len(comp))
                    if len(comp_entities) > 1:
                        multi_entity += 1
            
            result[trap_type] = {
                "components_affected": len(comp_sizes),
                "avg_component_size": sum(comp_sizes) / len(comp_sizes) if comp_sizes else 0,
                "max_component_size": max(comp_sizes) if comp_sizes else 0,
                "multi_entity_components": multi_entity
            }
        return result
    
    return {
        "new_rules": analyze(components_new, "new"),
        "old_rules": analyze(components_old, "old")
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ground-truth", type=str, default="ground_truth.json")
    parser.add_argument("--output", type=str, default="components.json")
    parser.add_argument("--hub-threshold", type=int, default=DEFAULT_HUB_THRESHOLD)
    args = parser.parse_args()
    
    run_components(
        ground_truth_path=args.ground_truth,
        output_path=args.output,
        hub_threshold=args.hub_threshold
    )


if __name__ == "__main__":
    main()