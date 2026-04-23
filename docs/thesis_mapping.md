# 论文映射说明

## 技术路线到代码模块映射

1. EMS 问题分析与系统建模
- `backend/app/core/modeling.py`
- `backend/app/core/objectives.py`
- `backend/app/core/constraints.py`

2. 多目标与约束定义
- `backend/app/optimization/fitness.py`
- `backend/app/optimization/encoding.py`

3. 数字孪生概念模型
- `backend/app/twin/state_manager.py`
- `backend/app/twin/feedback_controller.py`

4. 数据构建与预处理
- `backend/scripts/generate_mock_data.py`
- `backend/app/data/loader.py`
- `backend/app/data/preprocess.py`

5. 需求预测
- `backend/app/prediction/arima_predictor.py`
- `backend/app/prediction/ma_baseline.py`

6. 多目标 PSO 优化
- `backend/app/optimization/mopso.py`

7. 数字孪生仿真与反馈
- `backend/app/simulation/sim_engine.py`
- `backend/app/twin/loop_runner.py`
- `frontend/src/components/MapmostTwinMap.jsx`

8. 结果分析与对比
- `backend/app/analysis/comparison.py`
- `backend/app/api/routes_compare.py`
- `backend/app/api/routes_analysis.py`
- `backend/scripts/run_experiment_comparison.py`
- `backend/scripts/generate_thesis_results_draft.py`
