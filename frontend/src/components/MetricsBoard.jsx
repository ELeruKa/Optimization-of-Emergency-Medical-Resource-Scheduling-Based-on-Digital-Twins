import { useMemo, useState } from 'react';

const LABELS = {
  title: '\u5173\u952e\u6307\u6807',
  expand: '\u5c55\u5f00',
  collapse: '\u6536\u8d77',
  empty: '\u7b49\u5f85\u95ed\u73af\u6570\u636e...',
  avg: '\u5e73\u5747\u54cd\u5e94\u65f6\u95f4(\u5206\u949f)',
  max: '\u6700\u5927\u54cd\u5e94\u65f6\u95f4(\u5206\u949f)',
  util: '\u8d44\u6e90\u5229\u7528\u7387',
  fairness: '\u516c\u5e73\u6027\u6307\u6570',
};

export default function MetricsBoard({ metrics }) {
  const [collapsed, setCollapsed] = useState(false);

  const cards = useMemo(() => {
    if (!metrics) {
      return [];
    }

    return [
      { label: LABELS.avg, value: metrics.avg_response_min.toFixed(2) },
      { label: LABELS.max, value: metrics.max_response_min.toFixed(2) },
      { label: LABELS.util, value: `${(metrics.utilization_ratio * 100).toFixed(1)}%` },
      { label: LABELS.fairness, value: metrics.fairness_index.toFixed(3) },
    ];
  }, [metrics]);

  const summary = metrics
    ? `\u5e73\u5747\u54cd\u5e94 ${metrics.avg_response_min.toFixed(2)} \u5206\u949f | \u5229\u7528\u7387 ${(
        metrics.utilization_ratio * 100
      ).toFixed(1)}% | \u516c\u5e73\u6027 ${metrics.fairness_index.toFixed(3)}`
    : LABELS.empty;

  return (
    <div className="card compact-card metrics-panel">
      <div className="card-header">
        <div className="card-title">{LABELS.title}</div>
        <button
          type="button"
          className="toggle-button"
          onClick={() => setCollapsed((value) => !value)}
        >
          {collapsed ? LABELS.expand : LABELS.collapse}
        </button>
      </div>

      {collapsed ? (
        <div className="panel-collapsed-note">{summary}</div>
      ) : !metrics ? (
        <div className="row-line">{LABELS.empty}</div>
      ) : (
        <div className="metrics-grid">
          {cards.map((item) => (
            <div className="metric-card" key={item.label}>
              <div className="metric-label">{item.label}</div>
              <div className="metric-value">{item.value}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
