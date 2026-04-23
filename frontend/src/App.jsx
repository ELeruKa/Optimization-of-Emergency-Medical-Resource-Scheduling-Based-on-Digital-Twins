import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import { getMapState, injectEvent, runComparison, runLoopCycle } from './api/client';
import ComparisonBoard from './components/ComparisonBoard';
import ControlPanel from './components/ControlPanel';
import EventConsole from './components/EventConsole';
import MapmostTwinMap from './components/MapmostTwinMap';
import MetricsBoard from './components/MetricsBoard';
import OptimizationBoard from './components/OptimizationBoard';
import PredictionChart from './components/PredictionChart';
import { DEFAULT_TOTAL_BEDS } from './config/runtime';
import useLoopSocket from './hooks/useLoopSocket';
import useTwinState from './hooks/useTwinState';

function nowStamp() {
  return new Date().toLocaleTimeString('zh-CN', { hour12: false });
}

function formatDuration(ms) {
  const n = Number(ms);
  if (!Number.isFinite(n) || n <= 0) {
    return '0.0s';
  }
  return `${(n / 1000).toFixed(1)}s`;
}

function hospitalPolicyText(policy) {
  const map = {
    nearest_available: '最近可用医院',
    most_available: '余床最多医院',
    score: '距离-容量综合',
  };
  return map[policy] || policy;
}

