function curveSummary(curves = {}) {
  return Object.entries(curves).map(([algo, points]) => {
    const list = Array.isArray(points) ? points : [];
    if (list.length === 0) {
      return `${algo.toUpperCase()}: \u6682\u65e0\u6536\u655b\u66f2\u7ebf`;
    }
    const last = list[list.length - 1];
    return `${algo.toUpperCase()}: \u8fed\u4ee3 ${Number(last.iteration).toFixed(0)} / \u6700\u4f18\u9002\u5e94\u5ea6 ${Number(last.best_fitness).toFixed(4)}`;
  });
}

export default function ComparisonBoard({ data, loading, onRun }) {
  return (
    <div className="card">
      <div className="card-title">{'\u7b97\u6cd5\u5bf9\u6bd4\u5b9e\u9a8c\uff08MOPSO / MOGA / WOA\uff09'}</div>
      <div className="row-line">{'\u5bf9\u6bd4\u53e3\u5f84: \u540c\u4e00\u9884\u6d4b\u9700\u6c42 + \u540c\u4e00\u521d\u59cb\u72b6\u6001'}</div>
      <button onClick={onRun} disabled={loading}>{loading ? '\u5b9e\u9a8c\u8fd0\u884c\u4e2d...' : '\u8fd0\u884c\u5bf9\u6bd4\u5b9e\u9a8c'}</button>

      {!data ? (
        <div className="row-line" style={{ marginTop: 8 }}>{'\u6682\u65e0\u5b9e\u9a8c\u7ed3\u679c'}</div>
      ) : (
        <>
          <div className="row-line" style={{ marginTop: 8 }}>
            run_id: {data.run_id} | {'\u9884\u6d4b\u6a21\u578b'}: {String(data.model).toUpperCase()}
          </div>
          <div className="table-wrap">
            <table className="result-table">
              <thead>
                <tr>
                  <th>{'\u7b97\u6cd5'}</th>
                  <th>{'\u5e73\u5747\u54cd\u5e94(min)'}</th>
                  <th>{'\u6700\u5927\u54cd\u5e94(min)'}</th>
                  <th>{'\u5229\u7528\u7387'}</th>
                  <th>{'\u516c\u5e73\u6027'}</th>
                  <th>{'\u6536\u655b\u901f\u5ea6(\u8fed\u4ee3)'}</th>
                  <th>{'\u8d85\u4f53\u79ef'}</th>
                  <th>{'\u4f18\u5316\u8017\u65f6(ms)'}</th>
                </tr>
              </thead>
              <tbody>
                {data.metrics.map((m) => (
                  <tr key={m.algorithm}>
                    <td>{String(m.algorithm).toUpperCase()}</td>
                    <td>{Number(m.avg_response_min).toFixed(2)}</td>
                    <td>{Number(m.max_response_min).toFixed(2)}</td>
                    <td>{Number(m.utilization_ratio).toFixed(3)}</td>
                    <td>{Number(m.fairness_index).toFixed(3)}</td>
                    <td>{Number(m.convergence_speed_iter).toFixed(0)}</td>
                    <td>{Number(m.hypervolume).toFixed(4)}</td>
                    <td>{Number(m.optimize_time_ms).toFixed(1)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="mini-title">{'\u6536\u655b\u66f2\u7ebf\u6458\u8981'}</div>
          {curveSummary(data.convergence_curves || {}).map((line) => (
            <div key={line} className="row-line">{line}</div>
          ))}
          <div className="mini-title">{'\u7ed3\u679c\u6587\u4ef6'}</div>
          <div className="row-line">CSV: {data.output_csv || '-'}</div>
          <div className="row-line">Convergence CSV: {data.output_curve_csv || '-'}</div>
          <div className="row-line">Hypervolume CSV: {data.output_hv_curve_csv || '-'}</div>
        </>
      )}
    </div>
  );
}
