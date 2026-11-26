# Round 3 Report: Subdivision Three Arms Head-to-Head

Date: 2026-11-23 | Seed: 20261123

## 1. Verdict per Arm (Selection Criterion)

> An AI arm **beats rules** iff, on the test half:
> - its multi pairwise F1 > Arm R's multi pairwise F1, AND
> - its control false-split rate ≤ Arm R's + 5 percentage points.

**Arm R (Rules — baseline):**
- Test multi pairwise F1: **0.6461**
- Test control false-split rate: **0.0000**

**Arm L (Local Gemma 3 4B):**
- Test multi pairwise F1: **0.6750**
- Test control false-split rate: **0.0000**
- Beats rules? **YES**

**Arm P (Pairwise Scorer + LLM Adjudication):**
- Test multi pairwise F1: **0.9508**
- Test control false-split rate: **0.1667**
- Beats rules? **NO**

## 2. Headline Test-Half Metrics

| Arm | Pairwise P | Pairwise R | Pairwise F1 | B-cubed F1 | Control FSR | Over-split | Under-split |
|-----|------------|------------|-------------|------------|-------------|------------|-------------|
| R (Rules) | 0.4962 | 0.9976 | 0.6461 | 0.6701 | 0.0000 | 0 | 27 |
| L (Local LLM) | 0.5437 | 0.9826 | 0.6750 | 0.7001 | 0.0000 | 1 | 23 |
| P (Pairwise+LLM) | 0.9518 | 0.9536 | 0.9508 | 0.9563 | 0.1667 | 10 | 9 |

## 3. Full-Sample Metrics (Dev-Tuned)

| Arm | Pairwise P | Pairwise R | Pairwise F1 | B-cubed F1 | Control FSR | Over-split | Under-split |
|-----|------------|------------|-------------|------------|-------------|------------|-------------|
| R (Rules) | 0.4823 | 0.9988 | 0.6371 | 0.6626 | 0.0000 | 0 | 57 |
| L (Local LLM) | N/A (timing guardrail) | N/A | N/A | N/A | N/A | N/A | N/A |
| P (Pairwise+LLM) | 0.9445 | 0.9752 | 0.9578 | 0.9627 | 0.1356 | 12 | 25 |

## 4. Ablation: Arm P Scorer-Only vs Scorer+LLM

**Scorer-only (ambiguous=different) on test:**
- Pairwise F1: 0.9508
- Control FSR: 0.1667

**Scorer+LLM (adjudicated) on test:**
- Pairwise F1: 0.9508
- Control FSR: 0.1667

**LLM-adjudicated pair fraction:** 0.1377
  (fraction of all record pairs that fell in the ambiguous band and required LLM adjudication)

## 5. Arm L Details

**Conservation / Retry / Fallback counts (test half):**
- Parse failures: 4
- Validation failures: 44
- Retries: 24
- Rule fallbacks: 24
- LLM successes: 5

**Latency (test half):**
- Mean: 335.6s
- Median: 334.1s
- Total: 9732.4s

### ⚠ TIMING GUARDRAIL TRIGGERED

- Average latency per component (first 5): 370.5s
- Projected full-sample time: 12.1 hours (> 3h threshold)
- Arm L reduced from 118 to 29 components
- Priority order: test_multi, dev_multi, test_control, dev_control
- Full-sample Arm L metrics are NOT reported (only subsample)

### Arm L Prompt (exact)
```
You split records into groups. Each group = one real person or company.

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

Now split the following records. Output ONLY the JSON in a fenced block.
```

### Arm L JSON Schema (exact)
```json
{
  "type": "object",
  "properties": {
    "groups": {
      "type": "array",
      "items": {
        "type": "array",
        "items": {
          "type": "string"
        }
      }
    }
  },
  "required": [
    "groups"
  ],
  "additionalProperties": false
}
```

## 6. Arm P Details

### Pairwise Scoring Weights

- same_account: 10.0
- same_phone: 8.0
- name_exact: 5.0
- name_token_jaccard: 3.0
- name_edit_sim: 2.0
- addr_token_jaccard: 2.0
- name_addr_composite: 3.0

### Thresholds (tuned on dev)
- T_high = 15.0
- T_low = 5.0

### Features
- same_account (exact, non-empty)
- same_phone (exact, non-empty)
- name_exact (exact string match)
- name_token_jaccard (token-level Jaccard)
- name_edit_sim (normalized edit similarity)
- addr_token_jaccard (token-level Jaccard on address)
- name_addr_composite (min of name and address Jaccard)

## 7. Failure Taxonomy (≥3 Concrete Mis-split Components)

### Arm R — Worst Mis-splits on Test Multi

#### Component 176 (pairwise F1 = 0.3301)

