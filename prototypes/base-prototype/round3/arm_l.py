#!/usr/bin/env python3
"""
Arm L: Local Gemma 3 4B GGUF via llama-cli with constrained JSON output.
- Temp 0, -c 8192, -n scaled, timeout 600s
- Constrained output via --json-schema (UNAVAILABLE - falls back to fenced-block extraction)
- Stronger prompt with §10 validation contract, grouping signals priority, one synthetic few-shot
- Validation layer: parse -> conservation check -> on failure: one retry -> rule fallback
"""
import json
import subprocess
import time
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Set
from collections import defaultdict

# Paths from SPEC3
MODEL_PATH = Path("/home/hatch/workspace/entity-parsing/models/gemma-3-4b-it-Q4_K_M.gguf")
CLI_PATH = Path("/home/hatch/workspace/entity-parsing/tools/llama.cpp/llama-cli")

# Constrained decoding: --json-schema and --grammar both fail with this llama.cpp version.
# Using probe's approach: strict prompt + last fenced-block extraction.
# This is recorded as 'constrained_decoding_unavailable' in results.
CONSTRAINED_DECODING_AVAILABLE = False

# JSON Schema for constrained output (recorded for reproducibility; not used since constrained decoding unavailable)
JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "groups": {
            "type": "array",
            "items": {
                "type": "array",
                "items": {"type": "string"}
            }
        }
    },
    "required": ["groups"],
    "additionalProperties": False
}

# One synthetic few-shot example (NOT from eval sample)
FEW_SHOT_EXAMPLE = {
    "records": [
        {"id": "REC_A001", "name": "JOHN SMITH", "address": "123 MAIN ST, BOSTON MA 02101", "phone": "+1-617-555-0101", "account": "ACC1001"},
        {"id": "REC_A002", "name": "JOHN SMITH", "address": "123 MAIN STREET, BOSTON MA 02101", "phone": "+1-617-555-0101", "account": "ACC1001"},
        {"id": "REC_A003", "name": "JOHN SMITH", "address": "456 OAK AVE, CAMBRIDGE MA 02139", "phone": "+1-617-555-0102", "account": ""},
        {"id": "REC_B001", "name": "ACME CORP", "address": "789 INDUSTRIAL PKWY, SPRINGFIELD MA 01101", "phone": "+1-413-555-0201", "account": "ACC2001"},
        {"id": "REC_B002", "name": "ACME CORPORATION", "address": "789 INDUSTRIAL PKWY, SPRINGFIELD MA 01101", "phone": "+1-413-555-0201", "account": "ACC2001"},
    ],
    "groups": [["REC_A001", "REC_A002"], ["REC_A003"], ["REC_B001", "REC_B002"]],
    "explanation": "REC_A001+A002: same account ACC1001 (strongest signal). REC_A003: same name but different address, no matching phone/account -> separate entity. REC_B001+B002: same account ACC2001 (strongest), name variant OK."
}

SYSTEM_PROMPT = """You split records into groups. Each group = one real person or company.

VALIDATION CONTRACT (§10) — your output MUST satisfy ALL:
1. Every input record_id appears EXACTLY ONCE in the output groups.
2. No empty groups.
3. Groups ordered by their first record_id (lexicographic).
4. Output ONLY valid JSON in a fenced block: ```json{"groups": [[record_id, ...], ...]}```.

GROUPING SIGNALS (priority order, higher beats lower):
1. SAME account_key (non-empty) → SAME entity (strongest)
2. SAME phone_key (non-empty) → SAME entity (strong)
3. SAME name_key AND same addr_key (both non-empty) → SAME entity
4. Only name_key OR only addr_key match → INSUFFICIENT alone; different entities unless a stronger signal applies.

WORKED EXAMPLE:
Input records:
REC_A001 | name: JOHN SMITH | address: 123 MAIN ST, BOSTON MA 02101 | phone: +1-617-555-0101 | account: ACC1001
REC_A002 | name: JOHN SMITH | address: 123 MAIN STREET, BOSTON MA 02101 | phone: +1-617-555-0101 | account: ACC1001
REC_A003 | name: JOHN SMITH | address: 456 OAK AVE, CAMBRIDGE MA 02139 | phone: +1-617-555-0102 | account: 
REC_B001 | name: ACME CORP | address: 789 INDUSTRIAL PKWY, SPRINGFIELD MA 01101 | phone: +1-413-555-0201 | account: ACC2001
REC_B002 | name: ACME CORPORATION | address: 789 INDUSTRIAL PKWY, SPRINGFIELD MA 01101 | phone: +1-413-555-0201 | account: ACC2001

Correct output:
```json
{"groups": [["REC_A001", "REC_A002"], ["REC_A003"], ["REC_B001", "REC_B002"]]}
```

Reason: A001+A002 share account ACC1001 (signal 1). A003 has same name but different address and no matching phone/account -> separate (signal 4). B001+B002 share account ACC2001 (signal 1), name variant allowed.

Now split the following records. Output ONLY the JSON in a fenced block."""


def build_user_prompt(component_records: List[Dict[str, Any]]) -> str:
    """Build the user prompt with the component's records."""
    lines = []
    for rec in component_records:
        rid = rec['record_id']
        name = rec.get('raw_name', rec.get('name_key', ''))
        addr = rec.get('raw_address', rec.get('addr_key', ''))
        phone = rec.get('raw_phone', rec.get('phone_key', ''))
        account = rec.get('raw_account', rec.get('account_key', ''))
        lines.append(f"{rid} | name: {name} | address: {addr} | phone: {phone} | account: {account}")
    
    return "Split these records into groups, one group per real person or company:\n" + "\n".join(lines) + "\nOutput:"


