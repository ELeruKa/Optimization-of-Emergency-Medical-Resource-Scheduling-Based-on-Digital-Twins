export default function EventConsole({ logs }) {
  return (
    <div className="card">
      <div className="card-title">事件与系统日志</div>
      <div className="log-box">
        {logs.length === 0 ? (
          <div className="log-line">等待系统事件...</div>
        ) : (
          logs.map((line, i) => (
            <div className="log-line" key={`${i}-${line}`}>{line}</div>
          ))
        )}
      </div>
    </div>
  );
}