**Records:**
- REC_0001752: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001761: entity=ENT_000184, name="Mard Jackson", addr="Sao Paulo 79993, 803 Spring St", phone="+62-21-12345678", account="ACC356805216"
- REC_0001759: entity=ENT_000184, name="Mark Jackson", addr="sao paulo 79993, 803 spring st", phone="+62-21-12345678", account="ACC356805216"
- REC_0001762: entity=ENT_000184, name="Mark Jackson", addr="SAO PAULO 79993, 803 SPRING ST", phone="+62-21-12345678", account="ACC356805216"
- REC_0001763: entity=ENT_000184, name="J. Mark", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001760: entity=ENT_000184, name="Mark Jackson", addr="Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001755: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001756: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001754: entity=ENT_000184, name="Mark Jackson", addr="803 spring st, sao paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001753: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345478", account="ACC356805216"
- REC_0001758: entity=ENT_000184, name="MARK JACKSON", addr="Sao Paulo 79993, 803 Spring St", phone="+62-21-12345678", account="ACC356805216"
- REC_0001757: entity=ENT_000184, name="M@rk J@ck50n", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0002059: entity=ENT_000216, name="Systems", addr="812 maple dr, rio de janeiro 74q52", phone="+62-21-12345478", account="ACC128222260"
- REC_0002613: entity=ENT_000276, name="株式会社 Global Industries", addr="69 Elm Blnd, Nice 14400", phone="+62-21-12345478", account="ACC579362443"
- REC_0002304: entity=ENT_000242, name="P. Nguyen", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12345478", account="ACC258672959"
- REC_0002060: entity=ENT_000216, name="Systems", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002064: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002057: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002055: entity=ENT_000216, name="Systems  AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002058: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002062: entity=ENT_000216, name="Systems  AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002056: entity=ENT_000216, name="Systems Ltda.", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002063: entity=ENT_000216, name="Systems", addr="Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002619: entity=ENT_000276, name="Global Industries AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002611: entity=ENT_000276, name="global industries ag", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002615: entity=ENT_000276, name="Globxl Industries Ltd", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002614: entity=ENT_000276, name="Global Industries AG", addr="69 elm blvd, nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002612: entity=ENT_000276, name="Global Industries AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002617: entity=ENT_000276, name="Global Industries AG", addr="Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002618: entity=ENT_000276, name="GLOBAL  INDUSTRIES  AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002300: entity=ENT_000242, name="Nguyen, Patricia", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12945678", account="ACC258672959"
- REC_0002301: entity=ENT_000242, name="Patricia Nguyen", addr="LOS ANGELES 59832, 537 SUNRISE LN", phone="+62-21-12345678", account="ACC258672959"
- REC_0002302: entity=ENT_000242, name="Patricia K. Nguyen", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12345678", account="ACC258672959"
- REC_0002303: entity=ENT_000242, name="Patricia Nguyea", addr="537 SUNRISE LN, LOS ANGELES 59832", phone="+62-21-12345678", account="ACC258672959"
- REC_0002061: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128221260"
- REC_0002616: entity=ENT_000276, name="Global Industries", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579365443"
- REC_0001835: entity=ENT_000192, name="Partners  CV", addr="631 Main St, Makassar", phone="+62-21-12945678", account="ACC374796224"
- REC_0001828: entity=ENT_000192, name="有限公司  Partners", addr="631 Main St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001827: entity=ENT_000192, name="Partners", addr="631 Main St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001830: entity=ENT_000192, name="partners", addr="631 Main St", phone="+62-21-12345678", account="ACC374796224"
- REC_0001836: entity=ENT_000192, name="Partners", addr="Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001837: entity=ENT_000192, name="Koperasi Partners", addr="631 MAIN ST, MAKASSAR 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001838: entity=ENT_000192, name="合名会社 Partners", addr="Makassar 12490, 631 Main St", phone="+62-21-12345678", account="ACC374796224"
- REC_0001831: entity=ENT_000192, name="Partners  CV", addr="Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001829: entity=ENT_000192, name="Partners PLLC", addr="Makassar 12490", phone="+02-21-12345678", account="ACC374796224"
- REC_0001833: entity=ENT_000192, name="partners  cv", addr="631uMain St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001832: entity=ENT_000192, name="Partners", addr="631 Main St, Makassar", phone="+62-21-12345678", account="ACC374796224"
- REC_0001834: entity=ENT_000192, name="株式会社 PARTNERS", addr="631 main st, makassar 12490", phone="+62-21-12345678", account="ACC374796224"

**True groups:**
- ENT_000184: ['REC_0001752', 'REC_0001761', 'REC_0001759', 'REC_0001762', 'REC_0001763', 'REC_0001760', 'REC_0001755', 'REC_0001756', 'REC_0001754', 'REC_0001753', 'REC_0001758', 'REC_0001757']
- ENT_000216: ['REC_0002059', 'REC_0002060', 'REC_0002064', 'REC_0002057', 'REC_0002055', 'REC_0002058', 'REC_0002062', 'REC_0002056', 'REC_0002063', 'REC_0002061']
- ENT_000276: ['REC_0002613', 'REC_0002619', 'REC_0002611', 'REC_0002615', 'REC_0002614', 'REC_0002612', 'REC_0002617', 'REC_0002618', 'REC_0002616']
- ENT_000242: ['REC_0002304', 'REC_0002300', 'REC_0002301', 'REC_0002302', 'REC_0002303']
- ENT_000192: ['REC_0001835', 'REC_0001828', 'REC_0001827', 'REC_0001830', 'REC_0001836', 'REC_0001837', 'REC_0001838', 'REC_0001831', 'REC_0001829', 'REC_0001833', 'REC_0001832', 'REC_0001834']

**Predicted groups:**
- Group 0: ['REC_0002615', 'REC_0001757', 'REC_0002056', 'REC_0002619', 'REC_0002058', 'REC_0001836', 'REC_0002061', 'REC_0001828', 'REC_0001837', 'REC_0002613', 'REC_0001758', 'REC_0002616', 'REC_0002055', 'REC_0001833', 'REC_0002303', 'REC_0002063', 'REC_0001756', 'REC_0001827', 'REC_0002060', 'REC_0002301', 'REC_0002614', 'REC_0002611', 'REC_0001831', 'REC_0001760', 'REC_0002057', 'REC_0001762', 'REC_0001832', 'REC_0001755', 'REC_0001759', 'REC_0001761', 'REC_0002062', 'REC_0002612', 'REC_0002302', 'REC_0001838', 'REC_0002064', 'REC_0001830', 'REC_0001752', 'REC_0001834', 'REC_0002618', 'REC_0001754', 'REC_0002617', 'REC_0001763', 'REC_0001753', 'REC_0002059', 'REC_0001829', 'REC_0001835', 'REC_0002304', 'REC_0002300']

---

#### Component 501 (pairwise F1 = 0.4630)

