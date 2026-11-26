#!/usr/bin/env python3
"""
Feature extraction for entities after subdivision - Round 2.
Records subdivision source information (llm vs rule_fallback).
"""

import json
from typing import List, Dict, Any, Set, Tuple, Optional
from dataclasses import dataclass, asdict
from collections import defaultdict, Counter
import argparse


@dataclass
class EntityFeatures:
    entity_id: str
    member_records: List[str]
    # Key sets
    name_keys: List[str]
    addr_keys: List[str]
    phone_keys: List[str]
    account_keys: List[str]
    legal_forms: List[str]
    # Count features
    record_count: int
    document_count: int
    distinct_counterparties: int  # N/A placeholder
    # Graph features
    component_size: int
    entity_share_in_component: float
    hub_keys: List[str]
    # Amount features
    total_amount: float
    avg_amount: float
    max_amount: float
    amount_buckets: Dict[str, int]
    # Subdivision source (NEW in Round 2)
    subdivision_source: str  # "llm" | "rule_fallback"
    llm_model: Optional[str]
    fallback_reason: Optional[str]


def extract_features(
    entities: List[List[str]],
    norm_records: List[Dict[str, Any]],
    components: List[List[str]],
    hub_keys: Dict[str, List[str]],
    record_to_component: Dict[str, int],
    subdivide_results: List[Dict[str, Any]]
) -> List[EntityFeatures]:
    """Extract features for each entity with subdivision source tracking."""
    
    # Build record lookup
    rec_map = {r['record_id']: r for r in norm_records}
    
    # Build component size map
    comp_sizes = {i: len(c) for i, c in enumerate(components)}
    
    # Identify hub keys per record
    hub_names = set(hub_keys.get('names', []))
    hub_addrs = set(hub_keys.get('addresses', []))
    hub_phones = set(hub_keys.get('phones', []))
    hub_accounts = set(hub_keys.get('accounts', []))
    
    # Build document to records map
    doc_to_records = defaultdict(list)
    for rec in norm_records:
        doc_to_records[rec['document_id']].append(rec['record_id'])
    
    # Build entity_id -> subdivision info map from subdivide_results
    # subdivide_results contains component_id -> source info
    # We need to map entity (which corresponds to a subdivided group) to its source
    entity_to_source = {}
    for sr in subdivide_results:
        comp_id = sr['component_id']
        source = sr.get('source', 'unknown')
        model = sr.get('llm_model')
        reason = sr.get('fallback_reason')
        # Each component may produce multiple entities (groups)
        # We'll assign the same source to all groups from this component
        for gi, group in enumerate(sr.get('groups', [])):
            entity_key = f"{comp_id}_{gi}"
            entity_to_source[entity_key] = {
                'source': source,
                'model': model,
                'reason': reason
            }
    
    features_list = []
    
    for ent_idx, member_records in enumerate(entities):
        if not member_records:
            continue
        
        entity_id = f"ENT_{ent_idx:06d}"
        
        # Collect keys
        name_keys = set()
        addr_keys = set()
        phone_keys = set()
        account_keys = set()
        legal_forms = set()
        amounts = []
        documents = set()
        hub_keys_found = set()
        
        for rid in member_records:
            if rid not in rec_map:
                continue
            rec = rec_map[rid]
            
            if rec['name_key']:
                name_keys.add(rec['name_key'])
            if rec['addr_key']:
                addr_keys.add(rec['addr_key'])
            if rec['phone_key']:
                phone_keys.add(rec['phone_key'])
            if rec['account_key']:
                account_keys.add(rec['account_key'])
            if rec['legal_form']:
                legal_forms.add(rec['legal_form'])
            
            amounts.append(rec['amount'])
            documents.add(rec['document_id'])
            
            # Check for hub keys
            if rec['name_key'] in hub_names:
                hub_keys_found.add(f"name:{rec['name_key']}")
            if rec['addr_key'] in hub_addrs:
                hub_keys_found.add(f"addr:{rec['addr_key']}")
            if rec['phone_key'] in hub_phones:
                hub_keys_found.add(f"phone:{rec['phone_key']}")
            if rec['account_key'] in hub_accounts:
                hub_keys_found.add(f"account:{rec['account_key']}")
        
        # Count features
        record_count = len(member_records)
        document_count = len(documents)
        
        # Distinct counterparties approximation
        comp_idx = record_to_component.get(member_records[0], -1)
        if comp_idx >= 0:
            comp_size = comp_sizes.get(comp_idx, 0)
            entity_share = record_count / comp_size if comp_size > 0 else 0.0
            distinct_counterparties = -1  # N/A
        else:
            comp_size = 0
            entity_share = 0.0
            distinct_counterparties = -1
        
        # Amount features
        total_amount = sum(amounts)
        avg_amount = total_amount / len(amounts) if amounts else 0.0
        max_amount = max(amounts) if amounts else 0.0
        
        # Amount buckets
        buckets = {
            "0-100": 0,
            "100-1k": 0,
            "1k-10k": 0,
            "10k-100k": 0,
            "100k+": 0
        }
        for amt in amounts:
            if amt < 100:
                buckets["0-100"] += 1
            elif amt < 1000:
                buckets["100-1k"] += 1
            elif amt < 10000:
                buckets["1k-10k"] += 1
            elif amt < 100000:
                buckets["10k-100k"] += 1
            else:
                buckets["100k+"] += 1
        
        # Subdivision source info
        # Find which subdivide_result this entity came from
        sub_source = "unknown"
        sub_model = None
        sub_reason = None
        
        # Try to match by component
        first_rid = member_records[0]
        comp_idx = record_to_component.get(first_rid, -1)
        if comp_idx >= 0:
            for sr in subdivide_results:
                if sr['component_id'] == comp_idx:
                    sub_source = sr.get('source', 'unknown')
                    sub_model = sr.get('llm_model')
                    sub_reason = sr.get('fallback_reason')
                    break
        
        features = EntityFeatures(
            entity_id=entity_id,
            member_records=member_records,
            name_keys=sorted(name_keys),
            addr_keys=sorted(addr_keys),
            phone_keys=sorted(phone_keys),
            account_keys=sorted(account_keys),
            legal_forms=sorted(legal_forms),
            record_count=record_count,
            document_count=document_count,
            distinct_counterparties=distinct_counterparties,
            component_size=comp_size,
            entity_share_in_component=entity_share,
            hub_keys=sorted(hub_keys_found),
            total_amount=total_amount,
            avg_amount=avg_amount,
            max_amount=max_amount,
            amount_buckets=buckets,
            subdivision_source=sub_source,
            llm_model=sub_model,
            fallback_reason=sub_reason
        )
        
        features_list.append(features)
    
    return features_list


