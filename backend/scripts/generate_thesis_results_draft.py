from __future__ import annotations

from pathlib import Path

import pandas as pd


def _pick_best(df: pd.DataFrame, col: str, maximize: bool) -> str:
    idx = df[col].idxmax() if maximize else df[col].idxmin()
    return str(df.loc[idx, 'algorithm'])


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    csv_path = root / 'outputs' / 'tables' / 'compare_script_compare_metrics.csv'
    out_path = root / 'outputs' / 'tables' / 'thesis_results_draft.md'

    if not csv_path.exists():
        raise SystemExit(f'未找到实验结果文件: {csv_path}，请先运行 run_experiment_comparison.py')

    df = pd.read_csv(csv_path)

    best_avg = _pick_best(df, 'avg_response_min', maximize=False)
    best_max = _pick_best(df, 'max_response_min', maximize=False)
    best_util = _pick_best(df, 'utilization_ratio', maximize=True)
    best_fair = _pick_best(df, 'fairness_index', maximize=True)
    best_hv = _pick_best(df, 'hypervolume', maximize=True)
    best_speed = _pick_best(df, 'convergence_speed_iter', maximize=False)

    lines = []
    lines.append('# 论文结果章节草稿（自动生成）')
    lines.append('')
    lines.append('## 1. 实验设置')
    lines.append('- 对比算法：`MOPSO`、`MOGA`、`WOA`')
    lines.append('- 指标：平均响应时间、最大响应时间、资源利用率、公平性指数、收敛速度、超体积')
    lines.append('- 数据来源：时序呼叫数据集 + 同一初始孪生状态下的数字孪生仿真')
    lines.append('')
    lines.append('## 2. 主要结果')
    lines.append(f'- 在平均响应时间指标上，最优策略为 **{best_avg}**。')
    lines.append(f'- 在最大响应时间指标上，最优策略为 **{best_max}**。')
    lines.append(f'- 在资源利用率指标上，最优策略为 **{best_util}**。')
    lines.append(f'- 在公平性指标上，最优策略为 **{best_fair}**。')
    lines.append(f'- 在超体积指标上，最优算法为 **{best_hv}**。')
    lines.append(f'- 在收敛速度指标上，最优算法为 **{best_speed}**。')
    lines.append('')
    lines.append('从整体趋势看，多目标算法在相同预测输入和初始状态下呈现出不同的效率-公平性权衡。超体积与收敛速度指标可以辅助说明 Pareto 解集质量与算法搜索稳定性。')
    lines.append('')
    lines.append('## 3. 对比结果表')
    lines.append(df.to_markdown(index=False))
    lines.append('')
    lines.append('## 4. 图像说明（可放在论文图注）')
    lines.append('- 图X展示了不同算法在平均响应时间、公平性和超体积指标上的对比。')
    lines.append('- 可见不同多目标算法在响应效率、资源利用和解集质量方面存在差异，说明算法选择会直接影响闭环调度表现。')

    out_path.write_text('\n'.join(lines), encoding='utf-8')
    print(f'生成完成: {out_path}')


if __name__ == '__main__':
    main()
