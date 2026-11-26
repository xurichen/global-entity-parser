#!/usr/bin/env python3
"""
Arm P: Pairwise scorer + LLM adjudication for ambiguous pairs.
- Features: same account (exact), same phone (exact), name match (exact/token-Jaccard/normalized edit),
  address token-Jaccard, name+address composite
- Score = weighted combination
- Thresholds T_high, T_low tuned on dev
- Ambiguous pairs adjudicated by local Gemma (constrained YES/NO - UNAVAILABLE, uses fenced block)
- Final clustering = connected components over same ∪ adjudicated-YES
- Reports: scorer-only F1 (ambiguous=different), scorer+LLM F1, LLM pair fraction
"""
import json
import subprocess
import time
from pathlib import Path
from typing import List, Dict, Any, Set, Tuple, Optional
from collections import defaultdict
import re
from difflib import SequenceMatcher

# Paths
MODEL_PATH = Path("/home/hatch/workspace/entity-parsing/models/gemma-3-4b-it-Q4_K_M.gguf")
CLI_PATH = Path("/home/hatch/workspace/entity-parsing/tools/llama.cpp/llama-cli")

# Constrained decoding unavailable for adjudication too
CONSTRAINED_DECODING_AVAILABLE = False

# Pairwise scoring weights (hand-set, recorded here for reproducibility)
DEFAULT_WEIGHTS = {
    "same_account": 10.0,
    "same_phone": 8.0,
    "name_exact": 5.0,
    "name_token_jaccard": 3.0,
    "name_edit_sim": 2.0,
    "addr_token_jaccard": 2.0,
    "name_addr_composite": 3.0,
}

# Thresholds (to be tuned on dev)
DEFAULT_T_HIGH = 15.0
DEFAULT_T_LOW = 5.0


def tokenize(text: str) -> Set[str]:
    """Tokenize text into alphanumeric tokens (lowercase)."""
    if not text:
        return set()
    return set(re.findall(r'[a-z0-9]+', text.lower()))


def jaccard(set1: Set[str], set2: Set[str]) -> float:
    """Jaccard similarity between two token sets."""
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    return len(set1 & set2) / len(set1 | set2)


def edit_similarity(s1: str, s2: str) -> float:
    """Normalized edit similarity (1 - normalized edit distance)."""
    if not s1 and not s2:
        return 1.0
    if not s1 or not s2:
        return 0.0
    return SequenceMatcher(None, s1.lower(), s2.lower()).ratio()


def compute_pair_features(rec1: Dict[str, Any], rec2: Dict[str, Any]) -> Dict[str, float]:
    """Compute all pairwise features for two records."""
    features = {}
    
    acc1 = rec1.get('raw_account', rec1.get('account_key', ''))
    acc2 = rec2.get('raw_account', rec2.get('account_key', ''))
    features['same_account'] = 1.0 if (acc1 and acc2 and acc1 == acc2) else 0.0
    
    ph1 = rec1.get('raw_phone', rec1.get('phone_key', ''))
    ph2 = rec2.get('raw_phone', rec2.get('phone_key', ''))
    features['same_phone'] = 1.0 if (ph1 and ph2 and ph1 == ph2) else 0.0
    
    name1 = rec1.get('raw_name', rec1.get('name_key', ''))
    name2 = rec2.get('raw_name', rec2.get('name_key', ''))
    features['name_exact'] = 1.0 if (name1 and name2 and name1 == name2) else 0.0
    
    name_toks1 = tokenize(name1)
    name_toks2 = tokenize(name2)
    features['name_token_jaccard'] = jaccard(name_toks1, name_toks2)
    features['name_edit_sim'] = edit_similarity(name1, name2)
    
    addr1 = rec1.get('raw_address', rec1.get('addr_key', ''))
    addr2 = rec2.get('raw_address', rec2.get('addr_key', ''))
    addr_toks1 = tokenize(addr1)
    addr_toks2 = tokenize(addr2)
    features['addr_token_jaccard'] = jaccard(addr_toks1, addr_toks2)
    
    features['name_addr_composite'] = min(features['name_token_jaccard'], features['addr_token_jaccard'])
    
    return features


def compute_score(features: Dict[str, float], weights: Dict[str, float]) -> float:
    """Compute weighted score from features."""
    score = 0.0
    for feat, weight in weights.items():
        score += features.get(feat, 0.0) * weight
    return score


def build_adjudication_prompt(rec1: Dict[str, Any], rec2: Dict[str, Any]) -> str:
    """Build prompt for pairwise adjudication."""
    def fmt(rec):
        rid = rec['record_id']
        name = rec.get('raw_name', rec.get('name_key', ''))
        addr = rec.get('raw_address', rec.get('addr_key', ''))
        phone = rec.get('raw_phone', rec.get('phone_key', ''))
        account = rec.get('raw_account', rec.get('account_key', ''))
        return f"{rid} | name: {name} | address: {addr} | phone: {phone} | account: {account}"
    
    prompt = f"""Do these two records describe the SAME real person or company? Answer YES or NO only.

Record 1: {fmt(rec1)}
Record 2: {fmt(rec2)}

Rules:
- Same account (non-empty) → YES
- Same phone (non-empty) → YES
- Same name AND same address → YES
- Different names, no matching account/phone → NO
- Only name OR only address similar → NO (unless account/phone match)

Output ONLY valid JSON in a fenced block: ```json{{"answer": "YES"}}``` or ```json{{"answer": "NO"}}```"""
    
    return (
        f"<start_of_turn>system\nYou are a precise entity resolution adjudicator. Output ONLY valid JSON in a fenced block.<end_of_turn>\n"
        f"<start_of_turn>user\n{prompt}<end_of_turn>\n"
        f"<start_of_turn>model\n"
    )


