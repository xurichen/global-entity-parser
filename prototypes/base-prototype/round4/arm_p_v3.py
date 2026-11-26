"""
Round 4 V3 Pairwise Scorer — production-shaped module (stdlib only).
Implements the verified V3 configuration with distance-1 and distance-2
near-miss features for account, and distance-1 for phone, with gating.
"""
from __future__ import annotations
import json
import re
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Dict, List, Set, Tuple, Any, Optional


# ============================================================
# Core utilities (reused from round3/arm_p.py)
# ============================================================

def tokenize(text: str) -> Set[str]:
    """Tokenize text into alphanumeric tokens (lowercase)."""
    if not text:
        return set()
    return set(re.findall(r'[a-z0-9]+', text.lower()))


def jaccard(set1: Set[str], set2: Set[str]) -> float:
    """Jaccard similarity between two token sets.
    
    Inherited convention from round3/arm_p.py: both inputs empty returns 1.0.
    Production use should pre-filter empty addresses before relying on
    the near-miss addr gate.
    """
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    return len(set1 & set2) / len(set1 | set2)


def edit_similarity(s1: str, s2: str) -> float:
    """Normalized edit similarity (1 - normalized edit distance).
    
    Inherited convention from round3/arm_p.py: both inputs empty returns 1.0.
    Production use should pre-filter empty addresses before relying on
    the near-miss addr gate.
    """
    if not s1 and not s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    return SequenceMatcher(None, s1.lower(), s2.lower()).ratio()


def levenshtein(a: str, b: str) -> int:
    """Full DP Levenshtein edit distance."""
    if a == b:
        return 0
    la, lb = len(a), len(b)
    if la == 0:
        return lb
    if lb == 0:
        return la
    # Ensure a is the shorter string for space efficiency
    if la > lb:
        a, b, la, lb = b, a, lb, la
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        ai = a[i - 1]
        for j in range(1, lb + 1):
            cost = 0 if ai == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[lb]


# ============================================================
# Feature computation
# ============================================================

DEFAULT_WEIGHTS = {
    "same_account": 10.0,
    "same_phone": 8.0,
    "name_exact": 5.0,
    "name_token_jaccard": 3.0,
    "name_edit_sim": 2.0,
    "addr_token_jaccard": 2.0,
    "name_addr_composite": 3.0,
}