def run_features(
    entities_path: str = "entities.json",
    components_path: str = "components.json",
    output_path: str = "base_store.json"
) -> Dict[str, Any]:
    """Run feature extraction pipeline."""
    
    # Load data
    with open(entities_path, 'r') as f:
        entities_data = json.load(f)
    
    with open(components_path, 'r') as f:
        comp_data = json.load(f)
    
    entities = entities_data['entities']
    norm_records = comp_data['normalized_records']
    components = comp_data['components_new']  # Use new rules components
    hub_keys = comp_data['hub_keys_new']  # Use new rules hub keys
    subdivide_results = entities_data.get('subdivide_results', [])
    
    print(f"Loaded {len(entities)} entities, {len(norm_records)} norm records, {len(components)} components")
    print(f"Subdivide results: {len(subdivide_results)} components")
    
    # Build record to component map
    record_to_component = {}
    for ci, comp in enumerate(components):
        for rid in comp:
            record_to_component[rid] = ci
    
    # Extract features
    features = extract_features(entities, norm_records, components, hub_keys, record_to_component, subdivide_results)
    
    print(f"Extracted features for {len(features)} entities")
    
    # Count sources
    source_counts = Counter(f.subdivision_source for f in features)
    print(f"Subdivision sources: {dict(source_counts)}")
    
    # Build base store
    base_store = {}
    for feat in features:
        base_store[feat.entity_id] = asdict(feat)
    
    output = {
        "base_store": base_store,
        "entity_count": len(base_store),
        "total_records": sum(f.record_count for f in features),
        "total_documents": sum(f.document_count for f in features),
        "subdivision_source_distribution": dict(source_counts)
    }
    
    with open(output_path, 'w') as f:
        json.dump(output, f, indent=2)
    
    print(f"Wrote base store to {output_path}")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--entities", type=str, default="entities.json")
    parser.add_argument("--components", type=str, default="components.json")
    parser.add_argument("--output", type=str, default="base_store.json")
    args = parser.parse_args()
    
    run_features(
        entities_path=args.entities,
        components_path=args.components,
        output_path=args.output
    )


if __name__ == "__main__":
    main()