export default function App() {
  const [autoRun, setAutoRun] = useState(true);
  const [autoIntervalSec, setAutoIntervalSec] = useState(5);
  const [loopData, setLoopData] = useState(null);
  const [mapState, setMapState] = useState(null);
  const [logs, setLogs] = useState([]);
  const [model, setModel] = useState('arima');
  const [algorithm, setAlgorithm] = useState('mopso');
  const [hospitalPolicy, setHospitalPolicy] = useState('nearest_available');
  const [loading, setLoading] = useState(false);
  const [comparisonLoading, setComparisonLoading] = useState(false);
  const [comparisonData, setComparisonData] = useState(null);
  const [animTick, setAnimTick] = useState(0);
  const [animationSpeed, setAnimationSpeed] = useState(1);
  const [cycleTiming, setCycleTiming] = useState({
    mode: '-',
    cycleId: 0,
    computeMs: 0,
    waitMs: 0,
    totalMs: 0,
  });
  const inFlightRef = useRef(false);
  const latestCycleRef = useRef(0);

  const appendLog = useCallback((text) => {
    setLogs((prev) => [`[${nowStamp()}] ${text}`, ...prev].slice(0, 80));
  }, []);

  const fetchMap = useCallback(async () => {
    try {
      const res = await getMapState();
      setMapState(res);
    } catch (err) {
      appendLog(`地图资源加载失败: ${String(err.message || err)}`);
    }
  }, [appendLog]);

  const handleAutoCycleTiming = useCallback((stats) => {
    const cycleId = Number(stats?.result?.cycleId || 0);
    setCycleTiming({
      mode: 'auto',
      cycleId,
      computeMs: Math.max(0, Number(stats?.computeMs) || 0),
      waitMs: Math.max(0, Number(stats?.waitMs) || 0),
      totalMs: Math.max(0, Number(stats?.totalMs) || 0),
    });
  }, []);

  const runOnce = useCallback(async (opts = {}) => {
    const trigger = opts?.trigger === 'auto' ? 'auto' : 'manual';
    if (inFlightRef.current) {
      return { skipped: true, cycleId: 0, computeMs: 0 };
    }
    const startedAt = Date.now();
    inFlightRef.current = true;
    setLoading(true);
    let acceptedCycleId = 0;
    try {
      const res = await runLoopCycle({
        model,
        algorithm,
        totalAmbulances: 30,
        totalBeds: DEFAULT_TOTAL_BEDS,
        hospitalPolicy,
      });
      const cycleId = Number(res.cycle_id) || 0;
      if (cycleId >= latestCycleRef.current) {
        acceptedCycleId = cycleId;
        latestCycleRef.current = cycleId;
        setLoopData({ ...res, _receivedAt: Date.now() });
        const elapsedSec = ((Date.now() - startedAt) / 1000).toFixed(1);
        const feedbackStatus = res.feedback_triggered
          ? `反馈触发=是 / ${res.feedback?.applied ? '已采纳候选方案' : '保留基线方案'}`
          : '反馈触发=否';
        appendLog(`闭环周期 ${res.cycle_id} 完成, 耗时${elapsedSec}s, ${feedbackStatus}`);
        if (res.feedback?.decision_note) {
          appendLog(`反馈说明: ${res.feedback.decision_note}`);
        }
      }
    } catch (err) {
      appendLog(`闭环执行失败: ${String(err.message || err)}`);
    } finally {
      inFlightRef.current = false;
      setLoading(false);
    }
    const computeMs = Math.max(0, Date.now() - startedAt);
    if (acceptedCycleId > 0 && trigger !== 'auto') {
      setCycleTiming({
        mode: trigger,
        cycleId: acceptedCycleId,
        computeMs,
        waitMs: 0,
        totalMs: computeMs,
      });
    }
    return {
      skipped: false,
      cycleId: acceptedCycleId,
      computeMs,
      trigger,
    };
  }, [appendLog, model, algorithm, hospitalPolicy]);

  const handleInjectEvent = useCallback(
    async ({ district, intensity, durationCycles }) => {
      try {
        const res = await injectEvent({ district, intensity, durationCycles });
        appendLog(
          `注入事件成功: ${res.district}, 强度x${res.intensity.toFixed(1)}, 持续${res.duration_cycles}轮`
        );
        await runOnce();
      } catch (err) {
        appendLog(`注入失败: ${String(err.message || err)}`);
      }
    },
    [appendLog, runOnce]
  );

  const handleRunComparison = useCallback(async () => {
    if (comparisonLoading) {
      return;
    }
    setComparisonLoading(true);
      try {
      const runId = `ui_${new Date().toISOString().replace(/[:.]/g, '-')}`;
      const res = await runComparison({
        runId,
        model,
        saveOutputs: true,
        totalAmbulances: 30,
        totalBeds: DEFAULT_TOTAL_BEDS,
        hospitalPolicy,
      });
      setComparisonData(res);
      appendLog(`算法对比实验完成（run_id=${runId}），结果已写入 outputs 目录`);
    } catch (err) {
      appendLog(`对比实验失败: ${String(err.message || err)}`);
    } finally {
      setComparisonLoading(false);
    }
  }, [appendLog, comparisonLoading, model, hospitalPolicy]);

  useEffect(() => {
    fetchMap();
  }, [fetchMap]);

  useEffect(() => {
    const timer = setInterval(() => {
      setAnimTick((v) => v + 1);
    }, 200);
    return () => clearInterval(timer);
  }, []);

  useLoopSocket(autoRun, Math.round(autoIntervalSec * 1000), runOnce, handleAutoCycleTiming);

  const twinState = useTwinState(loopData, mapState, animTick, animationSpeed);

  const statusText = useMemo(() => {
    if (!loopData) {
      if (loading) {
        return `首轮闭环执行中 | 模型 ${model.toUpperCase()} | 算法 ${algorithm.toUpperCase()} | 转运策略 ${hospitalPolicyText(hospitalPolicy)} | 目标周期 ${autoIntervalSec.toFixed(1)}s`;
      }
      return '等待首轮闭环数据';
    }
    const timingText =
      cycleTiming.cycleId > 0
        ? ` | 周期耗时(计算/等待/总计) ${formatDuration(cycleTiming.computeMs)}/${formatDuration(cycleTiming.waitMs)}/${formatDuration(cycleTiming.totalMs)}`
        : '';
    return `当前周期 ${loopData.cycle_id} | 模型 ${model.toUpperCase()} | 算法 ${algorithm.toUpperCase()} | 转运策略 ${hospitalPolicyText(hospitalPolicy)} | 目标周期 ${autoIntervalSec.toFixed(1)}s | ${loading ? '运行中' : '空闲'}${timingText}`;
  }, [loopData, model, algorithm, hospitalPolicy, autoIntervalSec, loading, cycleTiming]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <h1>数字孪生应急医疗资源调度优化系统</h1>
        <div className="subtitle">闭环流程: 需求预测 - 多目标优化 - 仿真执行 - 反馈重优化</div>
        <div className="subtitle">{statusText}</div>
        <div className="button-row" style={{ marginTop: 10 }}>
          <select value={model} onChange={(e) => setModel(e.target.value)}>
            <option value="arima">ARIMA 预测</option>
            <option value="ma">移动平均预测</option>
          </select>
          <button onClick={fetchMap}>刷新地图资源</button>
        </div>
      </header>

      <main className="layout">
        <section className="left-col">
          <ControlPanel
            autoRun={autoRun}
            onToggleAuto={() => setAutoRun((v) => !v)}
            onRunOnce={runOnce}
            autoIntervalSec={autoIntervalSec}
            onAutoIntervalSecChange={setAutoIntervalSec}
            onInjectEvent={handleInjectEvent}
            cycleId={loopData?.cycle_id}
            activeShocks={loopData?.active_shocks || {}}
            animationSpeed={animationSpeed}
            onAnimationSpeedChange={setAnimationSpeed}
            algorithm={algorithm}
            onAlgorithmChange={setAlgorithm}
            hospitalPolicy={hospitalPolicy}
            onHospitalPolicyChange={setHospitalPolicy}
            cycleTiming={cycleTiming}
          />
          <OptimizationBoard
            solution={loopData?.optimization}
            hospitalBeds={loopData?.simulation?.hospital_beds || []}
            feedback={loopData?.feedback}
            feedbackTriggered={loopData?.feedback_triggered}
            note={loopData?.note}
            algorithm={algorithm}
          />
          <EventConsole logs={logs} />
          <ComparisonBoard data={comparisonData} loading={comparisonLoading} onRun={handleRunComparison} />
        </section>

        <section className="right-col">
          <MapmostTwinMap
            ambulances={twinState.ambulances}
            hospitals={twinState.hospitals}
            demandHeat={twinState.demandHeat}
          />
          <PredictionChart prediction={loopData?.prediction} />
          <MetricsBoard metrics={loopData?.simulation?.metrics} />
        </section>
      </main>
    </div>
  );
}
