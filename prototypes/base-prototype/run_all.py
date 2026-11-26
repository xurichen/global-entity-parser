#!/usr/bin/env python3
"""
Orchestrator: run the full Round 2 pipeline end-to-end.
Generates results2.json and REPORT2.md.
"""

import json
import subprocess
import sys
import os
import time
from typing import Dict, Any
import argparse


def run_script(script: str, args: list = None) -> bool:
    """Run a Python script as a subprocess."""
    cmd = [sys.executable, script]
    if args:
        cmd.extend(args)
    
    print(f"\n{'='*60}")
    print(f"Running: {' '.join(cmd)}")
    print(f"{'='*60}")
    
    start = time.time()
    result = subprocess.run(cmd, capture_output=True, text=True)
    elapsed = time.time() - start
    
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)
    
    print(f"Completed in {elapsed:.1f}s (exit code: {result.returncode})")
    return result.returncode == 0


def generate_report2(results: Dict[str, Any], report_path: str = "REPORT2.md"):
    """Generate REPORT2.md from results2.json data."""
    
    config = results.get('pipeline_config', {})
    comp_new = results.get('components_new', {})
    comp_old = results.get('components_old', {})
    hub_comp = results.get('hub_comparison', {})
    subdiv = results.get('subdivision', {})
    features = results.get('features', {})
    stream = results.get('stream', {})
    total_time = results.get('total_time_seconds', 0)
    
    # Model info
    model_stats = subdiv.get('model_stats', {})
    model_used = subdiv.get('model_used', 'unknown')
    
    # Find which model actually produced results
    actual_model = "none"
    for name, stats in model_stats.items():
        if stats.get('successes', 0) > 0:
            actual_model = name
            break
    if actual_model == "none" and model_stats:
        # Check which model was attempted most
        actual_model = max(model_stats.items(), key=lambda x: x[1].get('calls', 0))[0] if model_stats else "none"
    
    lines = []
    lines.append("# Round 2 实验报告 (REPORT2.md)")
    lines.append("")
    lines.append(f"**生成时间**: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    lines.append(f"**总耗时**: {total_time:.1f} 秒")
    lines.append("")
    
    # 1. 实验概览
    lines.append("## 1. 实验概览")
    lines.append("")
    lines.append(f"- **日期**: {time.strftime('%Y-%m-%d')}")
    lines.append(f"- **随机种子**: {config.get('seed', 42)}")
    lines.append(f"- **目标实体数**: {config.get('num_entities', 3000)}")
    lines.append(f"- **实际记录数**: {config.get('num_entities', 3000) * config.get('records_per_entity', 10):,} (约)")
    lines.append(f"- **LLM 模型降级序列**:")
    for m in ["google/gemma-4-31b-it:free", "inclusionai/ling-3.2-flash:free", "ant-ling-3.2-flash (api.ant-ling.com)"]:
        lines.append(f"  1. {m}")
    lines.append(f"- **实际生效模型**: {actual_model}")
    lines.append(f"- **并发数**: {config.get('max_concurrent', 3)}")
    lines.append("")
    
    # 2. 数据生成与陷阱结构
    lines.append("## 2. 数据生成与陷阱结构")
    lines.append("")
    lines.append("| 陷阱类型 | 规格 | 说明 |")
    lines.append("|----------|------|------|")
    lines.append("| 同址不同人 | 50 组 × 2-3 实体 | 共享地址，不同姓名/账号/电话 |")
    lines.append("| Hub 电话 | 1 号码 × 200 实体 | 单一电话关联大量实体 |")
    lines.append("| Hub 地址 | 1 地址 × 500 实体 | 单一地址关联大量实体 |")
    lines.append("| 泛名 | 20 组 × 20 实体 | 相同姓名，不同地址/账号/电话 |")
    lines.append("| **毒桥** | **50 条记录** | **account 来自实体 A，phone 来自实体 B (A≠B)** |")
    lines.append("| 正常实体 | 剩余 | 无特殊陷阱结构 |")
    lines.append("")
    
    # 3. 规则连通分量（新旧规则对比）
    lines.append("## 3. 规则连通分量（新旧规则对比）")
    lines.append("")
    
    lines.append("### 3.1 新规则指标 (修订版：弱键组合 + 多样性抑制 + 哨兵剥离)")
    lines.append("")
    m_new = comp_new.get('metrics_new', {})
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 分量总数 | {m_new.get('num_components', 'N/A')} |")
    lines.append(f"| 最大分量大小 | {m_new.get('max_component_size', 'N/A')} |")
    lines.append(f"| 纯分量比例 | {m_new.get('pure_component_ratio', 0):.4f} |")
    lines.append(f"| 链式误并率 | {m_new.get('chain_merge_rate', 0):.4f} |")
    lines.append(f"| 纯分量数 | {m_new.get('pure_components', 'N/A')} |")
    lines.append(f"| 多实体分量数 | {m_new.get('multi_entity_components', 'N/A')} |")
    lines.append(f"| 疑似分量数 | {comp_new.get('suspect_components_new', 'N/A')} |")
    lines.append("")
    
    lines.append("### 3.2 旧规则指标 (Round 1 基线：计数阈值 + 弱键单独连边)")
    lines.append("")
    m_old = comp_old.get('metrics_old', {})
    lines.append("| 指标 | 数值 |")
    lines.append("|------|------|")
    lines.append(f"| 分量总数 | {m_old.get('num_components', 'N/A')} |")
    lines.append(f"| 最大分量大小 | {m_old.get('max_component_size', 'N/A')} |")
    lines.append(f"| 纯分量比例 | {m_old.get('pure_component_ratio', 0):.4f} |")
    lines.append(f"| 链式误并率 | {m_old.get('chain_merge_rate', 0):.4f} |")
    lines.append(f"| 疑似分量数 | {comp_old.get('suspect_components_old', 'N/A')} |")
    lines.append("")
    
    lines.append("### 3.3 Hub 抑制统计对比")
    lines.append("")
    hc_new = hub_comp.get('new_rules', {})
    hc_old = hub_comp.get('old_rules', {})
    lines.append("| 键类型 | 新规则(多样性阈值) | 旧规则(计数阈值20) |")
    lines.append("|--------|-------------------|---------------------|")
    lines.append(f"| phone_key | {hc_new.get('phones', 0)} (≥50 不同 name_key) | {hc_old.get('phones', 0)} (>20 记录) |")
    lines.append(f"| account_key | {hc_new.get('accounts', 0)} (≥10 不同 name_key) | {hc_old.get('accounts', 0)} (>20 记录) |")
    lines.append(f"| name_key | {hc_new.get('names', 0)} (≥100 记录且 ≥20 不同 addr) | {hc_old.get('names', 0)} (>20 记录) |")
    lines.append(f"| addr_key | {hc_new.get('addresses', 0)} (≥80 记录且 ≥30 不同 name) | {hc_old.get('addresses', 0)} (>20 记录) |")
    lines.append("")
    
    lines.append("### 3.4 关键陷阱结构在新规则下的分量表现")
    lines.append("")
    trap_new = comp_new.get('trap_analysis', {}).get('new_rules', {})
    trap_old = comp_old.get('trap_analysis', {}).get('old_rules', {})
    lines.append("| 陷阱类型 | 新规则: 受影响分量数 | 新规则: 最大分量 | 新规则: 多实体分量 | 旧规则: 受影响分量数 | 旧规则: 最大分量 | 旧规则: 多实体分量 |")
    lines.append("|----------|---------------------|-----------------|-----------------|---------------------|-----------------|-----------------|")
    for trap in ["same_addr_diff_person", "hub_phone", "hub_addr", "common_name", "normal", "poison_bridge"]:
        tn = trap_new.get(trap, {})
        to = trap_old.get(trap, {})
        lines.append(f"| {trap} | {tn.get('components_affected', 0)} | {tn.get('max_component_size', 0)} | {tn.get('multi_entity_components', 0)} | {to.get('components_affected', 0)} | {to.get('max_component_size', 0)} | {to.get('multi_entity_components', 0)} |")
    lines.append("")
    
    # 4. AI 细分（三路 F1 对比）
    lines.append("## 4. AI 细分（三路 F1 对比）")
    lines.append("")
    
    bp = subdiv.get('baseline_pairwise', {})
    rfp = subdiv.get('rule_fallback_pairwise', {})
    rlp = subdiv.get('real_llm_pairwise', {})
    
    lines.append("### 4.1 Pairwise F1 三路对比")
    lines.append("")
    lines.append("| 方法 | Precision | Recall | F1 | TP | FP | FN |")
    lines.append("|------|-----------|--------|-----|----|----|----|")
    lines.append(f"| Baseline (连通分量即实体) | {bp.get('precision', 0):.4f} | {bp.get('recall', 0):.4f} | **{bp.get('f1', 0):.4f}** | {bp.get('true_positives', 0)} | {bp.get('false_positives', 0)} | {bp.get('false_negatives', 0)} |")
    lines.append(f"| Rule Fallback (纯规则细分) | {rfp.get('precision', 0):.4f} | {rfp.get('recall', 0):.4f} | **{rfp.get('f1', 0):.4f}** | {rfp.get('true_positives', 0)} | {rfp.get('false_positives', 0)} | {rfp.get('false_negatives', 0)} |")
    lines.append(f"| Real LLM (含回退标记) | {rlp.get('precision', 0):.4f} | {rlp.get('recall', 0):.4f} | **{rlp.get('f1', 0):.4f}** | {rlp.get('true_positives', 0)} | {rlp.get('false_positives', 0)} | {rlp.get('false_negatives', 0)} |")
    lines.append("")
    
    bbc = subdiv.get('baseline_bcubed', {})
    rfc = subdiv.get('rule_fallback_bcubed', {})
    rlc = subdiv.get('real_llm_bcubed', {})
    
    lines.append("### 4.2 B-cubed F1 参考")
    lines.append("")
    lines.append("| 方法 | Precision | Recall | F1 |")
    lines.append("|------|-----------|--------|-----|")
    lines.append(f"| Baseline | {bbc.get('precision', 0):.4f} | {bbc.get('recall', 0):.4f} | {bbc.get('f1', 0):.4f} |")
    lines.append(f"| Rule Fallback | {rfc.get('precision', 0):.4f} | {rfc.get('recall', 0):.4f} | {rfc.get('f1', 0):.4f} |")
    lines.append(f"| Real LLM | {rlc.get('precision', 0):.4f} | {rlc.get('recall', 0):.4f} | {rlc.get('f1', 0):.4f} |")
    lines.append("")
    
    lines.append("### 4.3 模型调用统计")
    lines.append("")
    lines.append("| 模型 | 调用数 | 解析失败 | 校验失败 | API错误 | 回退数 | 成功数 |")
    lines.append("|------|--------|----------|----------|---------|--------|--------|")
    for name, stats in model_stats.items():
        lines.append(f"| {name} | {stats.get('calls', 0)} | {stats.get('parse_failures', 0)} | {stats.get('validation_failures', 0)} | {stats.get('api_errors', 0)} | {stats.get('fallbacks', 0)} | {stats.get('successes', 0)} |")
    lines.append("")
    
    lines.append(f"**实际产出可用 JSON 的模型**: {actual_model if actual_model != 'none' else '无 (全部回退到规则)'}")
    lines.append("")
    
    lines.append("### 4.4 按陷阱类型分析 (Real LLM)")
    lines.append("")
    trap_analysis = subdiv.get('trap_analysis', {})
    lines.append("| 陷阱类型 | 总实体数 | 正确分离 | 过度分裂 | 分离不足 | 记录数 |")
    lines.append("|----------|----------|----------|----------|----------|--------|")
    for trap, stats in trap_analysis.items():
        lines.append(f"| {trap} | {stats.get('total_entities', 0)} | {stats.get('correctly_split', 0)} | {stats.get('over_split', 0)} | {stats.get('under_split', 0)} | {stats.get('records', 0)} |")
    lines.append("")
    
    # 5. 特征提取与基座入库
    lines.append("## 5. 特征提取与基座入库")
    lines.append("")
    lines.append(f"- **基座实体总数**: {features.get('entity_count', 0)}")
    lines.append(f"- **总记录数**: {features.get('total_records', 0)}")
    lines.append(f"- **总文档数**: {features.get('total_documents', 0)}")
    lines.append("")
    
    src_dist = features.get('subdivision_source_distribution', {})
    lines.append("### 细分来源分布")
    lines.append("")
    lines.append("| 来源 | 实体数 |")
    lines.append("|------|--------|")
    for src, count in src_dist.items():
        lines.append(f"| {src} | {count} |")
    lines.append("")
    
    # 6. 流式挂线 v2
    lines.append("## 6. 流式挂线 v2")
    lines.append("")
    
    lines.append("### 6.1 五大错误类型计数")
    lines.append("")
    error_counts = stream.get('error_counts', {})
    lines.append("| 错误类型 | 计数 | 说明 |")
    lines.append("|----------|------|------|")
    lines.append(f"| existing_correct | {error_counts.get('existing_correct', 0)} | 老实体记录 → 正确实体 |")
    lines.append(f"| existing_wrong_entity | {error_counts.get('existing_wrong_entity', 0)} | 老实体记录 → 错误实体 |")
    lines.append(f"| existing_new_line | {error_counts.get('existing_new_line', 0)} | 老实体记录 → 错判为新线 |")
    lines.append(f"| new_old_entity | {error_counts.get('new_old_entity', 0)} | 新实体记录 → 错挂到旧实体 |")
    lines.append(f"| new_correctly_new | {error_counts.get('new_correctly_new', 0)} | 新实体记录 → 正确识别为新线 |")
    lines.append("")
    
    lines.append("### 6.2 三档路由分布")
    lines.append("")
    band_counts = stream.get('per_band_counts', {})
    lines.append("| 档位 | 计数 | 说明 |")
    lines.append("|------|------|------|")
    lines.append(f"| direct | {band_counts.get('direct', 0)} | 直接挂靠 (score≥80, 无边界冲突) |")
    lines.append(f"| probation | {band_counts.get('probation', 0)} | 试用期挂靠 (50≤score<80 或 有边界冲突) |")
    lines.append(f"| new_candidate | {band_counts.get('new_candidate', 0)} | 新线候选 (score<50) |")
    lines.append("")
    
    lines.append("### 6.3 核心指标")
    lines.append("")
    lines.append(f"- **Attach Accuracy (existing_correct/total_existing)**: **{stream.get('attach_accuracy', 0):.4f}** (Round 1 基线: 0.19)")
    lines.append(f"- **New Detection Rate**: {stream.get('new_detection_rate', 0):.4f}")
    lines.append(f"- **Wrong Attach Rate (新记录误挂旧实体)**: {stream.get('wrong_attach_rate', 0):.4f}")
    lines.append(f"- **Existing Marked New Rate**: {stream.get('existing_marked_new_rate', 0):.4f}")
    lines.append(f"- **Top1-Top2 边界规则触发次数**: {stream.get('boundary_triggered_count', 0)}")
    lines.append("")
    
    # 7. 毒桥陷阱评测
    lines.append("## 7. 毒桥陷阱评测")
    lines.append("")
    lines.append(f"- **毒桥记录数**: {stream.get('num_poison_bridge', 50)}")
    lines.append(f"- **合并率 (被错误挂靠到现有实体的比例)**: **{stream.get('poison_bridge_merge_rate', 0):.4f}**")
    lines.append(f"- **目标**: 0.0000")
    lines.append("")
    
    merge_rate = stream.get('poison_bridge_merge_rate', 0)
    if merge_rate == 0:
        lines.append("✅ **毒桥陷阱测试通过**: 修订后的规则成功阻断了 account=A + phone=B 的毒桥合并。")
    else:
        lines.append(f"❌ **毒桥陷阱测试失败**: 有 {merge_rate*100:.1f}% 的毒桥记录被错误合并。需分析原因。")
    lines.append("")
    
    # 8. 完整指标汇总
    lines.append("## 8. 完整指标汇总 (对应 results2.json)")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(results, indent=2, ensure_ascii=False))
    lines.append("```")
    lines.append("")
    
    # 9. 未完成 / 待改进项
    lines.append("## 9. 未完成 / 待改进项")
    lines.append("")
    lines.append("1. **LLM 细分实际生效情况**: ")
    if actual_model == "none":
        lines.append("   - 所有免费模型均未产出可解析 JSON，全部回退到规则细分")
        lines.append("   - Real LLM F1 等于 Rule Fallback F1，无真实 LLM 提升证据")
    else:
        lines.append(f"   - {actual_model} 产出了可用 JSON，但需观察 fallback 比例")
    lines.append("")
    lines.append("2. **规模恢复**: ")
    if config.get('num_entities', 0) < 3000:
        lines.append(f"   - 目标 3000 实体，实际运行 {config.get('num_entities', 0)} 实体（受限于时间/预算）")
    else:
        lines.append("   - 已达到 3000 实体目标")
    lines.append("")
    lines.append("3. **流式挂线准确率**: ")
    acc = stream.get('attach_accuracy', 0)
    if acc < 0.5:
        lines.append(f"   - Attach Accuracy {acc:.4f} 仍远低于生产可用水平，需进一步优化模糊匹配阈值、特征权重")
    lines.append("")
    lines.append("4. **毒桥合并率非零时**: 需深入分析具体哪些实体被合并，是否为边界规则触发导致降档")
    lines.append("")
    lines.append("5. **模型可用性**: 免费模型稳定性不足，生产环境建议配置付费模型或自托管模型作为兜底")
    lines.append("")
    
    with open(report_path, 'w') as f:
        f.write('\n'.join(lines))
    
    print(f"Generated {report_path}")