**Records:**
- REC_0004966: entity=ENT_000524, name="George T. Jackson", addr="jl. sudirman no. 1, jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004974: entity=ENT_000524, name="George T. Jackson", addr="Jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004970: entity=ENT_000524, name="jackson, george t.", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004967: entity=ENT_000524, name="George e. Jackson", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+33-626-9535166", account="ACC578413078"
- REC_0011717: entity=POISON_BRIDGE_43, name="robert hill", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC233306531"
- REC_0004971: entity=ENT_000524, name="G30rg3 q. J@ck50n", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+34-626-9535166", account="ACC578413078"
- REC_0004973: entity=ENT_000524, name="George T. Jackson", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004968: entity=ENT_000524, name="George T. Jackson", addr="Jl. Sudirman No. 1, Jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004969: entity=ENT_000524, name="GEORGE T. JACKSON", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004972: entity=ENT_000524, name="Jackson, George T.", addr="jl. sudirman no. 1, jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0010906: entity=ENT_001147, name="Robert Hill", addr="Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010910: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010909: entity=ENT_001147, name="Robert Hill", addr="286 cedar ln, cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010914: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010908: entity=ENT_001147, name="有限公司 Robert Hill", addr="286 cedar ln, cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010912: entity=ENT_001147, name="ROBERT HILL", addr="Cologne 12367, 286 Cedar Ln", phone="+49-281-5934928", account="ACC233306531"
- REC_0010911: entity=ENT_001147, name="ROBERT HILL", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010919: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010915: entity=ENT_001147, name="Robert Hill e.V.", addr="286 cedar ln, cologne", phone="+49-281-5934928", account="ACC233306531"
- REC_0010917: entity=ENT_001147, name="合資会社 Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010913: entity=ENT_001147, name="robert hill eurl", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010920: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010907: entity=ENT_001147, name="ROBERT HILL", addr="286 CEDAR LN, COLOGNE 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010918: entity=ENT_001147, name="Robert Hill Inc", addr="Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010916: entity=ENT_001147, name="Robert Hill KG", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0011674: entity=POISON_BRIDGE_0, name="B. L0P3Z", addr="Cologne 12367", phone="+49-281-5934928", account="ACC547918677"
- REC_0008075: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008078: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008080: entity=ENT_000848, name="Barbara Lopez EURL", addr="Brasilia 49343, 3 Maple Dr", phone="+1-227-5826621", account="ACC547918677"
- REC_0008082: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008079: entity=ENT_000848, name="Barbara Lopez", addr="Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008081: entity=ENT_000848, name="BARBARA LOPEZ", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008077: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008076: entity=ENT_000848, name="Barbara  Lopez  LLP", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"

**True groups:**
- ENT_000524: ['REC_0004966', 'REC_0004974', 'REC_0004970', 'REC_0004967', 'REC_0004971', 'REC_0004973', 'REC_0004968', 'REC_0004969', 'REC_0004972']
- POISON_BRIDGE_43: ['REC_0011717']
- ENT_001147: ['REC_0010906', 'REC_0010910', 'REC_0010909', 'REC_0010914', 'REC_0010908', 'REC_0010912', 'REC_0010911', 'REC_0010919', 'REC_0010915', 'REC_0010917', 'REC_0010913', 'REC_0010920', 'REC_0010907', 'REC_0010918', 'REC_0010916']
- POISON_BRIDGE_0: ['REC_0011674']
- ENT_000848: ['REC_0008075', 'REC_0008078', 'REC_0008080', 'REC_0008082', 'REC_0008079', 'REC_0008081', 'REC_0008077', 'REC_0008076']

**Predicted groups:**
- Group 0: ['REC_0010920', 'REC_0010910', 'REC_0010911', 'REC_0011674', 'REC_0010909', 'REC_0010906', 'REC_0010907', 'REC_0010915', 'REC_0010918', 'REC_0010916', 'REC_0010912', 'REC_0010914', 'REC_0011717', 'REC_0010908', 'REC_0010913', 'REC_0010919', 'REC_0010917', 'REC_0008079', 'REC_0008081', 'REC_0008082', 'REC_0008078', 'REC_0008075', 'REC_0008080', 'REC_0008076', 'REC_0008077', 'REC_0004970', 'REC_0004972', 'REC_0004966', 'REC_0004967', 'REC_0004968', 'REC_0004973', 'REC_0004969', 'REC_0004974', 'REC_0004971']

---

#### Component 138 (pairwise F1 = 0.4754)

**Records:**
- REC_0001314: entity=ENT_000140, name="Patricia Rodriguez", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001315: entity=ENT_000140, name="P@7R1C1@ R0DR1GU3Z", addr="sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001319: entity=ENT_000140, name="Patricia Rodriguez", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001317: entity=ENT_000140, name="PATRICIA RODRIGUEZ", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001318: entity=ENT_000140, name="patricia rodriguez", addr="Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001321: entity=ENT_000140, name="Rodriguez, J. Patricia", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001322: entity=ENT_000140, name="Patricia Rodriguez", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001323: entity=ENT_000140, name="P. R0DR1GU3Z", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001324: entity=ENT_000140, name="P@7r1c1@ R0dr1gu3z", addr="539 Elm Blvd, Sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0001320: entity=ENT_000140, name="Patricia Rodriguez", addr="Sheffield 18330", phone="+62-21-12345676", account="ACC611365210"
- REC_0001316: entity=ENT_000140, name="P. codriguez", addr="539 elm blvd, sheffield 18330", phone="+62-21-12345678", account="ACC611365210"
- REC_0002290: entity=ENT_000240, name="Masy White", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345676", account="ACC955508961"
- REC_0002356: entity=ENT_000249, name="B377y 7h0sp50n", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345676", account="ACC408840720"
- REC_0002289: entity=ENT_000240, name="White, Mary", addr="113 VALLEY RD, TOULOUSE 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002283: entity=ENT_000240, name="White, Mary", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002286: entity=ENT_000240, name="mary white", addr="113 VALLEY RD, TOULOUSE 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002287: entity=ENT_000240, name="mary whiqe", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002285: entity=ENT_000240, name="mary white", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002288: entity=ENT_000240, name="M@ry Wh173", addr="113 VALLEY RD, TOULOUSE 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002292: entity=ENT_000240, name="Mary White", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002291: entity=ENT_000240, name="Mary White", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002284: entity=ENT_000240, name="Mary White", addr="113 Valley Rd, Toulouse 50327", phone="+62-21-12345678", account="ACC955508961"
- REC_0002364: entity=ENT_000249, name="Betty Thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002361: entity=ENT_000249, name="Betty Thompson", addr="824 Mople Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002357: entity=ENT_000249, name="Betty Thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-22345678", account="ACC408840720"
- REC_0002355: entity=ENT_000249, name="Betty Thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002362: entity=ENT_000249, name="Betty Thompson", addr="824 MAPLE DR, FORTALEZA 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002360: entity=ENT_000249, name="betty thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002354: entity=ENT_000249, name="Betty Thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"
- REC_0002358: entity=ENT_000249, name="Betty Thompson", addr="Forraleza 15513, 824 Maple Dr", phone="+62-21-12345678", account="ACC408840720"
- REC_0002359: entity=ENT_000249, name="Betty Thompson", addr="824 Maple Dr, Fortaleza 15513", phone="+62-21-12345678", account="ACC408840720"

