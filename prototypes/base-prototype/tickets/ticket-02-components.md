# Ticket 02: 规范化与连通分量重写（components.py）

## 目标
完全重写 `components.py` 实现修订后的边规则与多样性 Hub 抑制。

## 核心变更

### 1. 哨兵值剥离（规范化阶段）
- `name_key`/`addr_key`：空、"UNKNOWN"、"N/A"、"NULL"、"NA" → 空串
- `account_key`：全零（"000..."）、全字母 "UNKNOWN" → 空串
- `phone_key`：全零 → 空串

### 2. 连边规则（修订版）
| 键类型 | 行为 |
|--------|------|
| account_key | **强键** —— 直接连边 |
| phone_key | **强键** —— 直接连边 |
| (name_key, addr_key) 组合 | **弱键组合** —— 仅当同一记录**同时**有非空 name_key 和 addr_key，按元组连边 |
| 单独 name_key | **不连边** —— 仅作属性保留 |
| 单独 addr_key | **不连边** —— 仅作属性保留 |

### 3. 多样性 Hub 抑制（替代计数阈值）
对每个键值，统计其关联的**不同 name_key 数**（以 name_key 为身份代理）：
- `phone_key`：≥50 个不同 name_key → 抑制
- `account_key`：≥10 个不同 name_key → 抑制
- `name_key`：≥100 条记录 **且** ≥20 个不同 addr_key → 抑制
- `addr_key`：≥80 条记录 **且** ≥30 个不同 name_key → 抑制

被抑制键不产生连边，仅保留属性。

### 4. 双版本输出
同时跑新规则（修订版）和旧规则（Round 1：计数阈值 20 + 弱键单独连边），输出对比指标。

## 接受标准
- [ ] 运行 `python3 components.py --ground-truth ground_truth.json --output components.json`
- [ ] 输出包含：`components_new`（新规则分量）、`components_old`（旧规则分量）、`hub_keys_new`、`hub_keys_old`、两套指标对比
- [ ] 新规则下：hub phone 200 实体不被合并、hub addr 500 实体不被合并、同址不同人不被弱键合并
- [ ] 旧规则指标与 Round 1 一致（回归测试）

## 验证命令
```bash
python3 components.py --ground-truth ground_truth.json --output components.json
python3 -c "
import json
with open('components.json') as f: d=json.load(f)
print('NEW rules:')
m = d['metrics_new']
print(f\"  Components: {m['num_components']}, Max: {m['max_component_size']}, Pure: {m['pure_component_ratio']:.3f}, ChainMerge: {m['chain_merge_rate']:.3f}\")
print('OLD rules:')
m = d['metrics_old']
print(f\"  Components: {m['num_components']}, Max: {m['max_component_size']}, Pure: {m['pure_component_ratio']:.3f}, ChainMerge: {m['chain_merge_rate']:.3f}\")
print('Hub keys NEW:', {k: len(v) for k,v in d['hub_keys_new'].items()})
print('Hub keys OLD:', {k: len(v) for k,v in d['hub_keys_old'].items()})
"
```