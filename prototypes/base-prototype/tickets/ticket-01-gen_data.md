# Ticket 01: 数据生成增强（gen_data.py）

## 目标
更新 `gen_data.py` 支持：
1. 实体总数可配置（默认 3000，最低 1000）
2. 陷阱结构按原始比例生成（50组同址、200 hub phone、500 hub addr、20组泛名）
3. **新增：毒桥陷阱记录** —— 50 条记录，每条 account_key 来自实体 A，phone_key 来自实体 B (A ≠ B)

## 接受标准
- [ ] 运行 `python3 gen_data.py --num-entities 3000 --seed 42` 生成 3000 实体
- [ ] ground_truth.json 包含所有实体、记录、毒桥记录标记
- [ ] 毒桥记录在 records 中可识别（metadata.trap == "poison_bridge"）
- [ ] 固定种子 42 可复现

## 验证命令
```bash
python3 gen_data.py --num-entities 1000 --seed 42 --output test_gt.json
python3 -c "
import json
with open('test_gt.json') as f: d=json.load(f)
print('Entities:', len(d['entities']))
print('Records:', len(d['records']))
traps = [r for r in d['records'] if r.get('metadata',{}).get('trap')=='poison_bridge']
print('Poison bridge records:', len(traps))
if traps:
    t = traps[0]
    print('Sample:', t['record_id'], 'account from', t['metadata']['account_from'], 'phone from', t['metadata']['phone_from'])
"
```