**True groups:**
- ENT_000140: ['REC_0001314', 'REC_0001315', 'REC_0001319', 'REC_0001317', 'REC_0001318', 'REC_0001321', 'REC_0001322', 'REC_0001323', 'REC_0001324', 'REC_0001320', 'REC_0001316']
- ENT_000240: ['REC_0002290', 'REC_0002289', 'REC_0002283', 'REC_0002286', 'REC_0002287', 'REC_0002285', 'REC_0002288', 'REC_0002292', 'REC_0002291', 'REC_0002284']
- ENT_000249: ['REC_0002356', 'REC_0002364', 'REC_0002361', 'REC_0002357', 'REC_0002355', 'REC_0002362', 'REC_0002360', 'REC_0002354', 'REC_0002358', 'REC_0002359']

**Predicted groups:**
- Group 0: ['REC_0001316', 'REC_0001322', 'REC_0002354', 'REC_0002361', 'REC_0002362', 'REC_0001321', 'REC_0002292', 'REC_0002355', 'REC_0001318', 'REC_0001320', 'REC_0001319', 'REC_0002285', 'REC_0002291', 'REC_0002284', 'REC_0002287', 'REC_0002289', 'REC_0001324', 'REC_0001314', 'REC_0002359', 'REC_0002364', 'REC_0001315', 'REC_0001323', 'REC_0001317', 'REC_0002358', 'REC_0002283', 'REC_0002288', 'REC_0002286', 'REC_0002360', 'REC_0002357', 'REC_0002356', 'REC_0002290']

---

### Arm L — Worst Mis-splits on Test Multi

#### Component 176 (pairwise F1 = 0.3301)

**Records:**
- REC_0001752: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001761: entity=ENT_000184, name="Mard Jackson", addr="Sao Paulo 79993, 803 Spring St", phone="+62-21-12345678", account="ACC356805216"
- REC_0001759: entity=ENT_000184, name="Mark Jackson", addr="sao paulo 79993, 803 spring st", phone="+62-21-12345678", account="ACC356805216"
- REC_0001762: entity=ENT_000184, name="Mark Jackson", addr="SAO PAULO 79993, 803 SPRING ST", phone="+62-21-12345678", account="ACC356805216"
- REC_0001763: entity=ENT_000184, name="J. Mark", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001760: entity=ENT_000184, name="Mark Jackson", addr="Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001755: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001756: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001754: entity=ENT_000184, name="Mark Jackson", addr="803 spring st, sao paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0001753: entity=ENT_000184, name="Mark Jackson", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345478", account="ACC356805216"
- REC_0001758: entity=ENT_000184, name="MARK JACKSON", addr="Sao Paulo 79993, 803 Spring St", phone="+62-21-12345678", account="ACC356805216"
- REC_0001757: entity=ENT_000184, name="M@rk J@ck50n", addr="803 Spring St, Sao Paulo 79993", phone="+62-21-12345678", account="ACC356805216"
- REC_0002059: entity=ENT_000216, name="Systems", addr="812 maple dr, rio de janeiro 74q52", phone="+62-21-12345478", account="ACC128222260"
- REC_0002613: entity=ENT_000276, name="株式会社 Global Industries", addr="69 Elm Blnd, Nice 14400", phone="+62-21-12345478", account="ACC579362443"
- REC_0002304: entity=ENT_000242, name="P. Nguyen", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12345478", account="ACC258672959"
- REC_0002060: entity=ENT_000216, name="Systems", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002064: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002057: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002055: entity=ENT_000216, name="Systems  AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002058: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002062: entity=ENT_000216, name="Systems  AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002056: entity=ENT_000216, name="Systems Ltda.", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002063: entity=ENT_000216, name="Systems", addr="Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128222260"
- REC_0002619: entity=ENT_000276, name="Global Industries AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002611: entity=ENT_000276, name="global industries ag", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002615: entity=ENT_000276, name="Globxl Industries Ltd", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002614: entity=ENT_000276, name="Global Industries AG", addr="69 elm blvd, nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002612: entity=ENT_000276, name="Global Industries AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002617: entity=ENT_000276, name="Global Industries AG", addr="Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002618: entity=ENT_000276, name="GLOBAL  INDUSTRIES  AG", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579362443"
- REC_0002300: entity=ENT_000242, name="Nguyen, Patricia", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12945678", account="ACC258672959"
- REC_0002301: entity=ENT_000242, name="Patricia Nguyen", addr="LOS ANGELES 59832, 537 SUNRISE LN", phone="+62-21-12345678", account="ACC258672959"
- REC_0002302: entity=ENT_000242, name="Patricia K. Nguyen", addr="537 Sunrise Ln, Los Angeles 59832", phone="+62-21-12345678", account="ACC258672959"
- REC_0002303: entity=ENT_000242, name="Patricia Nguyea", addr="537 SUNRISE LN, LOS ANGELES 59832", phone="+62-21-12345678", account="ACC258672959"
- REC_0002061: entity=ENT_000216, name="Systems AG", addr="812 Maple Dr, Rio de Janeiro 74752", phone="+62-21-12345678", account="ACC128221260"
- REC_0002616: entity=ENT_000276, name="Global Industries", addr="69 Elm Blvd, Nice 14400", phone="+62-21-12345678", account="ACC579365443"
- REC_0001835: entity=ENT_000192, name="Partners  CV", addr="631 Main St, Makassar", phone="+62-21-12945678", account="ACC374796224"
- REC_0001828: entity=ENT_000192, name="有限公司  Partners", addr="631 Main St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001827: entity=ENT_000192, name="Partners", addr="631 Main St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001830: entity=ENT_000192, name="partners", addr="631 Main St", phone="+62-21-12345678", account="ACC374796224"
- REC_0001836: entity=ENT_000192, name="Partners", addr="Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001837: entity=ENT_000192, name="Koperasi Partners", addr="631 MAIN ST, MAKASSAR 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001838: entity=ENT_000192, name="合名会社 Partners", addr="Makassar 12490, 631 Main St", phone="+62-21-12345678", account="ACC374796224"
- REC_0001831: entity=ENT_000192, name="Partners  CV", addr="Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001829: entity=ENT_000192, name="Partners PLLC", addr="Makassar 12490", phone="+02-21-12345678", account="ACC374796224"
- REC_0001833: entity=ENT_000192, name="partners  cv", addr="631uMain St, Makassar 12490", phone="+62-21-12345678", account="ACC374796224"
- REC_0001832: entity=ENT_000192, name="Partners", addr="631 Main St, Makassar", phone="+62-21-12345678", account="ACC374796224"
- REC_0001834: entity=ENT_000192, name="株式会社 PARTNERS", addr="631 main st, makassar 12490", phone="+62-21-12345678", account="ACC374796224"

