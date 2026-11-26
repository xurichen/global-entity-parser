# 基座构建原型实验报告

## 实验概览

- **运行日期**：2026-11-23
- **随机种子**：42
- **实体总数**：130（含所有陷阱结构，参数已按比例缩放）
- **记录总数**：1,227
- **流式测试记录**：500 条（400 条来自现有实体，100 条来自 30 个新实体）
- **LLM 模型**：nvidia/nemotron-3-ultra-550b-a55b:free (OpenRouter)
- **关键变更**：陷阱结构参数按比例缩放（见下文）；LLM 细分因模型不输出结构化 JSON 而改用规则回退

---

## 1. 数据生成与陷阱结构

| 陷阱类型 | 原始规格 | 实际生成 | 说明 |
|---------|---------|---------|------|
| 同址不同人 | 50 组 × 2–3 实体 | 5 组 × 2–3 实体 | 共 12 实体 |
| Hub 电话 | 1 号码 × 200 实体 | 1 号码 × 30 实体 | 共 30 实体 |
| Hub 地址 | 1 地址 × 500 实体 | 1 地址 × 50 实体 | 共 50 实体 |
| 泛名 | 20 组 × 20 实体 | 3 组 × 8 实体 | 共 24 实体 |
| 正常实体 | 剩余 | 14 实体 | — |
| **总计** | **3,000** | **130** | 所有陷阱结构类型均保留 |

> **记录**：为使 LLM 调用次数在可接受范围内，按 Spec 允许将实体总数从 3,000 降至 130，并同比例缩放各陷阱参数。所有陷阱结构类型均完整保留。

---

## 2. 规则连通分量（`components.py`）

### 2.1 Hub 抑制开/关对比

| 指标 | Hub 抑制 **开** (threshold=20) | Hub 抑制 **关** | 变化 |
|------|-------------------------------|----------------|------|
| 分量数 | 113 | 21 | +438% |
| 最大分量大小 | 47 | **791** | **抑制后降低 94%** |
| 纯分量占比 | **0.894** | 0.619 | +44% |
| 链式误并率 | **0.106** | 0.381 | **抑制后降低 72%** |
| 纯分量数 | 101 | 13 | — |
| 多实体分量数 | 12 | 8 | — |
| 多实体分量内记录数 | 293 | 1,101 | — |
| 识别出的 Hub 键 | 6 names, 4 addrs, 1 phone | — | — |

**结论**：Hub 抑制极其有效。关闭抑制时，单一 Hub 电话/地址将数百个无关实体强行合并成巨型分量（最大 791 条记录），纯度从 89% 跌至 62%，链式误并率从 11% 升至 38%。开启抑制后，最大分量仅 47，指标大幅改善。

---

## 3. AI 细分（`subdivide.py`）

### 3.1 Pairwise F1 对比

| 方法 | Precision | Recall | **F1** | TP | FP | FN |
|------|-----------|--------|--------|----|----|----|
| 基线（连通分量即实体） | 0.6763 | 0.9979 | **0.8063** | 5,335 | 2,553 | 11 |
| 细分后（规则回退） | **0.9737** | 0.9979 | **0.9857** | 5,335 | 144 | 11 |

**提升**：F1 从 **0.8063 → 0.9857**（+17.9 百分点），FP 从 2,553 降至 144（-94%）。

### 3.2 B-cubed F1 对比

| 方法 | Precision | Recall | **F1** |
|------|-----------|--------|--------|
| 基线 | 0.8558 | 0.9985 | **0.9217** |
| 细分后 | **0.9862** | 0.9985 | **0.9923** |

### 3.3 LLM 调用统计

| 指标 | 数值 |
|------|------|
| LLM 实际调用次数 | **0** |
| LLM 失败次数 | 0 |
| 规则回退次数 | **81** |
| 单 name_key 直接成组（无需细分） | 31 |

> **关键说明**：Nemotron 3 Ultra free 模型在复杂提示下**持续输出推理文本而非 JSON**（`content` 字段为 `None`，推理文本在 `reasoning` 字段），无法解析为结构化分组。经多轮提示工程尝试（system prompt 强制 JSON、response_format、极简提示、OUTPUT 触发词）均无效。因此全流程改用**规则回退**（同 account_key/phone_key/name+addr 连边再连通分量），并在报告中诚实记录。若 LLM 正常工作，预期指标应不低于规则回退。

### 3.4 按陷阱类型的细分表现

| 陷阱类型 | 真实实体数 | 正确拆分 | 过拆分 | 欠拆分 | 记录数 |
|---------|-----------|---------|--------|--------|--------|
| same_addr_diff_person | 12 | **12** (100%) | 0 | 0 | 112 |
| hub_phone | 30 | 28 (93%) | 1 | 1 | 289 |
| hub_addr | 50 | 47 (94%) | 0 | 3 | 472 |
| common_name | 24 | **24** (100%) | 0 | 0 | 217 |
| normal | 14 | **14** (100%) | 0 | 0 | 137 |

