#!/usr/bin/env python3
"""Febrl4 addendum (self-contained): near-miss false-fire risk + subdivision on mixed components."""
import csv, re, sys, random
from collections import defaultdict, Counter
from pathlib import Path
sys.path.insert(0, "/home/hatch/workspace/base-prototype/round3")
from arm_p import tokenize, jaccard, edit_similarity, cluster_from_pairs

D = Path("/home/hatch/workspace/base-prototype/round4/febrl")
def lev(a, b):
    if a == b: return 0
    la, lb = len(a), len(b)
    prev = list(range(lb + 1))
    for i in range(1, la + 1):
        cur = [i] + [0] * lb
        for j in range(1, lb + 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i-1] != b[j-1]))
        prev = cur
    return prev[lb]

records, truth = {}, {}
for fn in ("dataset4a.csv", "dataset4b.csv"):
    for row in csv.DictReader(open(D / fn), skipinitialspace=True):
        rid = row['rec_id']
        name = f"{row['given_name']} {row['surname']}".strip()
        addr = " ".join(x for x in [row['street_number'], row['address_1'], row['address_2'],
                                    row['suburb'], row['postcode'], row['state']] if x)
        records[rid] = {'record_id': rid, 'raw_name': name, 'raw_address': addr,
                        'raw_phone': '', 'raw_account': row['soc_sec_id']}
        truth[rid] = re.match(r'rec-(\d+)-', rid).group(1)

W = {"same_account": 10.0, "same_phone": 8.0, "name_exact": 5.0, "name_token_jaccard": 3.0,
     "name_edit_sim": 2.0, "addr_token_jaccard": 2.0, "name_addr_composite": 3.0}
def feats(r1, r2):
    f = {}
    f['same_account'] = 1.0 if r1['raw_account'] and r1['raw_account'] == r2['raw_account'] else 0.0
    f['same_phone'] = 0.0
    f['name_exact'] = 1.0 if r1['raw_name'] and r1['raw_name'].lower() == r2['raw_name'].lower() else 0.0
    f['name_token_jaccard'] = jaccard(tokenize(r1['raw_name']), tokenize(r2['raw_name']))
    f['name_edit_sim'] = edit_similarity(r1['raw_name'], r2['raw_name'])
    f['addr_token_jaccard'] = jaccard(tokenize(r1['raw_address']), tokenize(r2['raw_address']))
    f['name_addr_composite'] = min(f['name_token_jaccard'], f['addr_token_jaccard'])
    return f
def surname(r):
    parts = r['raw_name'].split()
    return parts[-1].lower() if parts else ''
def postcode(r):
    m = re.search(r'\b(\d{4})\b', r['raw_address']); return m.group(1) if m else ''

# (b) false-fire risk among confusable cross-entity pairs
by_addr, by_sp = defaultdict(list), defaultdict(list)
for rid, r in records.items():
    by_addr[r['raw_address'].lower()].append(rid)
    by_sp[(surname(r), postcode(r))].append(rid)
def cross_stats(groups, label):
    fire = tot = 0
    for ids in groups.values():
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                if truth[ids[i]] == truth[ids[j]]: continue
                tot += 1
                r1, r2 = records[ids[i]], records[ids[j]]
                if feats(r1, r2)['addr_token_jaccard'] >= 0.8 and lev(r1['raw_account'], r2['raw_account']) == 1:
                    fire += 1
    print(f"{label}: cross-entity pairs={tot}, near-miss false-fires={fire} ({fire/max(1,tot):.2%})")
cross_stats(by_addr, "same full address")
cross_stats(by_sp, "same surname+postcode")

# (c) mixed components: account-exact OR (surname exact AND postcode exact)
parent = {r: r for r in records}
def find(x):
    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
    return x
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb
key2 = defaultdict(list)
for rid, r in records.items():
    if r['raw_account']: key2[('acc', r['raw_account'])].append(rid)
    key2[('sp', surname(r), postcode(r))].append(rid)
for ids in key2.values():
    for k in range(1, len(ids)): union(ids[0], ids[k])
comps = defaultdict(list)
for rid in records: comps[find(rid)].append(rid)
comps = [sorted(v) for v in comps.values() if len(v) >= 2]
multi = [c for c in comps if len({truth[r] for r in c}) >= 2]
ctrl = [c for c in comps if len({truth[r] for r in c}) == 1]
print(f"\nblocking v2: components={len(comps)}, multi={len(multi)}, controls={len(ctrl)}, max size={max(len(c) for c in comps)}")

def run_comp(ids, variant, t_high):
    same = set()
    for i in range(len(ids)):
        for j in range(i + 1, len(ids)):
            f = feats(records[ids[i]], records[ids[j]])
            s = sum(f[k] * W[k] for k in W)
            if variant in ('V2', 'V3') and f['same_account'] == 0.0 and f['addr_token_jaccard'] >= 0.8:
                d = lev(records[ids[i]]['raw_account'], records[ids[j]]['raw_account'])
                if d == 1: s += 12.0
                elif variant == 'V3' and d == 2: s += 10.0
            if s >= t_high: same.add((ids[i], ids[j]))
    return cluster_from_pairs(ids, same)
def evaluate(comp_list, variant, t_high):
    f1s, splits, nctrl = [], 0, 0
    for c in comp_list:
        groups = run_comp(c, variant, t_high)
        if len({truth[r] for r in c}) == 1:
            nctrl += 1
            if len(groups) > 1: splits += 1
            continue
        pp, tp_ = set(), set()
        for g in groups:
            for i in range(len(g)):
                for j in range(i + 1, len(g)): pp.add(tuple(sorted((g[i], g[j]))))
        by = defaultdict(list)
        for r in c: by[truth[r]].append(r)
        for g in by.values():
            for i in range(len(g)):
                for j in range(i + 1, len(g)): tp_.add(tuple(sorted((g[i], g[j]))))
        p = len(pp & tp_) / max(1, len(pp)); r = len(pp & tp_) / max(1, len(tp_))
        f1s.append(2 * p * r / (p + r) if p + r > 0 else 0.0)
    return (sum(f1s) / max(1, len(f1s)), splits / max(1, nctrl), splits, nctrl)

random.seed(20261123)
allc = multi + ctrl; random.shuffle(allc)
half = len(allc) // 2
dev, test = allc[:half], allc[half:]
for variant in ('V0', 'V2', 'V3'):
    best = None
    for t in (11, 12, 13, 14, 15, 16, 17, 18):
        f1, fsr, _, _ = evaluate(dev, variant, t)
        obj = f1 - 2.0 * max(0.0, fsr - 0.05)
        if best is None or obj > best[0]: best = (obj, t, f1, fsr)
    _, tb, df1, dfsr = best
    tf1, tfsr, tsp, tnc = evaluate(test, variant, tb)
    print(f"{variant}: dev-tuned T={tb} (dev F1={df1:.4f} FSR={dfsr:.3f}) -> TEST F1={tf1:.4f} FSR={tfsr:.4f} ({tsp}/{tnc})")