def compute_pair_features(rec1: Dict[str, Any], rec2: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute all pairwise features for two records.
    Returns the 7 base features PLUS near_account_dist and near_phone_dist.
    Near-miss distances are int (0, 1, 2, ...) or None when either field is empty.
    """
    features: Dict[str, Any] = {}

    # Account
    acc1 = rec1.get('raw_account', '')
    acc2 = rec2.get('raw_account', '')
    features['same_account'] = 1.0 if (acc1 and acc2 and acc1 == acc2) else 0.0
    if acc1 and acc2:
        features['near_account_dist'] = levenshtein(acc1, acc2)
    else:
        features['near_account_dist'] = None

    # Phone
    ph1 = rec1.get('raw_phone', '')
    ph2 = rec2.get('raw_phone', '')
    features['same_phone'] = 1.0 if (ph1 and ph2 and ph1 == ph2) else 0.0
    if ph1 and ph2:
        features['near_phone_dist'] = levenshtein(ph1, ph2)
    else:
        features['near_phone_dist'] = None

    # Name
    name1 = rec1.get('raw_name', '')
    name2 = rec2.get('raw_name', '')
    features['name_exact'] = 1.0 if (name1 and name2 and name1 == name2) else 0.0

    name_toks1 = tokenize(name1)
    name_toks2 = tokenize(name2)
    features['name_token_jaccard'] = jaccard(name_toks1, name_toks2)
    features['name_edit_sim'] = edit_similarity(name1, name2)

    # Address
    addr1 = rec1.get('raw_address', '')
    addr2 = rec2.get('raw_address', '')
    addr_toks1 = tokenize(addr1)
    addr_toks2 = tokenize(addr2)
    features['addr_token_jaccard'] = jaccard(addr_toks1, addr_toks2)

    # Composite
    features['name_addr_composite'] = min(features['name_token_jaccard'], features['addr_token_jaccard'])

    return features


def compute_score(features: Dict[str, Any], rec1: Dict[str, Any], rec2: Dict[str, Any],
                  weights: Optional[Dict[str, float]] = None) -> float:
    """
    Compute weighted score from base features, then add gated near-miss bonuses.
    V3 gating rules (from REPORT4.md addendum):
      - Account near-miss: +12 if dist==1, +10 if dist==2, ONLY when same_account==0 AND addr_token_jaccard >= 0.8
      - Phone near-miss: +6 if dist==1, ONLY when same_phone==0 AND (same_account==1 OR addr_token_jaccard >= 0.8)
    """
    if weights is None:
        weights = DEFAULT_WEIGHTS

    # Base weighted score
    score = 0.0
    for feat, weight in weights.items():
        score += features.get(feat, 0.0) * weight

    # V3 near-miss bonuses (gated)
    # Account near-miss
    if features.get('same_account', 0.0) == 0.0:
        d_acc = features.get('near_account_dist')
        if d_acc is not None and features.get('addr_token_jaccard', 0.0) >= 0.8:
            if d_acc == 1:
                score += 12.0
            elif d_acc == 2:
                score += 10.0

    # Phone near-miss
    if features.get('same_phone', 0.0) == 0.0:
        d_ph = features.get('near_phone_dist')
        if d_ph is not None and d_ph == 1:
            if features.get('same_account', 0.0) == 1.0 or features.get('addr_token_jaccard', 0.0) >= 0.8:
                score += 6.0

    return score


# ============================================================
# Clustering (connected components)
# ============================================================

def cluster_from_pairs(record_ids: List[str], same_pairs: Set[Tuple[str, str]]) -> List[List[str]]:
    """Build connected components (clusters) from 'same' pairs."""
    from collections import deque
    adj = defaultdict(set)
    for a, b in same_pairs:
        adj[a].add(b)
        adj[b].add(a)

    for rid in record_ids:
        if rid not in adj:
            adj[rid] = set()

    visited = set()
    clusters = []

    for node in record_ids:
        if node not in visited:
            cluster = []
            queue = deque([node])
            visited.add(node)
            while queue:
                curr = queue.popleft()
                cluster.append(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            clusters.append(cluster)

    return clusters


def subdivide(component_records: List[Dict[str, Any]], t_high: float, weights: Optional[Dict[str, float]] = None) -> List[List[str]]:
    """
    Scorer-only subdivision: connected components over pairs with score >= t_high.
    No LLM adjudication.
    """
    record_ids = [r['record_id'] for r in component_records]
    n = len(record_ids)
    rec_by_id = {r['record_id']: r for r in component_records}

    same_pairs: Set[Tuple[str, str]] = set()

    for i in range(n):
        for j in range(i + 1, n):
            rid1, rid2 = record_ids[i], record_ids[j]
            rec1, rec2 = rec_by_id[rid1], rec_by_id[rid2]
            features = compute_pair_features(rec1, rec2)
            score = compute_score(features, rec1, rec2, weights)
            if score >= t_high:
                same_pairs.add((rid1, rid2))

    return cluster_from_pairs(record_ids, same_pairs)


# ============================================================
# Evaluation & threshold tuning
# ============================================================

def _pairwise_f1(pred_pairs: Set[Tuple[str, str]], true_pairs: Set[Tuple[str, str]]) -> float:
    """Compute pairwise F1 for a single component."""
    tp = len(pred_pairs & true_pairs)
    fp = len(pred_pairs - true_pairs)
    fn = len(true_pairs - pred_pairs)
    p = tp / max(1, tp + fp)
    r = tp / max(1, tp + fn)
    return 2 * p * r / (p + r) if (p + r) > 0 else 0.0


def evaluate_components(components: List[List[Dict[str, Any]]],
                        ground_truth: Dict[str, str],
                        t_high: float, weights: Optional[Dict[str, float]] = None) -> Tuple[float, float, int, int]:
    """
    Evaluate a list of components at threshold t_high.
    Returns (macro_f1, fsr, n_split_controls, n_controls).
    """
    f1s = []
    split_controls = 0
    total_controls = 0

    for comp in components:
        groups = subdivide(comp, t_high, weights)
        ids = [r['record_id'] for r in comp]
        true_entities = {ground_truth[rid] for rid in ids}

        if len(true_entities) == 1:
            # Control component
            total_controls += 1
            if len(groups) > 1:
                split_controls += 1
            continue

        # Multi-entity component: compute pairwise F1
        pred_pairs = set()
        for g in groups:
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    pred_pairs.add(tuple(sorted((g[i], g[j]))))

        true_pairs = set()
        by_ent = defaultdict(list)
        for rid in ids:
            by_ent[ground_truth[rid]].append(rid)
        for ent_ids in by_ent.values():
            for i in range(len(ent_ids)):
                for j in range(i + 1, len(ent_ids)):
                    true_pairs.add(tuple(sorted((ent_ids[i], ent_ids[j]))))

        f1s.append(_pairwise_f1(pred_pairs, true_pairs))

    macro_f1 = sum(f1s) / max(1, len(f1s))
    fsr = split_controls / max(1, total_controls)
    return macro_f1, fsr, split_controls, total_controls


def tune_thresholds(dev_components: List[List[Dict[str, Any]]],
                    ground_truth: Dict[str, str],
                    t_candidates: Tuple[int, ...] = tuple(range(11, 19)),
                    weights: Optional[Dict[str, float]] = None) -> Tuple[float, Dict[str, Any]]:
    """
    Grid search over t_high maximizing: macro_f1 - 2.0 * max(0, fsr - 0.05).
    Returns (best_t_high, report_dict) where report_dict includes per-T dev F1 and FSR.
    """
    best_obj = float('-inf')
    best_t = t_candidates[0]
    report = {"per_threshold": {}}

    for t in t_candidates:
        macro_f1, fsr, split_ctrl, total_ctrl = evaluate_components(dev_components, ground_truth, float(t), weights)
        obj = macro_f1 - 2.0 * max(0.0, fsr - 0.05)
        report["per_threshold"][t] = {
            "dev_macro_f1": round(macro_f1, 6),
            "dev_fsr": round(fsr, 6),
            "split_controls": split_ctrl,
            "total_controls": total_ctrl,
            "objective": round(obj, 6)
        }
        if obj > best_obj:
            best_obj = obj
            best_t = t

    report["best_t_high"] = best_t
    report["best_objective"] = round(best_obj, 6)
    report["t_candidates"] = list(t_candidates)
    return float(best_t), report


# ============================================================
# Config persistence
# ============================================================

def save_config(path: str, weights: Dict[str, float], t_high: float, tune_report: Dict[str, Any]) -> None:
    """Persist weights + thresholds + tuning report as JSON."""
    config = {
        "weights": weights,
        "t_high": t_high,
        "tune_report": tune_report
    }
    with open(path, 'w') as f:
        json.dump(config, f, indent=2)


def load_config(path: str) -> Tuple[Dict[str, float], float, Dict[str, Any]]:
    """Load weights, t_high, and tune_report from JSON."""
    with open(path, 'r') as f:
        config = json.load(f)
    return config["weights"], config["t_high"], config["tune_report"]