def build_full_prompt(component_records: List[Dict[str, Any]]) -> str:
    """Build the full prompt with Gemma 3 chat template."""
    user_prompt = build_user_prompt(component_records)
    return (
        f"<start_of_turn>system\n{SYSTEM_PROMPT}<end_of_turn>\n"
        f"<start_of_turn>user\n{user_prompt}<end_of_turn>\n"
        f"<start_of_turn>model\n"
    )


def call_llama_cli(prompt: str, n_predict: int, timeout: int = 600) -> Tuple[Optional[str], Optional[str]]:
    """Call llama-cli without constrained decoding (unavailable). Returns (stdout, error)."""
    prompt_file = Path("/tmp/round3_prompt.txt")
    prompt_file.write_text(prompt)
    
    cmd = [
        str(CLI_PATH),
        "-m", str(MODEL_PATH),
        "-f", str(prompt_file),
        "-n", str(n_predict),
        "-c", "8192",
        "--temp", "0",
        "--no-display-prompt",
        "-t", "4",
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


def extract_groups_from_output(output: str, valid_ids: Set[str]) -> Tuple[Optional[List[List[str]]], Optional[str]]:
    """Extract groups from LLM output using probe's method: last fenced JSON block."""
    import re
    blocks = re.findall(r'```json\s*(\{.*?\})\s*```', output, re.DOTALL)
    if blocks:
        try:
            data = json.loads(blocks[-1])
            groups = data.get("groups", [])
            if not isinstance(groups, list):
                return None, "groups not a list"
            for i, g in enumerate(groups):
                if not isinstance(g, list):
                    return None, f"group {i} not a list"
                for rid in g:
                    if not isinstance(rid, str):
                        return None, f"non-string record_id in group {i}"
            return groups, None
        except json.JSONDecodeError as e:
            pass
    
    try:
        data = json.loads(output.strip())
        groups = data.get("groups", [])
        if not isinstance(groups, list):
            return None, "groups not a list"
        for i, g in enumerate(groups):
            if not isinstance(g, list):
                return None, f"group {i} not a list"
            for rid in g:
                if not isinstance(rid, str):
                    return None, f"non-string record_id in group {i}"
        return groups, None
    except json.JSONDecodeError as e:
        return None, f"JSON parse error: {e}"


def validate_groups(groups: List[List[str]], valid_ids: Set[str]) -> Tuple[bool, Optional[str]]:
    """Validate groups against the §10 contract."""
    seen = set()
    for group in groups:
        if not group:
            return False, "empty group"
        for rid in group:
            if rid not in valid_ids:
                return False, f"invalid record_id: {rid}"
            if rid in seen:
                return False, f"duplicate record_id: {rid}"
            seen.add(rid)
    
    if seen != valid_ids:
        missing = valid_ids - seen
        extra = seen - valid_ids
        return False, f"conservation violated: missing={missing}, extra={extra}"
    
    first_ids = [g[0] for g in groups]
    if first_ids != sorted(first_ids):
        return False, "groups not ordered by first record_id"
    
    return True, None


def rule_fallback(component_records: List[Dict[str, Any]]) -> List[List[str]]:
    """Rule-based fallback (copied from arm_r)."""
    from arm_r import rule_based_subdivide
    return rule_based_subdivide(component_records)


def run_arm_l(component_records: List[Dict[str, Any]], max_retries: int = 1) -> Dict[str, Any]:
    """Run Arm L on a single component with validation and fallback."""
    valid_ids = {r['record_id'] for r in component_records}
    n_records = len(component_records)
    
    n_predict = max(512, min(4096, n_records * 30 + 512))
    
    prompt = build_full_prompt(component_records)
    
    parse_failures = 0
    validation_failures = 0
    retries = 0
    
    for attempt in range(max_retries + 1):
        if attempt > 0:
            retries += 1
        
        start = time.time()
        output, error = call_llama_cli(prompt, n_predict, timeout=600)
        latency = time.time() - start
        
        if error:
            return {
                "groups": rule_fallback(component_records),
                "source": "rule_fallback",
                "fallback_reason": f"llm_error: {error}",
                "parse_failures": parse_failures,
                "validation_failures": validation_failures,
                "retries": retries,
                "latency": latency
            }
        
        groups, parse_error = extract_groups_from_output(output, valid_ids)
        
        if parse_error:
            parse_failures += 1
            if attempt < max_retries:
                continue
            return {
                "groups": rule_fallback(component_records),
                "source": "rule_fallback",
                "fallback_reason": f"parse_failed: {parse_error}",
                "parse_failures": parse_failures,
                "validation_failures": validation_failures,
                "retries": retries,
                "latency": latency
            }
        
        valid, val_error = validate_groups(groups, valid_ids)
        if not valid:
            validation_failures += 1
            if attempt < max_retries:
                continue
            return {
                "groups": rule_fallback(component_records),
                "source": "rule_fallback",
                "fallback_reason": f"validation_failed: {val_error}",
                "parse_failures": parse_failures,
                "validation_failures": validation_failures,
                "retries": retries,
                "latency": latency
            }
        
        return {
            "groups": groups,
            "source": "llm",
            "fallback_reason": None,
            "parse_failures": parse_failures,
            "validation_failures": validation_failures,
            "retries": retries,
            "latency": latency
        }
    
    return {
        "groups": rule_fallback(component_records),
        "source": "rule_fallback",
        "fallback_reason": "max_retries_exceeded",
        "parse_failures": parse_failures,
        "validation_failures": validation_failures,
        "retries": retries,
        "latency": 0
    }


# Exported symbols for evaluate.py
__all__ = ['run_arm_l', 'SYSTEM_PROMPT', 'JSON_SCHEMA', 'CONSTRAINED_DECODING_AVAILABLE']