**True groups:**
- ENT_000184: ['REC_0001752', 'REC_0001761', 'REC_0001759', 'REC_0001762', 'REC_0001763', 'REC_0001760', 'REC_0001755', 'REC_0001756', 'REC_0001754', 'REC_0001753', 'REC_0001758', 'REC_0001757']
- ENT_000216: ['REC_0002059', 'REC_0002060', 'REC_0002064', 'REC_0002057', 'REC_0002055', 'REC_0002058', 'REC_0002062', 'REC_0002056', 'REC_0002063', 'REC_0002061']
- ENT_000276: ['REC_0002613', 'REC_0002619', 'REC_0002611', 'REC_0002615', 'REC_0002614', 'REC_0002612', 'REC_0002617', 'REC_0002618', 'REC_0002616']
- ENT_000242: ['REC_0002304', 'REC_0002300', 'REC_0002301', 'REC_0002302', 'REC_0002303']
- ENT_000192: ['REC_0001835', 'REC_0001828', 'REC_0001827', 'REC_0001830', 'REC_0001836', 'REC_0001837', 'REC_0001838', 'REC_0001831', 'REC_0001829', 'REC_0001833', 'REC_0001832', 'REC_0001834']

**Predicted groups:**
- Group 0: ['REC_0002300', 'REC_0002304', 'REC_0002303', 'REC_0001835', 'REC_0002301', 'REC_0002302', 'REC_0002613', 'REC_0001753', 'REC_0002059', 'REC_0001837', 'REC_0001754', 'REC_0002619', 'REC_0001758', 'REC_0002060', 'REC_0001833', 'REC_0002064', 'REC_0001827', 'REC_0001828', 'REC_0002062', 'REC_0001763', 'REC_0001836', 'REC_0001755', 'REC_0002612', 'REC_0001838', 'REC_0002611', 'REC_0002061', 'REC_0001830', 'REC_0002058', 'REC_0001752', 'REC_0001757', 'REC_0002615', 'REC_0001762', 'REC_0002614', 'REC_0001760', 'REC_0001759', 'REC_0002616', 'REC_0002056', 'REC_0001761', 'REC_0002063', 'REC_0002617', 'REC_0002057', 'REC_0001756', 'REC_0001832', 'REC_0001831', 'REC_0002618', 'REC_0001834', 'REC_0002055', 'REC_0001829']

---

#### Component 501 (pairwise F1 = 0.4630)

**Records:**
- REC_0004966: entity=ENT_000524, name="George T. Jackson", addr="jl. sudirman no. 1, jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004974: entity=ENT_000524, name="George T. Jackson", addr="Jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004970: entity=ENT_000524, name="jackson, george t.", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004967: entity=ENT_000524, name="George e. Jackson", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+33-626-9535166", account="ACC578413078"
- REC_0011717: entity=POISON_BRIDGE_43, name="robert hill", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC233306531"
- REC_0004971: entity=ENT_000524, name="G30rg3 q. J@ck50n", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+34-626-9535166", account="ACC578413078"
- REC_0004973: entity=ENT_000524, name="George T. Jackson", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004968: entity=ENT_000524, name="George T. Jackson", addr="Jl. Sudirman No. 1, Jakarta", phone="+33-626-9535166", account="ACC578413078"
- REC_0004969: entity=ENT_000524, name="GEORGE T. JACKSON", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0004972: entity=ENT_000524, name="Jackson, George T.", addr="jl. sudirman no. 1, jakarta 10220", phone="+33-626-9535166", account="ACC578413078"
- REC_0010906: entity=ENT_001147, name="Robert Hill", addr="Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010910: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010909: entity=ENT_001147, name="Robert Hill", addr="286 cedar ln, cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010914: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010908: entity=ENT_001147, name="有限公司 Robert Hill", addr="286 cedar ln, cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010912: entity=ENT_001147, name="ROBERT HILL", addr="Cologne 12367, 286 Cedar Ln", phone="+49-281-5934928", account="ACC233306531"
- REC_0010911: entity=ENT_001147, name="ROBERT HILL", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010919: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010915: entity=ENT_001147, name="Robert Hill e.V.", addr="286 cedar ln, cologne", phone="+49-281-5934928", account="ACC233306531"
- REC_0010917: entity=ENT_001147, name="合資会社 Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010913: entity=ENT_001147, name="robert hill eurl", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010920: entity=ENT_001147, name="Robert Hill", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010907: entity=ENT_001147, name="ROBERT HILL", addr="286 CEDAR LN, COLOGNE 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010918: entity=ENT_001147, name="Robert Hill Inc", addr="Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0010916: entity=ENT_001147, name="Robert Hill KG", addr="286 Cedar Ln, Cologne 12367", phone="+49-281-5934928", account="ACC233306531"
- REC_0011674: entity=POISON_BRIDGE_0, name="B. L0P3Z", addr="Cologne 12367", phone="+49-281-5934928", account="ACC547918677"
- REC_0008075: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008078: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008080: entity=ENT_000848, name="Barbara Lopez EURL", addr="Brasilia 49343, 3 Maple Dr", phone="+1-227-5826621", account="ACC547918677"
- REC_0008082: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008079: entity=ENT_000848, name="Barbara Lopez", addr="Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008081: entity=ENT_000848, name="BARBARA LOPEZ", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008077: entity=ENT_000848, name="Barbara Lopez", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"
- REC_0008076: entity=ENT_000848, name="Barbara  Lopez  LLP", addr="3 Maple Dr, Brasilia 49343", phone="+1-227-5826621", account="ACC547918677"

