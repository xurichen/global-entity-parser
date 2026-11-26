import json, time, sys
sys.path.insert(0, '/home/hatch/workspace/base-prototype/round3')
import evaluate_checkpoint as ec
from arm_l import run_arm_l

BASE = '/home/hatch/workspace/base-prototype/round3'
K = int(sys.argv[1]) if len(sys.argv) > 1 else 3
L = json.load(open(f'{BASE}/predictions_l.json'))
done = {e['component_index'] for e in L}
red = json.load(open(f'{BASE}/arm_l_reduced_indices.json'))
todo = [i for i in red if i not in done][:K]
print('remaining before:', len([i for i in red if i not in done]), 'this burst:', todo, flush=True)
for idx in todo:
    recs = ec.enrich_records(ec.sample_records[str(idx)])
    t = time.time()
    res = run_arm_l(recs)
    res['component_index'] = idx
    res['latency'] = time.time() - t
    L.append(res)
    json.dump(L, open(f'{BASE}/predictions_l.json', 'w'))
    print('done', idx, res.get('source'), f"{res['latency']:.0f}s", 'total now:', len(L), flush=True)
print('BURST COMPLETE')
