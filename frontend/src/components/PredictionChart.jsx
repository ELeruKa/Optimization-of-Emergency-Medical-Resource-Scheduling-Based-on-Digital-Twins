import { useState } from 'react';

const COLORS = ['#ea580c', '#2563eb', '#16a34a', '#dc2626', '#7c3aed', '#0891b2', '#ca8a04', '#db2777'];

function buildSeries(points = []) {
  const timestamps = Array.from(new Set(points.map((item) => String(item.timestamp || ''))))
    .filter(Boolean)
    .sort((a, b) => new Date(a).getTime() - new Date(b).getTime());

  const byDistrict = new Map();
  for (const point of points) {
    const district = String(point?.district || '');
    const timestamp = String(point?.timestamp || '');
    const value = Number(point?.predicted_calls);
    if (!district || !timestamp || !Number.isFinite(value)) {
      continue;
    }
    if (!byDistrict.has(district)) {
      byDistrict.set(district, new Map());
    }
    byDistrict.get(district).set(timestamp, value);
  }

  const series = Array.from(byDistrict.entries())
    .sort(([a], [b]) => a.localeCompare(b, 'zh-Hans-CN'))
    .map(([district, values], index) => ({
      district,
      color: COLORS[index % COLORS.length],
      values: timestamps.map((ts) => Number(values.get(ts) || 0)),
    }));

  return { timestamps, series };
}

function buildPath(values, width, height, maxValue) {
  if (!Array.isArray(values) || values.length === 0) {
    return '';
  }
  const steps = Math.max(1, values.length - 1);
  return values
    .map((value, index) => {
      const x = (index / steps) * width;
      const y = height - (Math.max(0, Number(value) || 0) / Math.max(1, maxValue)) * height;
      return `${index === 0 ? 'M' : 'L'}${x.toFixed(2)},${y.toFixed(2)}`;
    })
    .join(' ');
}

function formatHour(isoText) {
  const date = new Date(isoText);
  if (Number.isNaN(date.getTime())) {
    return '--';
  }
  return date.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', hour12: false });
}

function formatDateTime(isoText) {
  const date = new Date(isoText);
  if (Number.isNaN(date.getTime())) {
    return '--';
  }
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

export default function PredictionChart({ prediction }) {
  const [collapsed, setCollapsed] = useState(false);
  const points = Array.isArray(prediction?.points) ? prediction.points : [];
  const { timestamps, series } = buildSeries(points);

  if (series.length === 0 || timestamps.length === 0) {
    return (
      <div className="card compact-card prediction-panel">
        <div className="card-header">
          <div className="card-title">{'\u9884\u6d4b\u8d8b\u52bf'}</div>
          <button
            type="button"
            className="toggle-button"
            onClick={() => setCollapsed((value) => !value)}
          >
            {collapsed ? '\u5c55\u5f00' : '\u6536\u8d77'}
          </button>
        </div>
        <div className="row-line">{'\u7b49\u5f85\u9884\u6d4b\u7ed3\u679c...'}</div>
      </div>
    );
  }

  const nextHourRanking = series
    .map((item) => ({ district: item.district, value: item.values[0] || 0, color: item.color }))
    .sort((a, b) => b.value - a.value);
  const totalNextHour = nextHourRanking.reduce((sum, item) => sum + item.value, 0);
  const maxValue = Math.max(1, ...series.flatMap((item) => item.values));
  const topDistrict = nextHourRanking[0];

  return (
    <div className="card compact-card prediction-panel">
      <div className="card-header">
        <div className="card-title">{'\u9884\u6d4b\u8d8b\u52bf'}</div>
        <button
          type="button"
          className="toggle-button"
          onClick={() => setCollapsed((value) => !value)}
        >
          {collapsed ? '\u5c55\u5f00' : '\u6536\u8d77'}
        </button>
      </div>

      {collapsed ? (
        <div className="panel-collapsed-note">
          {'\u6eda\u52a8\u57fa\u51c6\u65f6\u95f4'}: {formatDateTime(prediction?.history_cutoff)} | {'\u4e0b\u4e00\u5c0f\u65f6\u603b\u9700\u6c42'}: {totalNextHour.toFixed(1)} | {'\u6700\u9ad8\u533a\u57df'}: {topDistrict?.district || '--'} {topDistrict ? topDistrict.value.toFixed(1) : '--'}
        </div>
      ) : (
        <>
          <div className="row-line">
            {'\u6eda\u52a8\u57fa\u51c6\u65f6\u95f4'}: {formatDateTime(prediction?.history_cutoff)} | {'\u6a21\u578b'}: {String(prediction?.model || '-').toUpperCase()} | {'\u9884\u6d4b\u6b65\u957f'}: {Number(prediction?.horizon_steps || timestamps.length)}
          </div>
          <div className="row-line">
            {'\u4e0b\u4e00\u5c0f\u65f6\u603b\u9700\u6c42'}: {totalNextHour.toFixed(1)}
          </div>

          <div className="prediction-summary-grid">
            {nextHourRanking.slice(0, 4).map((item) => (
              <div key={item.district} className="prediction-summary-card">
                <span className="prediction-dot" style={{ backgroundColor: item.color }} />
                <span className="prediction-summary-name">{item.district}</span>
                <span className="prediction-summary-value">{item.value.toFixed(1)}</span>
              </div>
            ))}
          </div>

          <svg className="prediction-svg" viewBox="0 0 640 192" preserveAspectRatio="none">
            <g transform="translate(28 8)">
              {[0, 0.25, 0.5, 0.75, 1].map((ratio) => {
                const y = 156 - ratio * 156;
                return (
                  <g key={ratio}>
                    <line x1="0" y1={y} x2="580" y2={y} className="prediction-grid-line" />
                    <text x="-8" y={y + 4} textAnchor="end" className="prediction-axis-text">
                      {(maxValue * ratio).toFixed(0)}
                    </text>
                  </g>
                );
              })}

              {timestamps.map((timestamp, index) => {
                const x = timestamps.length <= 1 ? 0 : (index / (timestamps.length - 1)) * 580;
                return (
                  <g key={timestamp}>
                    <line x1={x} y1="0" x2={x} y2="156" className="prediction-grid-line prediction-grid-line--vertical" />
                    <text x={x} y="176" textAnchor="middle" className="prediction-axis-text">
                      {formatHour(timestamp)}
                    </text>
                  </g>
                );
              })}

              {series.map((item) => (
                <path
                  key={item.district}
                  d={buildPath(item.values, 580, 156, maxValue)}
                  fill="none"
                  stroke={item.color}
                  strokeWidth="2.4"
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              ))}
            </g>
          </svg>

          <div className="prediction-legend">
            {series.map((item) => (
              <div key={item.district} className="prediction-legend-item">
                <span className="prediction-dot" style={{ backgroundColor: item.color }} />
                <span>{item.district}</span>
                <span className="prediction-legend-value">{(item.values[0] || 0).toFixed(1)}</span>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