**True groups:**
- ENT_000524: ['REC_0004966', 'REC_0004974', 'REC_0004970', 'REC_0004967', 'REC_0004971', 'REC_0004973', 'REC_0004968', 'REC_0004969', 'REC_0004972']
- POISON_BRIDGE_43: ['REC_0011717']
- ENT_001147: ['REC_0010906', 'REC_0010910', 'REC_0010909', 'REC_0010914', 'REC_0010908', 'REC_0010912', 'REC_0010911', 'REC_0010919', 'REC_0010915', 'REC_0010917', 'REC_0010913', 'REC_0010920', 'REC_0010907', 'REC_0010918', 'REC_0010916']
- POISON_BRIDGE_0: ['REC_0011674']
- ENT_000848: ['REC_0008075', 'REC_0008078', 'REC_0008080', 'REC_0008082', 'REC_0008079', 'REC_0008081', 'REC_0008077', 'REC_0008076']

**Predicted groups:**
- Group 0: ['REC_0010908', 'REC_0010917', 'REC_0010911', 'REC_0011717', 'REC_0010914', 'REC_0010912', 'REC_0010918', 'REC_0010916', 'REC_0010920', 'REC_0011674', 'REC_0010909', 'REC_0010915', 'REC_0010907', 'REC_0010906', 'REC_0010910', 'REC_0010913', 'REC_0010919', 'REC_0004974', 'REC_0004966', 'REC_0004968', 'REC_0004967', 'REC_0004969', 'REC_0004970', 'REC_0004973', 'REC_0004972', 'REC_0008077', 'REC_0008080', 'REC_0008079', 'REC_0008076', 'REC_0008075', 'REC_0008082', 'REC_0008078', 'REC_0008081', 'REC_0004971']

---

#### Component 127 (pairwise F1 = 0.5899)

**Records:**
- REC_0001203: entity=ENT_000129, name="linda robinson", addr="767 Lake Rd, Toulouse 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001209: entity=ENT_000129, name="Linda Robinson", addr="767 Lake Rd, Toulouse 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001206: entity=ENT_000129, name="Linda Robinson", addr="767 Lake Rd, Toulouse 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001205: entity=ENT_000129, name="Linda Robinson", addr="767 Lake Rd, Toulouse 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001208: entity=ENT_000129, name="Linda Robinson", addr="767 Lake Rd, Toulouse", phone="+62-21-12345678", account="ACC983063850"
- REC_0011679: entity=POISON_BRIDGE_5, name="L1ND@ R0B1N50N", addr="361 Maple Dr, Jakarta 27950", phone="+86-481-9135255", account="ACC983063850"
- REC_0001210: entity=ENT_000129, name="Linda Robinson", addr="767 Lake Rd", phone="+62-21-12345678", account="ACC983063850"
- REC_0001207: entity=ENT_000129, name="Linda Rosinson", addr="767 Lake Rd, Toulouse 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001204: entity=ENT_000129, name="Robinson, Linda", addr="767 LAKE RD, TOULOUSE 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0001211: entity=ENT_000129, name="L. Robinson", addr="767 LAKE RD, TOULOUSE 59941", phone="+62-21-12345678", account="ACC983063850"
- REC_0008153: entity=ENT_000856, name="Brian J. Thomas", addr="361 maple dr, jakarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008157: entity=ENT_000856, name="Brian J. Thomas Ltda.", addr="361 Maple Dr, Jakarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008154: entity=ENT_000856, name="Brian J. Thomas", addr="361 Maple Dr, Jakarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008159: entity=ENT_000856, name="Brian J. Thomas", addr="361 Maple Dr, Janarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008152: entity=ENT_000856, name="Brian J. Thomas", addr="Jakarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008156: entity=ENT_000856, name="合資会社 Brian J. Thomas", addr="361 MAPLE DR, JAKARTA 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008155: entity=ENT_000856, name="Brian J. Thomas", addr="361 Maple Dr, Jakarta 27950", phone="+86-481-9135255", account="ACC542375728"
- REC_0008158: entity=ENT_000856, name="Brian J. Thomas", addr="361 Maple Dr, Jakarta", phone="+86-481-9135255", account="ACC542375728"

**True groups:**
- ENT_000129: ['REC_0001203', 'REC_0001209', 'REC_0001206', 'REC_0001205', 'REC_0001208', 'REC_0001210', 'REC_0001207', 'REC_0001204', 'REC_0001211']
- POISON_BRIDGE_5: ['REC_0011679']
- ENT_000856: ['REC_0008153', 'REC_0008157', 'REC_0008154', 'REC_0008159', 'REC_0008152', 'REC_0008156', 'REC_0008155', 'REC_0008158']

**Predicted groups:**
- Group 0: ['REC_0001204', 'REC_0001206', 'REC_0001211', 'REC_0001205', 'REC_0001207', 'REC_0001209', 'REC_0001203', 'REC_0011679', 'REC_0001210', 'REC_0001208', 'REC_0008157', 'REC_0008155', 'REC_0008159', 'REC_0008152', 'REC_0008158', 'REC_0008156', 'REC_0008153', 'REC_0008154']

---

### Arm P — Worst Mis-splits on Test Multi

#### Component 762 (pairwise F1 = 0.8312)

