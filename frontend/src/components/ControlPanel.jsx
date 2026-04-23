import { useState } from 'react';

const DISTRICTS = ['浦东新区', '黄浦区', '徐汇区', '静安区', '闵行区', '杨浦区', '普陀区', '闸北区'];

export default function ControlPanel({
  autoRun,
  onToggleAuto,
  onRunOnce,
  autoIntervalSec,
  onAutoIntervalSecChange,
  onInjectEvent,
  cycleId,
  activeShocks,
  animationSpeed,
  onAnimationSpeedChange,
  algorithm,
  onAlgorithmChange,
  hospitalPolicy,
  onHospitalPolicyChange,
  cycleTiming,
}) {
  const [district, setDistrict] = useState(DISTRICTS[0]);
  const [intensity, setIntensity] = useState(1.8);
  const [duration, setDuration] = useState(3);
  const formatMs = (ms) => `${(Math.max(0, Number(ms) || 0) / 1000).toFixed(1)}s`;
  const targetMs = Math.max(0, Number(autoIntervalSec) || 0) * 1000;
  const cycleComputeMs = Math.max(0, Number(cycleTiming?.computeMs) || 0);
  const cycleWaitMs = Math.max(0, Number(cycleTiming?.waitMs) || 0);
  const cycleTotalMs = Math.max(0, Number(cycleTiming?.totalMs) || 0);
  const isOverTarget = cycleComputeMs > targetMs;

  const onTargetCycleChange = (raw) => {
    const n = Number(raw);
    if (!Number.isFinite(n)) {
      onAutoIntervalSecChange(1);
      return;
    }
    const clamped = Math.min(120, Math.max(1, n));
    onAutoIntervalSecChange(Number(clamped.toFixed(1)));
  };

  return (
    <div className="card">
      <div className="card-title">闭环控制台</div>
      <div className="row-line">当前周期: {cycleId || 0}</div>
      <div className="row-line">自动闭环: {autoRun ? '开启' : '关闭'}</div>
      <div className="row-line">目标周期总时长: {formatMs(targetMs)}（计算 + 等待）</div>
      <div className="row-line">
        最近周期耗时(计算/等待/总计): {formatMs(cycleComputeMs)} / {formatMs(cycleWaitMs)} / {formatMs(cycleTotalMs)}
      </div>
      <div className="row-line">节奏状态: {isOverTarget ? '计算超出目标，等待已压缩为 0s' : '按目标周期节奏运行'}</div>
      <div className="button-row">
        <button onClick={onToggleAuto}>{autoRun ? '暂停自动循环' : '启动自动循环'}</button>
        <button onClick={onRunOnce}>手动执行一轮</button>
      </div>

      <div className="input-row">
        <label>目标周期/s</label>
        <input
          type="number"
          min="1"
          max="120"
          step="0.5"
          value={autoIntervalSec}
          onChange={(e) => onTargetCycleChange(e.target.value)}
        />
      </div>

      <div className="mini-title">可视化动画速度</div>
      <div className="input-row">
        <label>速度倍率</label>
        <div className="speed-control">
          <input
            type="range"
            min="0.5"
            max="3"
            step="0.25"
            value={animationSpeed}
            onChange={(e) => onAnimationSpeedChange(Number(e.target.value))}
          />
          <span>{Number(animationSpeed).toFixed(2)}x</span>
        </div>
      </div>

      <div className="mini-title">医院转运策略</div>
      <div className="input-row">
        <label>优化算法</label>
        <select value={algorithm} onChange={(e) => onAlgorithmChange(e.target.value)}>
          <option value="mopso">MOPSO（粒子群）</option>
          <option value="moga">MOGA（遗传算法）</option>
          <option value="woa">WOA（鲸鱼优化）</option>
        </select>
      </div>
      <div className="input-row">
        <label>分配方式</label>
        <select value={hospitalPolicy} onChange={(e) => onHospitalPolicyChange(e.target.value)}>
          <option value="nearest_available">最近可用医院</option>
          <option value="most_available">余床最多医院</option>
          <option value="score">距离-容量综合</option>
        </select>
      </div>

      <div className="mini-title">突发事件注入</div>
      <div className="input-row">
        <label>区域</label>
        <select value={district} onChange={(e) => setDistrict(e.target.value)}>
          {DISTRICTS.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
      </div>
      <div className="input-row">
        <label>强度</label>
        <input
          type="number"
          min="1"
          max="3"
          step="0.1"
          value={intensity}
          onChange={(e) => setIntensity(Number(e.target.value))}
        />
      </div>
      <div className="input-row">
        <label>持续轮数</label>
        <input
          type="number"
          min="1"
          max="12"
          value={duration}
          onChange={(e) => setDuration(Number(e.target.value))}
        />
      </div>
      <button
        onClick={() =>
          onInjectEvent({
            district,
            intensity,
            durationCycles: duration,
          })
        }
      >
        注入突发事件
      </button>

      <div className="mini-title">当前冲击状态</div>
      {Object.keys(activeShocks || {}).length === 0 ? (
        <div className="row-line">无</div>
      ) : (
        Object.entries(activeShocks).map(([k, v]) => (
          <div key={k} className="row-line">{k}: x{Number(v).toFixed(2)}</div>
        ))
      )}
    </div>
  );
}
