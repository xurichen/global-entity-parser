#!/usr/bin/env python3
"""Small probe: can local llama.cpp + Gemma 3 4B subdivide base-prototype
components into true entities, with valid JSON?

Motivation: base round 2 (2026-11-23) got 0 real LLM subdivisions —
Gemma 4 / Ling 3.2 via OpenRouter and Ant Ling all failed at the API layer
(330 + 314 + 330 API errors; 1,159 components all rule fallback).
This probe tests a route round 2 never tried: the local GGUF already on
disk (entity-parsing/models/gemma-3-4b-it-Q4_K_M.gguf) via llama-cli,
temp 0, Gemma chat template — the same invocation pattern as
entity_parser/llm_fallback.py.

Sample: 5 small multi-entity components (2 true entities each, 5-9 records)
+ 1 single-entity control, taken deterministically from components.json /
ground_truth.json (round-2 data). Scored on JSON parse, record conservation,
and pairwise F1 vs ground truth.
"""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path("/home/hatch/workspace/base-prototype")
MODELS = Path("/home/hatch/workspace/entity-parsing/models/gemma-3-4b-it-Q4_K_M.gguf")
CLI = Path("/home/hatch/workspace/entity-parsing/tools/llama.cpp/llama-cli")

gt = json.load(open(BASE / "ground_truth.json"))
rec_by_id = {r["record_id"]: r for r in gt["records"]}
true_ent = gt["ground_truth"]
comps = json.load(open(BASE / "components.json"))["components_new"]


def n_true_entities(comp):
    return len({true_ent[r] for r in comp})


# deterministic pick: smallest multi-entity comps with exactly 2 true entities
multi = sorted(
    [c for c in comps if n_true_entities(c) == 2 and 5 <= len(c) <= 9],
    key=lambda c: (len(c), c[0]),
)
single = sorted(
    [c for c in comps if n_true_entities(c) == 1 and 5 <= len(c) <= 9],
    key=lambda c: (len(c), c[0]),
)
picked = [(c, "multi") for c in multi[:5]] + [(single[0], "single")]
print(f"picked {len(picked)} components", flush=True)

SYSTEM = (
    "You split records into groups. Each group is one real person or company. "
    "Records with the same name and matching phone or account belong together. "
    "Records with different names are different people unless the phone AND account both match. "
    "Output ONLY valid JSON, no explanation, no markdown. "
    'Format: {"groups": [["REC_0000001", "REC_0000002"], ["REC_0000003"]]}. '
    "Every record ID must appear exactly once."
)


def build_prompt(comp):
    lines = []
    for rid in comp:
        r = rec_by_id[rid]
        lines.append(
            f"{rid} | name: {r['raw_name']} | address: {r['raw_address']} "
            f"| phone: {r['raw_phone']} | account: {r['raw_account']}"
        )
    user = "Split these records into groups, one group per real person or company:\n" + "\n".join(lines) + "\nOutput:"
    return (
        f"<start_of_turn>system\n{SYSTEM}<end_of_turn>\n"
        f"<start_of_turn>user\n{user}<end_of_turn>\n"
        f"<start_of_turn>model\n"
    )


def extract_json(text):
    # NOTE: llama-cli echoes the prompt, which itself contains an example JSON.
    # First-"{"-to-last-"}" therefore spans the example and fails. Take the
    # LAST fenced json block instead (the model's own answer).
    import re as _re
    blocks = _re.findall(r"```json\s*(\{.*?\})\s*```", text, _re.S)
    if blocks:
        try:
            return json.loads(blocks[-1])
        except json.JSONDecodeError:
            pass
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def pairwise_f1(pred_groups, comp):
    def pairs(groups):
        out = set()
        for g in groups:
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    out.add((g[i], g[j]) if g[i] < g[j] else (g[j], g[i]))
        return out

    true_groups = {}
    for r in comp:
        true_groups.setdefault(true_ent[r], []).append(r)
    pp, tp = pairs(pred_groups), pairs(list(true_groups.values()))
    if not pp and not tp:
        return 1.0
    if not pp or not tp:
        return 0.0
    inter = len(pp & tp)
    prec = inter / len(pp)
    rec = inter / len(tp)
    return 2 * prec * rec / (prec + rec) if prec + rec else 0.0


results = []
for idx, (comp, kind) in enumerate(picked):
    prompt = build_prompt(comp)
    cmd = [
        str(CLI), "-m", str(MODELS), "-p", prompt,
        "-n", "512", "-c", "2048", "--temp", "0",
        "--no-display-prompt", "-t", "2",
    ]
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300, errors="replace")
        raw = proc.stdout.strip()
        rc = proc.returncode
    except subprocess.TimeoutExpired as e:
        raw = e.stdout if isinstance(e.stdout, str) else ""
        rc = "timeout"
    parsed = extract_json(raw) if raw else None
    entry = {
        "component_index": idx,
        "kind": kind,
        "size": len(comp),
        "n_true_entities": n_true_entities(comp),
        "returncode": rc,
        "raw_output": raw[:2000],
        "parsed": parsed,
    }
    if parsed and isinstance(parsed.get("groups"), list):
        flat = [r for g in parsed["groups"] for r in g]
        entry["conserved"] = sorted(flat) == sorted(comp)
        entry["n_pred_groups"] = len(parsed["groups"])
        entry["pairwise_f1"] = round(pairwise_f1(parsed["groups"], comp), 4)
    else:
        entry["conserved"] = False
        entry["n_pred_groups"] = None
        entry["pairwise_f1"] = None
    results.append(entry)
    print(
        f"[{idx}] {kind} size={len(comp)} true_ent={entry['n_true_entities']} "
        f"parsed={parsed is not None} conserved={entry['conserved']} "
        f"pred_groups={entry['n_pred_groups']} f1={entry['pairwise_f1']} rc={rc}",
        flush=True,
    )

out = {"model": "gemma-3-4b-it-Q4_K_M.gguf (local llama-cli, temp 0)",
       "results": results}
json.dump(out, open(BASE / "local_subdivide_probe.json", "w"), ensure_ascii=False, indent=2)
n_parsed = sum(1 for r in results if r["parsed"] is not None)
n_ok = sum(1 for r in results if r["conserved"] and r["pairwise_f1"] == 1.0)
print(f"SUMMARY: parsed {n_parsed}/{len(results)}, exact+conserved {n_ok}/{len(results)}")