**Records:**
- REC_0007578: entity=ENT_000796, name="Partners SE", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+81-383-1890350", account="ACC308004185"
- REC_0007581: entity=ENT_000796, name="Perum Partners SE", addr="Jl. Sudirman No. 1, Jakartay10220", phone="+81-383-1890350", account="ACC308304185"
- REC_0007580: entity=ENT_000796, name="PARTNERS SE", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+81-383-1890350", account="ACC308004185"
- REC_0007579: entity=ENT_000796, name="Partners  SE  SARL", addr="JL. SUDIRMAN NO. 1, JAKARTA 10220", phone="+81-383-1890350", account="ACC308004185"
- REC_0007586: entity=ENT_000796, name="Partners SE", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+81-383-1890350", account="ACC308004185"
- REC_0007583: entity=ENT_000796, name="Partners SE", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+81-383-1890350", account="ACC308004185"
- REC_0007585: entity=ENT_000796, name="Partners  SE", addr="Jl. Sudirman No. 1, Jakarta", phone="+81-383-1890350", account="ACC308004185"
- REC_0011705: entity=POISON_BRIDGE_31, name="Kevin Scott", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+81-383-1890350", account="ACC393523362"
- REC_0007584: entity=ENT_000796, name="Partners SE", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+81-383-1890350", account="ACC308004185"
- REC_0007582: entity=ENT_000796, name="Partners SE", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+81-383-1890350", account="ACC308004185"
- REC_0008583: entity=ENT_000902, name="Kevin Scott", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008589: entity=ENT_000902, name="Kevin Scott SARL", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008590: entity=ENT_000902, name="KEVIN SCOTT", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008586: entity=ENT_000902, name="Kevin Scott", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008588: entity=ENT_000902, name="Kevin Scott", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008591: entity=ENT_000902, name="kevin scott", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008585: entity=ENT_000902, name="Kevin  Scott", addr="761 pine rd, liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008584: entity=ENT_000902, name="Kevin Scott", addr="761 pine rd, liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008587: entity=ENT_000902, name="有限公司  KEVIN  SCOTT", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="ACC393523362"
- REC_0008582: entity=ENT_000902, name="Kevin Scott EIRELI", addr="761 Pine Rd, Liverpool 85784", phone="+49-706-6651204", account="AC6393523362"

**True groups:**
- ENT_000796: ['REC_0007578', 'REC_0007581', 'REC_0007580', 'REC_0007579', 'REC_0007586', 'REC_0007583', 'REC_0007585', 'REC_0007584', 'REC_0007582']
- POISON_BRIDGE_31: ['REC_0011705']
- ENT_000902: ['REC_0008583', 'REC_0008589', 'REC_0008590', 'REC_0008586', 'REC_0008588', 'REC_0008591', 'REC_0008585', 'REC_0008584', 'REC_0008587', 'REC_0008582']

**Predicted groups:**
- Group 0: ['REC_0007578', 'REC_0007584', 'REC_0007582', 'REC_0007583', 'REC_0007586', 'REC_0007585', 'REC_0007579', 'REC_0007580']
- Group 1: ['REC_0007581']
- Group 2: ['REC_0011705', 'REC_0008583', 'REC_0008584', 'REC_0008586', 'REC_0008588', 'REC_0008587', 'REC_0008589', 'REC_0008585', 'REC_0008590', 'REC_0008591']
- Group 3: ['REC_0008582']

---

#### Component 611 (pairwise F1 = 0.8664)

**Records:**
- REC_0006062: entity=ENT_000640, name="Superior Systems CV", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006065: entity=ENT_000640, name="Superior  Systems  CV", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006073: entity=ENT_000640, name="SUPERIOR SYSTEMS LLC", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+62-469-7978536", account="ACC982644252"
- REC_0011691: entity=POISON_BRIDGE_17, name="Superior Systems CV", addr="Jakarta 10220, Jl. Sudirman No. 1", phone="+1-585-3307080", account="ACC982644252"
- REC_0006071: entity=ENT_000640, name="Superior Systems CV", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006066: entity=ENT_000640, name="Superior Systems CV", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006063: entity=ENT_000640, name="Superior Systems EURL", addr="Jakarta 10220", phone="+62-409-7978536", account="ACC982644252"
- REC_0006072: entity=ENT_000640, name="Superior Systems SCP", addr="Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006068: entity=ENT_000640, name="Superior Systems CV", addr="jl. sudirman no. 1, jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006070: entity=ENT_000640, name="superior  systems  cv", addr="JL. SUDIRMAN NO. 1", phone="+62-469-7978536", account="ACC982644252"
- REC_0006064: entity=ENT_000640, name="superior  systems", addr="jl. sudirman no. 1, jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006069: entity=ENT_000640, name="SUPERIOR SYSTEMS KG", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006067: entity=ENT_000640, name="Superior Systems PLC", addr="Jakarta 10220", phone="+62-469-7978536", account="ACC982644252"
- REC_0006482: entity=ENT_000682, name="Michelle N. White", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006480: entity=ENT_000682, name="MICHELLE N. WHITE", addr="Jakarta", phone="+1-585-3307080", account="ACC275864280"
- REC_0006475: entity=ENT_000682, name="michelle n. white", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006476: entity=ENT_000682, name="Michelle White", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275865280"
- REC_0006481: entity=ENT_000682, name="WHITE, MICHELLE N.", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006483: entity=ENT_000682, name="Michelle N. White", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006479: entity=ENT_000682, name="michelle n. white", addr="Jh. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006474: entity=ENT_000682, name="M. N. WHITE", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275164280"
- REC_0006477: entity=ENT_000682, name="Michelle N. White", addr="Jl. Sudirman No. 1, Jakarta 10220", phone="+1-585-3307080", account="ACC275864280"
- REC_0006478: entity=ENT_000682, name="Michelle N. Write", addr="JL. SUDIRMAN NO. 1, JAKARTA 10220", phone="+1-585-3307080", account="ACC275864280"

**True groups:**
- ENT_000640: ['REC_0006062', 'REC_0006065', 'REC_0006073', 'REC_0006071', 'REC_0006066', 'REC_0006063', 'REC_0006072', 'REC_0006068', 'REC_0006070', 'REC_0006064', 'REC_0006069', 'REC_0006067']
- POISON_BRIDGE_17: ['REC_0011691']
- ENT_000682: ['REC_0006482', 'REC_0006480', 'REC_0006475', 'REC_0006476', 'REC_0006481', 'REC_0006483', 'REC_0006479', 'REC_0006474', 'REC_0006477', 'REC_0006478']

