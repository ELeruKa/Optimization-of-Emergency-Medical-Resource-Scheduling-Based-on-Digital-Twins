# Digital Twin EMS

基于数字孪生的应急医疗资源调度优化原型系统。本项目面向本科毕业设计场景，围绕“需求预测 -> 多目标优化 -> 事件驱动仿真 -> 反馈重优化”构建了一个可运行、可演示、可生成论文实验结果的闭环原型。

## 项目概览

- 研究对象：城市急救呼叫需求与急救车、医院床位资源协同调度
- 业务闭环：需求预测 -> 资源配置优化 -> SimPy 仿真执行 -> 指标反馈 -> 动态重优化
- 默认数据：`data/raw/ems_calls_timeseries_complex.csv`
- 默认预测窗口：未来 `6` 个小时
- 默认自动闭环周期：前端每 `5` 秒触发一轮
- 默认算法：`MOPSO`
- 支持算法对比：`MOPSO`、`MOGA`、`WOA`
- 支持医院策略：`nearest_available`、`most_available`、`score`

## 当前已实现能力

- 时序急救呼叫数据读取、清洗与分区聚合
- `ARIMA` 与移动平均 (`MA`) 两种短时需求预测
- 多目标资源配置优化：
  救护车按区域分配，床位按医院分配
- SimPy 事件驱动仿真：
  模拟呼叫到达、派车等待、现场处置、转运送医、床位占用与释放
- 数字孪生状态跨周期延续：
  救护车运行状态、医院床位状态和突发事件冲击会在周期之间保留
- 反馈控制与重优化：
  当平均响应时间或公平性触发阈值时，系统自动生成候选方案并复评
- 前端可视化驾驶舱：
  中文仪表盘、地图态势、日志面板、算法切换、事件注入、对比实验面板
- 论文结果导出：
  指标 CSV、收敛曲线 CSV、超体积 CSV、结果图、章节草稿

## 系统架构

### 后端

- 框架：FastAPI
- 目录：`backend/app`
- 核心模块：
  - `prediction/`：需求预测
  - `optimization/`：MOPSO / MOGA / WOA
  - `simulation/`：SimPy 仿真与指标计算
  - `twin/`：闭环编排、反馈控制、运行态管理
  - `analysis/`：算法对比、图表输出
  - `api/`：REST 接口

### 前端

- 框架：React + Vite
- 目录：`frontend`
- 核心能力：
  - 自动轮询闭环执行
  - 地图展示急救车、医院、需求热力
  - 支持 Mapmost 地图
  - 当 Mapmost SDK 或授权不可用时，自动回退到本地动画地图

### 数据与输出

- `data/raw/`：呼叫时序数据
- `data/static/`：医院、急救站点等静态资源
- `docs/`：指标口径说明
- `outputs/`：实验导出结果

## 目录结构

```text
digital-twin-ems/
├─ backend/
│  ├─ app/
│  │  ├─ analysis/
│  │  ├─ api/
│  │  ├─ optimization/
│  │  ├─ prediction/
│  │  ├─ simulation/
│  │  └─ twin/
│  ├─ scripts/
│  └─ tests/
├─ data/
│  ├─ raw/
│  └─ static/
├─ docs/
├─ frontend/
└─ outputs/
```

## 环境要求

- Python 3.10+
- Node.js 18+
- npm 9+

## 安装与配置

### 1. 安装 Python 依赖

在项目根目录执行：

```bash
pip install -r requirements.txt
```

### 2. 安装前端依赖

在 `frontend` 目录执行：

```bash
npm install
```

### 3. 配置环境变量

后端配置：

```bash
cp .env.example .env
```

前端配置：

```bash
cp frontend/.env.example frontend/.env
```

如果你使用 PowerShell，也可以直接复制文件：

```powershell
Copy-Item .env.example .env
Copy-Item frontend/.env.example frontend/.env
```

关键变量说明：

- `API_HOST` / `API_PORT`：后端监听地址
- `PREDICTION_HORIZON`：预测步长，默认 `6`
- `LOOP_INTERVAL_SECONDS`：默认闭环周期，默认 `5`
- `DEFAULT_TOTAL_BEDS`：默认总床位数，默认 `460`
- `VITE_API_BASE_URL`：前端请求的后端地址
- `VITE_MAPMOST_USER_ID`：Mapmost 用户标识

