# Spec：基座构建原型 - 第 2 轮（Round 2）

版本：2026-11-23。基于 Round 1 结果与架构修订（§10、§5、§11）重写。

---

## 1. 目标

在 Round 1 基础上解决四大核心问题：
1. **真实 LLM 细分**：Nemotron 3 Ultra free 只输出推理文本，需先尝试从 reasoning 字段提取 JSON；失败则按顺序切模型（gemma-4-31b-it:free → ling-3.2-flash:free via OpenRouter → Ant Ling 3.2-flash via api.ant-ling.com）。每个分量输出必须通过硬校验合同（100% 记录守恒 + 键一致性），失败重试 1 次再回退规则并**标记为 fallback**。输出三路 pairwise F1 对比：baseline / rule fallback / real LLM。
2. **规模恢复**：至少 1,000 实体，目标 3,000。细分调用批量化、适度并发、429 退避并按模型降级序列切换。
3. **修订后的边规则**：
   - 弱键（name、addr）**永不单独连边**——只能以 (name+addr) 组合连边，或作为强键（phone/account）的佐证。
   - 哨兵值剔除：UNKNOWN、N/A、全零账号在建键前剥离。
   - Hub 抑制改为**多样性抑制**：按键型统计该键关联的**不同规范名簇**数量；阈值分键型配置（phone: 50, account: 10, name: 100, addr: 80）。报告新旧规则对比指标。
4. **流式挂线 v2**：
   - 模糊匹配：name/addr 用 token Jaccard + Jaro-Winkler（仅标准库实现）。
   - 强键优先评分。
   - **三档路由**：直接挂靠（≥高阈值）/ 试用期挂靠（中阈值≤分<高阈值）/ 新线候选（<中阈值）。
   - Top1-vs-Top2 边界规则：若 top2 分数 ≥ top1 × 0.9，强制降一档。
   - 逐档计数 + 全错误类型分类：existing→correct / existing→wrong entity / existing→new line / new→old entity / new→correctly new。对比 Round 1 的 0.19。
5. **毒桥陷阱**：生成陷阱记录，单条记录同时携带实体 A 的 account_key 与实体 B 的 phone_key；在修订规则下报告合并率（目标 0）。

---

## 2. 数据生成（`gen_data.py` 更新）

- 实体总数：默认 3,000（可通过参数调整，最低 1,000）。
- 陷阱结构按原始比例生成：
  - 同址不同人：50 组 × 2–3 实体
  - Hub 电话：1 号码 × 200 实体
  - Hub 地址：1 地址 × 500 实体
  - 泛名：20 组 × 20 实体
- **新增**：毒桥陷阱记录 —— 50 条，每条记录的 account_key 来自实体 A，phone_key 来自实体 B（A ≠ B），其余字段噪声化。
- 固定种子 42，可复现。

---

## 3. 第一段：规范化 + 连通分量（`components.py` 重写）

### 3.1 规范化增强
- 哨兵值剥离：`name_key`/`addr_key` 为空、"UNKNOWN"、"N/A"、"NULL"、"NA" 时置空；`account_key` 全零或全字母 "UNKNOWN" 置空；`phone_key` 全零置空。

### 3.2 连边规则（修订版）
| 键类型 | 连边行为 |
|--------|---------|
| account_key | **强键** —— 直接连边 |
| phone_key | **强键** —— 直接连边 |
| name_key + addr_key 组合 | **弱键组合** —— 仅当同一记录同时有 name_key 且 addr_key，按 (name_key, addr_key) 元组连边 |
| 单独 name_key | **不连边** —— 仅作记录属性保留 |
| 单独 addr_key | **不连边** —— 仅作记录属性保留 |

### 3.3 多样性 Hub 抑制
对每个键类型，统计该键值关联的**不同 name_key 簇**数量（以 name_key 为实体身份代理）：
- phone_key：关联 ≥50 个不同 name_key → 抑制
- account_key：关联 ≥10 个不同 name_key → 抑制
- name_key：关联 ≥100 条记录且 ≥20 个不同 addr_key → 抑制（泛名保护）
- addr_key：关联 ≥80 条记录且 ≥30 个不同 name_key → 抑制（hub 地址保护）

被抑制的键不产生连边，仅保留为记录属性。

### 3.4 输出
- `components.json`：分量、疑似分量（≥2 个 name_key 或 ≥2 个 addr_key）、hub 抑制统计、新旧规则对比指标。

---

## 4. 第二段：AI 细分（`subdivide.py` 重写）

### 4.1 模型降级序列
1. `google/gemma-4-31b-it:free` (OpenRouter)
2. `inclusionai/ling-3.2-flash:free` (OpenRouter)
3. Ant Ling 3.2-flash via `https://api.ant-ling.com/v1` (需 `ANTLING_API_KEY`)

每模型最多重试 1 次；解析失败或校验失败 → 规则回退，**标记 fallback_source="rule" 且记录尝试过的模型**。

