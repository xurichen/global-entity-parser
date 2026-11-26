# Ticket 03: 真实 LLM 细分（subdivide.py 重写）

## 目标
实现真实的 LLM 细分，支持多模型降级、硬校验合同、批量并发、完整统计。

## 核心需求

### 1. 模型降级序列
1. `google/gemma-4-31b-it:free` (OpenRouter)
2. `inclusionai/ling-3.2-flash:free` (OpenRouter)
3. Ant Ling 3.2-flash via `https://api.ant-ling.com/v1` (ANTLING_API_KEY)

### 2. 提示词与解析
- System: "Output ONLY valid JSON: {\"groups\": [[record_ids...]]}. No reasoning."
- 解析优先级：
  1. `message.content` 直接 JSON.parse
  2. 若 `content` 为 null，从 `message.reasoning` 正则提取 `\{.*\}`
  3. 失败 → 解析错误

### 3. 硬校验合同（每分量必须通过）
1. **记录守恒**：输入 ID 集合 == 输出所有组 ID 并集，无重复无遗漏
2. **键一致性**：每组内，非空 account_key/phone_key/(name_key,addr_key) 必须一致

校验失败 → 同模型重试 1 次 → 再失败 → 规则回退，标记 `fallback_source` 与 `fallback_reason`

### 4. 规则回退（标记 fallback）
- 同 Round 1：account_key → phone_key → (name_key, addr_key) 连边再连通分量
- 输出字段：`fallback: true`, `fallback_source: "rule"`, `attempted_model: "..."`, `fallback_reason: "parse_failed|validation_failed|api_error"`

### 5. 批量与并发
- 疑似分量分桶：小（≤20 记录）、中（21–100）、大（>100）
- 小分量合批（最多 8 分量/批，共用一个提示词，输出多组 groups）
- 中/大分量单独调用
- 并发数：3（可配置），使用 `ThreadPoolExecutor`
- 429/5xx：指数退避 1/2/4/8/16s，退避后切换下一模型
- 记录每模型：调用数、解析失败数、校验失败数、回退数、成功数

### 6. 三路 F1 对比
- Baseline：连通分量即实体（新规则分量）
- Rule Fallback：全量规则回退
- Real LLM：实际 LLM 产出（含部分回退实体，标记来源）

## 接受标准
- [ ] 运行 `python3 subdivide.py --components components.json --ground-truth ground_truth.json --output entities.json`
- [ ] 输出包含：`entities`、每实体 `source: "llm|rule_fallback"`、模型统计、三路 pairwise/b-cubed F1
- [ ] 至少一种免费模型产出可解析 JSON（或全部失败诚实记录）
- [ ] 校验合同 100% 执行，失败即回退
- [ ] 运行时间在合理范围（3000 实体约 10-30 分钟）

## 验证命令
```bash
python3 subdivide.py --components components.json --ground-truth ground_truth.json --output entities.json
python3 -c "
import json
with open('entities.json') as f: d=json.load(f)
print('Total entities:', len(d['entities']))
print('LLM calls:', d.get('llm_calls', 0))
print('Model stats:', d.get('model_stats', {}))
print('F1 Baseline:', d['baseline_pairwise']['f1'])
print('F1 Rule Fallback:', d['rule_fallback_pairwise']['f1'])
print('F1 Real LLM:', d['real_llm_pairwise']['f1'])
print('Fallback entities:', sum(1 for r in d['subdivide_results'] if r.get('fallback')))
"
```