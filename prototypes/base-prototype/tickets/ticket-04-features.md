# Ticket 04: 特征提取微调（features.py）

## 目标
微调 `features.py` 记录细分来源信息，其余保持 Round 1 逻辑。

## 变更
- 实体特征新增字段：
  - `subdivision_source`: "llm" | "rule_fallback"
  - `llm_model`: 实际使用的模型名（若为 rule_fallback 则为 null）
  - `fallback_reason`: 回退原因（若适用）

## 接受标准
- [ ] 运行 `python3 features.py --entities entities.json --components components.json --output base_store.json`
- [ ] base_store.json 每实体包含上述新字段
- [ ] 其余特征逻辑不变

## 验证命令
```bash
python3 features.py --entities entities.json --components components.json --output base_store.json
python3 -c "
import json
with open('base_store.json') as f: d=json.load(f)
ents = list(d['base_store'].values())
print('Total:', len(ents))
sources = {}
for e in ents:
    s = e.get('subdivision_source', 'unknown')
    sources[s] = sources.get(s, 0) + 1
print('Sources:', sources)
print('Sample:', ents[0])
"
```