### 4.2 提示词与解析
- System: "Output ONLY valid JSON: {\"groups\": [[record_ids...]]}. No reasoning."
- 尝试从 `content` 解析；若 `content` 为 null，尝试从 `reasoning` 字段提取 JSON（正则 `\{.*\}`）。
- 若两者皆无有效 JSON → 解析失败。

### 4.3 硬校验合同（每个分量输出必须通过）
1. **记录守恒**：输入记录 ID 集合 == 输出所有组记录 ID 并集，且无重复。
2. **键一致性**：每组内，若存在 account_key/phone_key，则该组所有记录的该键必须一致（允许空值记录存在，但非空值必须相同）；name+addr 组合同理。

校验失败 → 重试 1 次（同模型）；再次失败 → 规则回退，记录 `fallback_reason="validation_failed"`。

### 4.4 规则回退（同 Round 1 但标记 fallback）
- 按 account_key → phone_key → (name_key, addr_key) 连边再连通分量。

### 4.5 批量与并发
- 疑似分量按大小分桶：小（≤20 记录）、中（21–100）、大（>100）。
- 小分量合批提示（最多 8 个分量/批），中/大分量单独调用。
- 并发数：默认 3，429 时指数退避（1s, 2s, 4s, 8s, 16s）并切换下一模型。
- 记录：每模型调用次数、解析失败数、校验失败数、回退数。

### 4.6 指标
- 三路 Pairwise F1：baseline（连通分量即实体）/ rule fallback / real LLM（含回退标记的实体）。
- B-cubed F1 参考。
- 按陷阱类型分析：同址不同人、hub phone、hub addr、泛名、正常、毒桥。

---

## 5. 第三段：特征提取（`features.py` 微调）

- 同 Round 1，额外记录：实体是否来自 LLM 细分、fallback 标记、所用模型。
- `distinct_counterparties` 仍标 N/A（-1）。

---

## 6. 第四段：流式挂线 v2（`stream.py` 重写）

### 6.1 模糊匹配（仅标准库）
- **Token Jaccard**：分词（按空格/标点），计算交集/并集。
- **Jaro-Winkler**：标准实现（前缀权重 0.1，最大前缀 4）。
- 综合相似度 = 0.6 × Jaccard + 0.4 × Jaro-Winkler（name/addr 各自计算）。

### 6.2 评分函数
```
score = 0
if account_key 精确匹配:           score += 100
if phone_key 精确匹配:             score += 50
if name_key 模糊匹配 (≥0.85):      score += 30 × sim
if addr_key 模糊匹配 (≥0.80):      score += 20 × sim
if name+addr 双模糊匹配:           score += 10 × min(sim_name, sim_addr)
```

### 6.3 三档路由
| 档位 | 条件 | 行为 |
|------|------|------|
| 直接挂靠 | score ≥ 80 且 无边界冲突 | 确认挂入实体，更新基座键集合 |
| 试用期挂靠 | 50 ≤ score < 80 或 有边界冲突 | 挂入但标记 `probation=True`，不更新基座键；累计 3 次成功自动转正 |
| 新线候选 | score < 50 | 标记 `NEW_ENTITY`，不挂靠 |

**边界冲突规则**：若 top2_score ≥ top1_score × 0.9 → 强制降一档（直接→试用期，试用期→新线）。

### 6.4 评测指标（全错误类型）
| 真实类型 | 预测结果 | 计数器 |
|---------|---------|--------|
| existing | correct entity | `existing_correct` |
| existing | wrong entity | `existing_wrong_entity` |
| existing | new line | `existing_new_line` |
| new | old entity | `new_old_entity` |
| new | correctly new | `new_correctly_new` |

头线指标：`attach_accuracy = existing_correct / total_existing`，对比 Round 1 的 0.19。

---

## 7. 第五段：毒桥陷阱评测（集成在 `stream.py` 或单独脚本）

- 生成 50 条毒桥记录（account=A, phone=B）。
- 跑完修订规则流水线后，统计：有多少对 (A, B) 被错误合并到同一实体/分量。
- 目标：合并率 = 0。

---

## 8. 交付物

- 更新后的脚本：`gen_data.py`, `components.py`, `subdivide.py`, `features.py`, `stream.py`, `run_all.py`
- `REPORT2.md`：完整指标表、模型选择记录、失败分析、新旧规则对比、三档路由统计、毒桥合并率、未达标项诚实记录。
- `results2.json`：结构化指标，含所有计数器。

---

## 9. 运行命令

```bash
cd ~/workspace/base-prototype
OPENROUTER_API_KEY=... ANTLING_API_KEY=... python3 run_all.py --num-entities 3000 --seed 42
```

---

## 10. 约束与纪律

- Python 3，仅标准库 + LLM HTTP 调用。
- 固定种子 42。
- 数字必须来自实际运行；不调参数让指标好看。
- AI 细分为被测对象，不许泄露 ground truth 进流水线。
- 诚实记录：哪个模型真正工作了、多少次 fallback、毒桥是否真为 0。