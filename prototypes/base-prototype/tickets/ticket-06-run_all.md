# Ticket 06: 总编排与结果聚合（run_all.py 更新）

## 目标
更新 `run_all.py` 支持 Round 2 完整流水线，聚合生成 `results2.json` 与 `REPORT2.md`。

## 变更
1. 默认 `--num-entities 3000`（可通过参数降至 1000）
2. 移除 `--skip-subdivide`（细分现在是必须的）
3. 新增 `--max-concurrent` 控制细分并发（默认 3）
4. 结果聚合输出 `results2.json`（不覆盖 `results.json`）
5. 自动生成 `REPORT2.md` 模板（填入实测数字）

## 结果结构（results2.json）
```json
{
  "pipeline_config": {...},
  "components_new": {...},
  "components_old": {...},
  "hub_comparison": {...},
  "subdivision": {
    "model_used": "...",
    "model_stats": {...},
    "baseline_pairwise": {...},
    "rule_fallback_pairwise": {...},
    "real_llm_pairwise": {...},
    "trap_analysis": {...}
  },
  "features": {...},
  "stream": {
    "attach_accuracy": ...,
    "error_counts": {...},
    "per_band_counts": {...},
    "poison_bridge_merge_rate": ...
  },
  "total_time_seconds": ...
}
```

## 接受标准
- [ ] 一条命令跑完全流水线
- [ ] 生成 `results2.json` 和 `REPORT2.md`
- [ ] 所有指标字段齐全

## 验证命令
```bash
OPENROUTER_API_KEY=... ANTLING_API_KEY=... python3 run_all.py --num-entities 1000 --seed 42
# 检查输出
cat results2.json | python3 -m json.tool | head -100
cat REPORT2.md
```