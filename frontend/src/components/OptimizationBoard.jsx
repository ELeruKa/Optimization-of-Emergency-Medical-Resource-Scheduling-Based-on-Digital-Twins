function toInt(v) {
  const n = Number(v);
  return Number.isFinite(n) ? Math.max(0, Math.floor(n)) : 0;
}

function sortEntries(obj) {
  return Object.entries(obj || {}).sort(([a], [b]) => String(a).localeCompare(String(b), 'zh-Hans-CN'));
}

function formatScore(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n.toFixed(3) : '-';
}

function formatPercent(v) {
  const n = Number(v);
  return Number.isFinite(n) ? `${(n * 100).toFixed(1)}%` : '-';
}

function metricSummary(metrics) {
  if (!metrics) {
    return '-';
  }
  return `\u5e73\u5747\u54cd\u5e94 ${Number(metrics.avg_response_min).toFixed(2)} min | \u6700\u5927\u54cd\u5e94 ${Number(metrics.max_response_min).toFixed(2)} min | \u5229\u7528\u7387 ${formatPercent(metrics.utilization_ratio)} | \u516c\u5e73\u6027 ${Number(metrics.fairness_index).toFixed(3)}`;
}

export default function OptimizationBoard({
  solution,
  hospitalBeds = [],
  feedback,
  feedbackTriggered,
  note,
  algorithm = 'mopso',
}) {
  if (!solution) {
    return <div className="card">{'\u6682\u65e0\u4f18\u5316\u7ed3\u679c'}</div>;
  }

  const hasRuntimeBeds = Array.isArray(hospitalBeds) && hospitalBeds.length > 0;
  const sortedHospitalBeds = hasRuntimeBeds
    ? [...hospitalBeds].sort((a, b) => String(a?.name || '').localeCompare(String(b?.name || ''), 'zh-Hans-CN'))
    : [];
  const triggered = Boolean(feedback?.triggered ?? feedbackTriggered);
  const applied = Boolean(feedback?.applied);
  const feedbackReasons = Array.isArray(feedback?.reasons) ? feedback.reasons : [];

  return (
    <div className="card">
      <div className="card-title">{'\u4f18\u5316\u51b3\u7b56\u7ed3\u679c'}</div>
      <div className="status-line">{'\u5f53\u524d\u7b97\u6cd5'}: {String(algorithm).toUpperCase()}</div>
      <div className="status-line">{'\u53cd\u9988\u89e6\u53d1'}: {triggered ? '\u662f' : '\u5426'}</div>
      <div className="status-line">
        {'\u53cd\u9988\u91c7\u7eb3'}: {triggered ? (applied ? '\u5df2\u91c7\u7eb3\u5019\u9009\u65b9\u6848' : '\u4fdd\u7559\u57fa\u7ebf\u65b9\u6848') : '\u65e0\u9700\u91cd\u4f18\u5316'}
      </div>
      <div className="status-line">{'\u7cfb\u7edf\u8bf4\u660e'}: {note || '-'}</div>

      <div className="mini-title">{'\u53cd\u9988\u5224\u5b9a'}</div>
      {feedbackReasons.length > 0 ? (
        feedbackReasons.map((reason) => (
          <div key={reason.metric} className="row-line">
            {reason.label}: {reason.message}
          </div>
        ))
      ) : (
        <div className="row-line">{'\u5f53\u524d\u672a\u8fd4\u56de\u53cd\u9988\u5224\u5b9a\u660e\u7ec6'}</div>
      )}

      {triggered ? (
        <>
          <div className="mini-title">{'\u53cd\u9988\u91cd\u4f18\u5316\u590d\u6838'}</div>
          <div className="row-line">
            {'\u7efc\u5408\u7f5a\u5206(\u57fa\u7ebf / \u5019\u9009)'}: {formatScore(feedback?.baseline_score)} / {formatScore(feedback?.candidate_score)}
          </div>
          <div className="row-line">{'\u57fa\u7ebf\u6307\u6807'}: {metricSummary(feedback?.baseline_metrics)}</div>
          <div className="row-line">{'\u5019\u9009\u6307\u6807'}: {metricSummary(feedback?.candidate_metrics)}</div>
        </>
      ) : null}

      <div className="two-col">
        <div>
          <div className="mini-title">{'\u6551\u62a4\u8f66\u5206\u914d'}</div>
          {sortEntries(solution.ambulance_allocation).map(([k, v]) => (
            <div key={k} className="row-line">{k}: {v}</div>
          ))}
        </div>
        <div>
          <div className="mini-title">{'\u4f18\u5316\u5e8a\u4f4d\u65b9\u6848\uff08\u533b\u9662\uff09'}</div>
          {sortEntries(solution.bed_allocation).map(([k, v]) => (
            <div key={k} className="row-line">{k}: {v}</div>
          ))}

          <div className="mini-title">{'\u6309\u5230\u9662\u6d41\u91cf\u6298\u7b97\u5efa\u8bae'}</div>
          {sortEntries(solution.hospital_bed_allocation).length > 0 ? (
            sortEntries(solution.hospital_bed_allocation).map(([k, v]) => (
              <div key={k} className="row-line">{k}: {v}</div>
            ))
          ) : (
            <div className="row-line">{'\u6682\u65e0\u6298\u7b97\u5efa\u8bae'}</div>
          )}

          <div className="mini-title">{'\u4eff\u771f\u540e\u5e8a\u4f4d\u72b6\u6001'}</div>
          {hasRuntimeBeds ? (
            sortedHospitalBeds.map((h) => {
              const total = toInt(h?.beds_total);
              const available = toInt(h?.beds_available);
              const occupied = Math.max(0, total - available);
              const name = String(h?.name || h?.id || '\u533b\u9662');
              return (
                <div key={String(h?.id || name)} className="row-line">
                  {name}: {'\u5360\u7528'} {occupied} / {'\u53ef\u7528'} {available} / {'\u603b\u91cf'} {total}
                </div>
              );
            })
          ) : (
            <div className="row-line">{'\u6682\u65e0\u4eff\u771f\u5e8a\u4f4d\u72b6\u6001'}</div>
          )}
        </div>
      </div>
    </div>
  );
}
