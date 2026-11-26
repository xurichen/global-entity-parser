#!/usr/bin/env python3
"""
Arm R: Rule-based subdivision (exact reuse of rule_based_subdivide from subdivide.py)
"""
from collections import defaultdict
from typing import List, Dict, Any


def rule_based_subdivide(component_records: List[Dict[str, Any]]) -> List[List[str]]:
    """Rule-based subdivision fallback: group by account_key, then phone_key, then name_key+addr_key.
    
    This is the EXACT function from subdivide.py (round 2), copied without modification.
    """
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


def run_arm_r(component_records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run Arm R on a single component."""
    groups = rule_based_subdivide(component_records)
    return {
        "groups": groups,
        "source": "rule_fallback",
        "fallback_reason": None,
        "parse_failures": 0,
        "validation_failures": 0,
        "retries": 0
    }