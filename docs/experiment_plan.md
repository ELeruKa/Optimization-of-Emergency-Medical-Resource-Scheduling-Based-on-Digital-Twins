# 实验设计说明

## 目标
比较三种多目标优化算法在应急医疗资源调度中的性能差异：
1. `mopso`：多目标粒子群优化。
2. `moga`：多目标遗传算法。
3. `woa`：鲸鱼优化算法。

## 设置
- 数据：`data/raw/ems_calls_timeseries_complex.csv`
- 预测模型：`ARIMA` 或 `MA`
- 仿真时长：60分钟/轮
- 资源总量：30辆急救车、460张床位
- 对比原则：同一预测输入、同一初始孪生状态、同一医院转运策略

## 指标
- 平均响应时间（越低越好）
- 最大响应时间（越低越好）
- 资源利用率（越高越好）
- 公平性指数（越高越好）
- 收敛速度（越低越好）
- 超体积（越高越好）

## 输出文件
- `outputs/tables/compare_<run_id>_metrics.csv`
- `outputs/tables/compare_<run_id>_convergence.csv`
- `outputs/tables/compare_<run_id>_hypervolume.csv`
- `outputs/figures/compare_<run_id>_metrics.png`
- `outputs/figures/compare_<run_id>_convergence.png`
- `outputs/figures/compare_<run_id>_hypervolume.png`