说明：

- 不配置 `VITE_MAPMOST_USER_ID` 时，前端地图能力可能无法正常使用 Mapmost
- 即使 Mapmost 不可用，前端仍会自动退回本地动画地图，便于演示

## 启动方式

### 启动后端

在 `backend` 目录执行：

```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

也可以直接在项目根目录运行：

```powershell
.\run_demo.ps1
```

### 启动前端

在 `frontend` 目录执行：

```bash
npm run dev
```

默认访问地址：

- 前端：`http://127.0.0.1:5173`
- 后端：`http://127.0.0.1:8000`
- Swagger：`http://127.0.0.1:8000/docs`

## 演示流程

1. 启动后端与前端。
2. 打开前端页面，系统会自动开始闭环运行。
3. 在顶部切换预测模型、优化算法和医院策略。
4. 观察地图中的急救车轨迹、医院床位和需求热力变化。
5. 在左侧面板注入突发事件，查看系统下一轮的反馈重优化结果。
6. 在算法对比面板运行 `MOPSO / MOGA / WOA` 同口径实验。

## 核心接口

### 基础接口

- `GET /health`
- `GET /map/state`

### 预测

- `GET /prediction/run?model=arima`
- `GET /prediction/run?model=ma`

### 优化

- `POST /optimization/run`
- `POST /optimization/optimize`
- `POST /optimize`

### 仿真

- `POST /simulation/run`

### 闭环

- `POST /loop/run-cycle`
- `POST /loop/inject-event`

### 算法对比

- `GET /compare`
- `GET /analysis/compare`
- `POST /analysis/run-comparison`

## 关键脚本

- `python backend/scripts/run_single_cycle.py`
  快速执行单轮预测-优化-仿真闭环
- `python backend/scripts/run_closed_loop.py`
  命令行触发一轮完整闭环并打印关键指标
- `python backend/scripts/run_experiment_comparison.py`
  执行三算法对比实验并导出结果文件
- `python backend/scripts/generate_complex_data.py`
  重新生成复杂数据集
- `python backend/scripts/generate_thesis_results_draft.py`
  根据实验结果生成论文结果章节草稿

## 对比实验输出

运行：

```bash
python backend/scripts/run_experiment_comparison.py
```

默认会在 `outputs/` 下生成：

- `outputs/tables/compare_<run_id>_metrics.csv`
- `outputs/tables/compare_<run_id>_convergence.csv`
- `outputs/tables/compare_<run_id>_hypervolume.csv`
- `outputs/figures/compare_<run_id>_metrics.png`
- `outputs/figures/compare_<run_id>_convergence.png`
- `outputs/figures/compare_<run_id>_hypervolume.png`

## 指标口径

当前系统重点关注以下四类指标，详细定义见 [docs/metrics_definition.md](docs/metrics_definition.md)：

- `avg_response_min`：平均响应时间
- `max_response_min`：最大响应时间
- `utilization_ratio`：资源利用率
- `fairness_index`：公平性指数

这四项指标共同对应论文中的“效率 - 韧性 - 公平”评价框架。

## 测试

当前仓库已包含基础仿真测试，可执行：

```bash
pytest backend/tests/test_simulation.py -q
```

## 数据说明

- 当前默认时序数据为复杂数据集：
  `data/raw/ems_calls_timeseries_complex.csv`
- 当前静态医院数据位于：
  `data/static/hospitals.csv`
- 当前静态急救站点数据位于：
  `data/static/ambulance_stations.csv`

## 适用定位

本项目更适合作为：

- 本科毕业设计原型系统
- 论文实验平台
- 数字孪生闭环调度方法演示系统

而不是生产级 EMS 调度平台。仓库目前重点放在方法闭环完整性、实验可复现性和演示效果上。

## 备注

- `backend/scripts/generate_mock_data.py` 是历史简单数据生成脚本，默认流程已不再使用
- `outputs/` 默认被 `.gitignore` 忽略，不会自动提交到仓库
- 当前工作流允许在前端直接触发算法对比实验，结果落盘到本地 `outputs/` 目录