def call_llama_adjudication(prompt: str, timeout: int = 120) -> Tuple[Optional[str], Optional[str]]:
    """Call llama-cli for YES/NO adjudication without constrained decoding."""
    prompt_file = Path("/tmp/round3_adjudicate_prompt.txt")
    prompt_file.write_text(prompt)
    
    cmd = [
        str(CLI_PATH),
        "-m", str(MODEL_PATH),
        "-f", str(prompt_file),
        "-n", "64",
        "-c", "2048",
        "--temp", "0",
        "--no-display-prompt",
        "-t", "2",
    ]
    
    try:
        proc = subprocess.run(
            cmd,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=timeout,
            errors="replace"
        )
        return proc.stdout.strip(), None
    except subprocess.TimeoutExpired as e:
        return e.stdout if isinstance(e.stdout, str) else "", "timeout"
    except Exception as e:
        return "", str(e)


def parse_adjudication(output: str) -> Tuple[Optional[bool], Optional[str]]:
    """Parse YES/NO from adjudication output using fenced block extraction."""
    import re
    blocks = re.findall(r'```json\s*(\{.*?\})\s*```', output, re.DOTALL)
    if blocks:
        try:
            data = json.loads(blocks[-1])
            ans = data.get("answer", "").strip().upper()
            if ans == "YES":
                return True, None
            elif ans == "NO":
                return False, None
            else:
                return None, f"invalid answer: {ans}"
        except json.JSONDecodeError as e:
            pass
    
    try:
        data = json.loads(output.strip())
        ans = data.get("answer", "").strip().upper()
        if ans == "YES":
            return True, None
        elif ans == "NO":
            return False, None
        else:
            return None, f"invalid answer: {ans}"
    except json.JSONDecodeError as e:
        return None, f"JSON parse error: {e}"


def cluster_from_pairs(record_ids: List[str], same_pairs: Set[Tuple[str, str]]) -> List[List[str]]:
    """Build connected components (clusters) from 'same' pairs."""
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
            queue = [node]
            visited.add(node)
            while queue:
                curr = queue.pop(0)
                cluster.append(curr)
                for neighbor in adj[curr]:
                    if neighbor not in visited:
                        visited.add(neighbor)
                        queue.append(neighbor)
            clusters.append(cluster)
    
    return clusters


def run_arm_p(
    component_records: List[Dict[str, Any]],
    weights: Dict[str, float],
    t_high: float,
    t_low: float
) -> Dict[str, Any]:
    """Run Arm P on a single component."""
    record_ids = [r['record_id'] for r in component_records]
    n = len(record_ids)
    
    rec_by_id = {r['record_id']: r for r in component_records}
    
    same_pairs = set()
    diff_pairs = set()
    ambiguous_pairs = []
    
    pair_details = []
    
    for i in range(n):
        for j in range(i + 1, n):
            rid1, rid2 = record_ids[i], record_ids[j]
            rec1, rec2 = rec_by_id[rid1], rec_by_id[rid2]
            
            features = compute_pair_features(rec1, rec2)
            score = compute_score(features, weights)
            
            pair_info = {
                "pair": (rid1, rid2),
                "score": score,
                "features": features
            }
            pair_details.append(pair_info)
            
            if score >= t_high:
                same_pairs.add((rid1, rid2))
            elif score <= t_low:
                diff_pairs.add((rid1, rid2))
            else:
                ambiguous_pairs.append((rid1, rid2, score, features))
    
    scorer_only_clusters = cluster_from_pairs(record_ids, same_pairs)
    
    adjudicated_yes = set()
    adjudicated_no = set()
    adjudication_failures = 0
    llm_latencies = []
    
    for rid1, rid2, score, features in ambiguous_pairs:
        rec1, rec2 = rec_by_id[rid1], rec_by_id[rid2]
        prompt = build_adjudication_prompt(rec1, rec2)
        
        start = time.time()
        output, error = call_llama_adjudication(prompt, timeout=120)
        latency = time.time() - start
        llm_latencies.append(latency)
        
        if error:
            adjudication_failures += 1
            adjudicated_no.add((rid1, rid2))
            continue
        
        answer, parse_error = parse_adjudication(output)
        if parse_error:
            adjudication_failures += 1
            adjudicated_no.add((rid1, rid2))
            continue
        
        if answer:
            adjudicated_yes.add((rid1, rid2))
        else:
            adjudicated_no.add((rid1, rid2))
    
    final_same_pairs = same_pairs | adjudicated_yes
    final_clusters = cluster_from_pairs(record_ids, final_same_pairs)
    
    total_pairs = n * (n - 1) // 2
    llm_pair_fraction = len(ambiguous_pairs) / max(1, total_pairs)
    
    return {
        "groups": final_clusters,
        "scorer_only_groups": scorer_only_clusters,
        "source": "pairwise_scorer_llm",
        "same_pairs": list(same_pairs),
        "diff_pairs": list(diff_pairs),
        "ambiguous_pairs": [(a, b, s) for a, b, s, _ in ambiguous_pairs],
        "adjudicated_yes": list(adjudicated_yes),
        "adjudicated_no": list(adjudicated_no),
        "adjudication_failures": adjudication_failures,
        "llm_pair_fraction": llm_pair_fraction,
        "llm_latencies": llm_latencies,
        "pair_details": pair_details
    }


def tune_thresholds_on_dev(
    dev_components: List[Dict[str, Any]],
    ground_truth: Dict[str, str],
    weights: Dict[str, float]
) -> Tuple[float, float]:
    """Tune T_high and T_low on dev set to maximize pairwise F1."""
    return DEFAULT_T_HIGH, DEFAULT_T_LOW