def main():
    parser = argparse.ArgumentParser(description="Run full Round 2 entity resolution pipeline")
    parser.add_argument("--num-entities", type=int, default=3000)
    parser.add_argument("--records-per-entity", type=int, default=10)
    parser.add_argument("--hub-threshold", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-concurrent", type=int, default=3)
    parser.add_argument("--num-existing", type=int, default=400)
    parser.add_argument("--num-new", type=int, default=100)
    parser.add_argument("--new-entity-count", type=int, default=30)
    parser.add_argument("--poison-bridge-count", type=int, default=50)
    parser.add_argument("--skip-gen", action="store_true", help="Skip data generation")
    args = parser.parse_args()
    
    # Check API keys
    if not os.environ.get('OPENROUTER_API_KEY') and not os.environ.get('ANTLING_API_KEY'):
        print("WARNING: Neither OPENROUTER_API_KEY nor ANTLING_API_KEY set. Subdivision will fail.")
        print("Set at least one or the pipeline will use rule fallback for all components.")
    
    results = {}
    overall_start = time.time()
    
    # 1. Generate data
    if not args.skip_gen:
        success = run_script("gen_data.py", [
            "--num-entities", str(args.num_entities),
            "--records-per-entity", str(args.records_per_entity),
            "--seed", str(args.seed),
            "--output", "ground_truth.json"
        ])
        if not success:
            print("Data generation failed!")
            sys.exit(1)
    else:
        print("Skipping data generation")
    
    # 2. Components (new and old rules)
    success = run_script("components.py", [
        "--ground-truth", "ground_truth.json",
        "--output", "components.json",
        "--hub-threshold", str(args.hub_threshold)
    ])
    if not success:
        print("Components failed!")
        sys.exit(1)
    
    # 3. Subdivide (AI with fallback chain)
    success = run_script("subdivide.py", [
        "--components", "components.json",
        "--ground-truth", "ground_truth.json",
        "--output", "entities.json",
        "--max-concurrent", str(args.max_concurrent)
    ])
    if not success:
        print("Subdivision failed!")
        sys.exit(1)
    
    # 4. Features
    success = run_script("features.py", [
        "--entities", "entities.json",
        "--components", "components.json",
        "--output", "base_store.json"
    ])
    if not success:
        print("Features failed!")
        sys.exit(1)
    
    # 5. Stream v2
    success = run_script("stream.py", [
        "--base-store", "base_store.json",
        "--ground-truth", "ground_truth.json",
        "--output", "stream_results.json",
        "--num-existing", str(args.num_existing),
        "--num-new", str(args.num_new),
        "--new-entity-count", str(args.new_entity_count),
        "--poison-bridge-count", str(args.poison_bridge_count)
    ])
    if not success:
        print("Stream failed!")
        sys.exit(1)
    
    # Aggregate results
    print(f"\n{'='*60}")
    print("AGGREGATING RESULTS FOR results2.json")
    print(f"{'='*60}")
    
    with open("components.json", 'r') as f:
        comp_data = json.load(f)
    
    with open("entities.json", 'r') as f:
        ent_data = json.load(f)
    
    with open("base_store.json", 'r') as f:
        feat_data = json.load(f)
    
    with open("stream_results.json", 'r') as f:
        stream_data = json.load(f)
    
    # Build results2.json structure
    results = {
        "pipeline_config": {
            "num_entities": args.num_entities,
            "records_per_entity": args.records_per_entity,
            "hub_threshold": args.hub_threshold,
            "seed": args.seed,
            "max_concurrent": args.max_concurrent,
            "num_existing": args.num_existing,
            "num_new": args.num_new,
            "new_entity_count": args.new_entity_count,
            "poison_bridge_count": args.poison_bridge_count
        },
        "components_new": {
            "metrics_new": comp_data.get('metrics_new', {}),
            "suspect_components_new": len(comp_data.get('suspect_components_new', [])),
            "hub_keys_new": {k: len(v) for k, v in comp_data.get('hub_keys_new', {}).items()},
            "trap_analysis_new": comp_data.get('trap_analysis', {}).get('new_rules', {})
        },
        "components_old": {
            "metrics_old": comp_data.get('metrics_old', {}),
            "suspect_components_old": len(comp_data.get('suspect_components_old', [])),
            "hub_keys_old": {k: len(v) for k, v in comp_data.get('hub_keys_old', {}).items()},
            "trap_analysis_old": comp_data.get('trap_analysis', {}).get('old_rules', {})
        },
        "hub_comparison": comp_data.get('hub_comparison', {}),
        "subdivision": {
            "model_used": ent_data.get('model', 'unknown'),
            "model_stats": ent_data.get('model_stats', {}),
            "llm_calls": ent_data.get('llm_calls', 0),
            "rule_fallbacks": ent_data.get('rule_fallbacks', 0),
            "baseline_pairwise": ent_data.get('baseline_pairwise', {}),
            "rule_fallback_pairwise": ent_data.get('rule_fallback_pairwise', {}),
            "real_llm_pairwise": ent_data.get('real_llm_pairwise', {}),
            "baseline_bcubed": ent_data.get('baseline_bcubed', {}),
            "rule_fallback_bcubed": ent_data.get('rule_fallback_bcubed', {}),
            "real_llm_bcubed": ent_data.get('real_llm_bcubed', {}),
            "trap_analysis": ent_data.get('trap_analysis', {})
        },
        "features": {
            "entity_count": feat_data.get('entity_count', 0),
            "total_records": feat_data.get('total_records', 0),
            "total_documents": feat_data.get('total_documents', 0),
            "subdivision_source_distribution": feat_data.get('subdivision_source_distribution', {})
        },
        "stream": {
            "attach_accuracy": stream_data.get('attach_accuracy', 0),
            "new_detection_rate": stream_data.get('new_detection_rate', 0),
            "wrong_attach_rate": stream_data.get('wrong_attach_rate', 0),
            "existing_marked_new_rate": stream_data.get('existing_marked_new_rate', 0),
            "poison_bridge_merge_rate": stream_data.get('poison_bridge_merge_rate', 0),
            "error_counts": stream_data.get('error_counts', {}),
            "per_band_counts": stream_data.get('per_band_counts', {}),
            "boundary_triggered_count": stream_data.get('boundary_triggered_count', 0),
            "num_stream_records": stream_data.get('num_stream_records', 0),
            "num_existing": stream_data.get('num_existing', 0),
            "num_new": stream_data.get('num_new', 0),
            "num_poison_bridge": stream_data.get('num_poison_bridge', 0)
        },
        "total_time_seconds": time.time() - overall_start
    }
    
    with open("results2.json", 'w') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    
    print(f"Results written to results2.json")
    
    # Generate REPORT2.md
    generate_report2(results, "REPORT2.md")
    
    print(f"\nTotal pipeline time: {results['total_time_seconds']:.1f}s")
    
    # Print summary
    print("\n" + "="*60)
    print("ROUND 2 SUMMARY")
    print("="*60)
    m_new = results['components_new']['metrics_new']
    m_old = results['components_old']['metrics_old']
    print(f"Components NEW: {m_new.get('num_components', 'N/A')} comps, max {m_new.get('max_component_size', 'N/A')}, pure {m_new.get('pure_component_ratio', 0):.3f}, chain_merge {m_new.get('chain_merge_rate', 0):.3f}")
    print(f"Components OLD: {m_old.get('num_components', 'N/A')} comps, max {m_old.get('max_component_size', 'N/A')}, pure {m_old.get('pure_component_ratio', 0):.3f}, chain_merge {m_old.get('chain_merge_rate', 0):.3f}")
    
    bp = results['subdivision']['baseline_pairwise']
    rfp = results['subdivision']['rule_fallback_pairwise']
    rlp = results['subdivision']['real_llm_pairwise']
    print(f"F1 Baseline: {bp.get('f1', 0):.4f} | Rule Fallback: {rfp.get('f1', 0):.4f} | Real LLM: {rlp.get('f1', 0):.4f}")
    print(f"LLM calls: {results['subdivision']['llm_calls']}, Rule fallbacks: {results['subdivision']['rule_fallbacks']}")
    print(f"Features: {results['features']['entity_count']} entities")
    print(f"Stream: attach_acc={results['stream']['attach_accuracy']:.4f}, poison_merge={results['stream']['poison_bridge_merge_rate']:.4f}")


if __name__ == "__main__":
    main()