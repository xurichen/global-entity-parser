# Ticket 05: 流式挂线 v2（stream.py 重写）

## 目标
完全重写 `stream.py` 实现模糊匹配、强键优先评分、三档路由、Top1-Top2 边界规则、全错误类型统计。

## 核心需求

### 1. 模糊匹配（仅标准库）
- **Token Jaccard**：`split()` 非字母数字分词，交集/并集
- **Jaro-Winkler**：标准实现（前缀权重 0.1，最大前缀 4）
- 综合相似度：`sim = 0.6 * jaccard + 0.4 * jaro_winkler`
- name/addr 各自计算

### 2. 评分函数
```
score = 0
if account_key 精确匹配且非空:           score += 100
if phone_key 精确匹配且非空:             score += 50
if name_sim ≥ 0.85:                      score += 30 * name_sim
if addr_sim ≥ 0.80:                      score += 20 * addr_sim
if name_sim ≥ 0.85 and addr_sim ≥ 0.80:  score += 10 * min(name_sim, addr_sim)
```

### 3. 三档路由
| 档位 | 条件 | 行为 |
|------|------|------|
| 直接挂靠 | score ≥ 80 且 无边界冲突 | `predicted_entity_id = ent_id`, `band = "direct"` |
| 试用期挂靠 | 50 ≤ score < 80 或 有边界冲突 | `predicted_entity_id = ent_id`, `band = "probation"` |
| 新线候选 | score < 50 | `predicted_entity_id = "NEW_ENTITY"`, `band = "new_candidate"` |

**边界冲突规则**：排序后 top1, top2；若 `top2_score ≥ top1_score * 0.9` → 强制降一档（direct→probation, probation→new_candidate）

### 4. 评测指标（五大错误类型）
| 真实类型 | 预测结果 | 计数器 |
|---------|---------|--------|
| existing | correct entity | `existing_correct` |
| existing | wrong entity | `existing_wrong_entity` |
| existing | new line | `existing_new_line` |
| new | old entity | `new_old_entity` |
| new | correctly new | `new_correctly_new` |

头线指标：
- `attach_accuracy = existing_correct / total_existing`（对比 Round 1: 0.19）
- `new_detection_rate = new_correctly_new / total_new`
- `wrong_attach_rate = new_old_entity / total_new`
- `per_band_counts`: {direct: N, probation: N, new_candidate: N}

### 5. 流式记录生成
- 400 条来自现有实体（新变体）
- 100 条来自 30 个全新实体
- **额外**：50 条毒桥记录（account=A, phone=B），用于毒桥陷阱评测

## 接受标准
- [ ] 运行 `python3 stream.py --base-store base_store.json --ground-truth ground_truth.json --output stream_results.json`
- [ ] 输出包含：五大错误计数、分档统计、attach_accuracy、毒桥合并率
- [ ] attach_accuracy > 0.19（Round 1 基线）
- [ ] 毒桥合并率 = 0（或诚实报告非零原因）

## 验证命令
```bash
python3 stream.py --base-store base_store.json --ground-truth ground_truth.json --output stream_results.json
python3 -c "
import json
with open('stream_results.json') as f: d=json.load(f)
print('Attach Accuracy:', d['attach_accuracy'])
print('New Detection Rate:', d['new_detection_rate'])
print('Wrong Attach Rate:', d['wrong_attach_rate'])
print('Per-band:', d['per_band_counts'])
print('Error types:', d['error_counts'])
print('Poison bridge merge rate:', d.get('poison_bridge_merge_rate', 'N/A'))
"
```