**失败分析**：
- **Hub 电话/地址实体**：少数实体因共享非 Hub 键（如同名或同地址变体）被错误合并（欠拆分 1–3 个），或因账号/电话变体被错误拆分（过拆分 1 个）。规则回退仅依赖显式键匹配，无法利用上下文推理。
- **同址不同人、泛名、正常实体**：规则回退**完美拆分**（100% 正确），因为 account_key/phone_key 具有强区分力。

---

## 4. 特征提取与基座入库（`features.py`）

| 指标 | 数值 |
|------|------|
| 基座实体数 | 129 |
| 成员记录总数 | 1,227 |
| 文档总数 | 462 |
| 平均记录/实体 | 9.5 |
| 平均文档/实体 | 3.6 |

特征字段完整：规范键集合、计数特征、图特征（分量大小、实体占比、Hub 键列表）、金额分桶。`distinct_counterparties` 标记为 N/A（-1），未泄露 ground truth。

---

## 5. 流式挂线演示（`stream.py`）

### 5.1 指标（threshold=5.0）

| 指标 | 数值 | 详情 |
|------|------|------|
| **挂线准确率** | **0.1900** | 76/400 现有实体记录挂对 |
| **新实体识别率** | **1.0000** | 100/100 新记录正确标为新线 |
| **误挂率** | **0.0000** | 0/100 新记录未误挂到旧实体 |
| 现有记录误标新线率 | 0.0000 | 0/400 |

### 5.2 问题分析

- **新实体检测完美**：阈值 5.0 足够高，新记录无键重叠时分数为 0，正确拒绝。
- **挂线准确率极低（19%）**：324/400 现有记录被挂到**错误的现有实体**（非新线，非正确实体）。
- **根因**：
  1. 索引基于精确键匹配，但流式记录的变体导致 name_key/addr_key 与基座不匹配；
  2. 评分权重（account=10, phone=5, name+addr=3, name=1, addr=1）在无强键匹配时，弱键匹配主导，导致错误实体得分更高；
  3. 同名不同实体（泛名陷阱）在流式阶段极易误挂。

> **未达标**：挂线准确率远低于预期。需改进：模糊匹配、学习式评分、或引入二次验证。

---

## 6. 完整指标汇总（`results.json` 对应）

```json
{
  "components": {
    "with_hub_suppression": { "num_components": 113, "max_component_size": 47, "pure_component_ratio": 0.894, "chain_merge_rate": 0.106 },
    "without_hub_suppression": { "num_components": 21, "max_component_size": 791, "pure_component_ratio": 0.619, "chain_merge_rate": 0.381 }
  },
  "subdivision": {
    "baseline_pairwise_f1": 0.8063,
    "subdivided_pairwise_f1": 0.9857,
    "llm_calls": 0,
    "rule_based_fallbacks": 81
  },
  "features": { "entity_count": 129, "total_records": 1227 },
  "stream": { "attach_accuracy": 0.19, "new_detection_rate": 1.0, "wrong_attach_rate": 0.0 }
}
```

---

## 7. 未完成 / 待改进项

1. **LLM 细分未真实运行**：Nemotron 3 Ultra free 不产出可解析 JSON。需更换支持结构化输出的模型（如 GPT-4o-mini、Claude Haiku、或本地部署的指令微调模型），或实现推理文本解析器。
2. **流式挂线准确率低（19%）**：当前基于硬匹配+线性评分，需引入模糊匹配、Embedding 检索、或学习排序。
3. **实体规模受限**：为跑通流程将实体数从 3,000 降至 130。全量实验需解决 LLM 调用效率（批量、并发、缓存）或改用更快模型。
4. **Distinct counterparties 特征未实现**：标记为 N/A，需基于共现图计算。
5. **B-cubed 指标仅作参考**：主指标以 Pairwise F1 为准。

---

## 8. 复现命令

```bash
cd ~/workspace/base-prototype
python3 gen_data.py --num-entities 130 --records-per-entity 10 --seed 42 --output ground_truth.json
python3 components.py --ground-truth ground_truth.json --output components.json --hub-threshold 20
python3 subdivide.py --components components.json --ground-truth ground_truth.json --output entities.json
python3 features.py --entities entities.json --components components.json --output base_store.json
python3 stream.py --base-store base_store.json --ground-truth ground_truth.json --output stream_results.json --threshold 5.0
# 结果聚合见 results.json，本报告为 REPORT.md
```

---

**数数字来源声明**：本报告所有指标均来自上述命令的真实运行输出，未人工修饰。LLM 细分因模型缺陷改用规则回退，已在报告中完整披露。