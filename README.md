# Digital Twin EMS Optimization Prototype

基于数字孪生的应急医疗资源调度优化原型系统（本科毕设可运行版）。

## 已实现模块（对应论文技术路线）
- Step 1-3: 系统建模、目标约束、数字孪生状态与反馈控制框架
- Step 4: 数据构建与预处理（时序急救呼叫）
- Step 5: 需求预测（ARIMA + MA 基线）
- Step 6: 多目标 PSO 调度优化（MOPSO，自定义实现）
- Step 7: SimPy 事件驱动数字孪生仿真（急救车/床位/响应时间）
- Step 7(闭环): 预测 -> 优化 -> 仿真 -> 反馈动态重优化
- Step 8: 算法对比分析（MOPSO、MOGA、WOA）与表图输出
- 前端: React + Mapmost 地图 + 中文仪表盘 + 突发事件注入

## 目录说明
- `backend/app`: FastAPI 后端与算法模块
- `backend/scripts`: 数据生成、闭环演示、实验对比脚本
- `frontend`: 可视化与地图交互
- `data/raw`: 时序呼叫数据
- `data/static`: 医院与急救站点资源
- `outputs`: 自动生成的论文图表输出

## 默认数据源
- 系统已默认使用复杂数据集：`data/raw/ems_calls_timeseries_complex.csv`
- 若需重新生成复杂数据，可执行：
```bash
python backend/scripts/generate_complex_data.py
```

## 环境准备
1. 安装 Python 依赖（在项目根目录）：
```bash
pip install -r requirements.txt
```

2. 复制环境变量文件：
```bash
cp .env.example .env
cp frontend/.env.example frontend/.env
```

3. 配置 Mapmost：
- 在 `frontend/.env` 中填写 `VITE_MAPMOST_USER_ID`
- 可按需替换 `VITE_MAPMOST_STYLE_URL`

## 启动方式

### 启动后端
在 `digital-twin-ems/backend` 目录：
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 启动前端
在 `digital-twin-ems/frontend` 目录：
```bash
npm install
npm run dev
```

前端默认地址: `http://127.0.0.1:5173`

## 核心接口
- `GET /health`
- `GET /prediction/run?model=arima`
- `POST /optimization/run`
- `POST /simulation/run`
- `POST /loop/run-cycle`
- `POST /loop/inject-event`
- `GET /map/state`
- `GET /compare`
- `GET /analysis/compare`
- `POST /analysis/run-comparison`（历史兼容别名）

## 演示闭环流程
1. 打开前端页面，默认每 5 秒自动执行一轮闭环。
2. 地图展示急救车、医院、需求热力状态。
3. 在左侧“突发事件注入”中选择区域和强度，点击注入。
4. 系统自动触发下一轮重预测与重优化，观察指标变化。

## 运行论文实验对比（Step 8）
在 `digital-twin-ems` 根目录执行：
```bash
python backend/scripts/run_experiment_comparison.py
```

输出文件：
- `outputs/tables/compare_script_compare_metrics.csv`
- `outputs/tables/compare_script_compare_convergence.csv`
- `outputs/tables/compare_script_compare_hypervolume.csv`
- `outputs/figures/compare_script_compare_metrics.png`
- `outputs/figures/compare_script_compare_convergence.png`
- `outputs/figures/compare_script_compare_hypervolume.png`

生成论文结果章节草稿：
```bash
python backend/scripts/generate_thesis_results_draft.py
```

输出：
- `outputs/tables/thesis_results_draft.md`

## 备注
- 当前环境中若未安装依赖，无法直接运行 API，仅完成代码与语法层面检查。
- `backend/scripts/generate_mock_data.py` 为历史简单数据生成脚本，默认流程已不再使用。