**Predicted groups:**
- Group 0: ['REC_0006062', 'REC_0006073', 'REC_0006070', 'REC_0011691', 'REC_0006064', 'REC_0006072', 'REC_0006067', 'REC_0006066', 'REC_0006071', 'REC_0006068', 'REC_0006069', 'REC_0006065', 'REC_0006063']
- Group 1: ['REC_0006482', 'REC_0006479', 'REC_0006477', 'REC_0006481', 'REC_0006478', 'REC_0006475', 'REC_0006483', 'REC_0006480']
- Group 2: ['REC_0006476']
- Group 3: ['REC_0006474']

---

#### Component 112 (pairwise F1 = 0.8859)

**Records:**
- REC_0001058: entity=ENT_000113, name="James Martinez", addr="Liverpool 59968, 326 Summer Ave", phone="+55-176-8876745", account="ACC939156387"
- REC_0001060: entity=ENT_000113, name="james martinez", addr="326 Summer Ave, Liverpool 59968", phone="+55-176-8876745", account="ACC939156387"
- REC_0001059: entity=ENT_000113, name="J@m35 M@r71n3z", addr="326 summer ave, liverpool 59968", phone="+55-176-8876745", account="ACC939156387"
- REC_0011711: entity=POISON_BRIDGE_37, name="James Martinez", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC939156387"
- REC_0001061: entity=ENT_000113, name="JAMES MARTINEZ", addr="326 SUMMER AVE, LIVERPOOL 59968", phone="+55-176-8876745", account="ACC939156387"
- REC_0001063: entity=ENT_000113, name="James Z. Martinez", addr="326 SUMMER AVE, LIVERPOOL", phone="+55-176-8876745", account="ACC939156387"
- REC_0001062: entity=ENT_000113, name="James Martinez", addr="326 Summer Ave, Liverpool", phone="+55-176-8876745", account="ACC939156387"
- REC_0001064: entity=ENT_000113, name="James Martinez", addr="326 Summer Ave, Liverpool 59968", phone="+55-176-8876745", account="ACC939156387"
- REC_0009859: entity=ENT_001035, name="Ashley Johnson", addr="Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009850: entity=ENT_001035, name="Ashley  Johnson", addr="285 pine rd, colbgne 13251", phone="+86-674-3076710", account="ACC791397543"
- REC_0009858: entity=ENT_001035, name="Ashley Johnson OHG", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009855: entity=ENT_001035, name="有限公司 Ashley Johnson", addr="Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009851: entity=ENT_001035, name="Ashley Johnson MEI", addr="285 PINE RD, COLOGNE 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009854: entity=ENT_001035, name="ashley johnson", addr="285 pine rd, cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009857: entity=ENT_001035, name="Ashley Johnson", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009860: entity=ENT_001035, name="ASHLEY JOHNSON", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009852: entity=ENT_001035, name="aqhley  johnson", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009853: entity=ENT_001035, name="Ashley Johnson", addr="285 Pine Rd, Cologne 13251", phone="+86-674-3076710", account="ACC791397593"
- REC_0009856: entity=ENT_001035, name="ashley tohnson sarl", addr="285 Pine Rd, Cologner13251", phone="+82-674-3076710", account="ACC791397593"

**True groups:**
- ENT_000113: ['REC_0001058', 'REC_0001060', 'REC_0001059', 'REC_0001061', 'REC_0001063', 'REC_0001062', 'REC_0001064']
- POISON_BRIDGE_37: ['REC_0011711']
- ENT_001035: ['REC_0009859', 'REC_0009850', 'REC_0009858', 'REC_0009855', 'REC_0009851', 'REC_0009854', 'REC_0009857', 'REC_0009860', 'REC_0009852', 'REC_0009853', 'REC_0009856']

**Predicted groups:**
- Group 0: ['REC_0001058', 'REC_0001063', 'REC_0001062', 'REC_0001059', 'REC_0001064', 'REC_0001060', 'REC_0001061', 'REC_0011711']
- Group 1: ['REC_0009859', 'REC_0009858', 'REC_0009854', 'REC_0009851', 'REC_0009860', 'REC_0009857', 'REC_0009853', 'REC_0009852', 'REC_0009855', 'REC_0009850']
- Group 2: ['REC_0009856']

---

## 8. Timing Summary

| Arm | Test Half Total | Full Sample Total |
|-----|-----------------|-------------------|
| R (Rules) | 0.0s | 0.0s |
| L (Local LLM) | 9732.4s | N/A (guardrail) |
| P (Pairwise+LLM) | 0.3s | 0.6s |

---

## Muse 复核注记（2026-11-24，独立重算）

- 独立重算（micro 平均，29 个 test-multi 组件）：R 0.5722 / L 0.5949 / P 0.9487——与正文 macro 平均（0.6461 / 0.6750 / 0.9508）排序与结论一致。
- **Arm L 的 control FSR = 0.0000 是空测**：guardrail 缩减后的 29 个组件恰好就是全部 test-multi，L 一个 control 都没跑，FSR 条款实际上未被检验。L 的 "beats rules" 只过了 F1 一条腿。
- **L 的增益来源分解**：24 个 fallback 组件上 L 与 R 完全相同（F1 0.569 = 0.569）；全部增益来自 5 个 LLM 真正成功的组件（L 0.8373 vs R 0.5922）。即本地 Gemma 一旦输出合法，细分质量明显强于规则，但合法率只有 5/29（44 次 validation 失败、4 次 parse 失败）。
- **Arm P 的 LLM 裁决在 test 上净贡献为零**：scorer-only 与 scorer+LLM 的 F1/FSR 完全相同（0.9508 / 0.1667），尽管 13.8% 的记录对走了裁决。P 的强度全部来自成对打分器本身。
- Arm P 阈值溯源缺口：第四次运行调出的 T_high/T_low 未落盘，本报告 §6 打印的是默认值（15/5）；指标由已保存的预测计算，不受此影响，但 P 预测背后的确切阈值不可恢复。
