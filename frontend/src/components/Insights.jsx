import { fmtTime } from '../util.js'

export default function Insights({ plan }) {
  const f = plan.freshness
  const tz = plan.request.tz_offset_min
  const fresh = f.source === 'simulated' ? 'simulated' : f.age_min <= 90 ? 'fresh' : 'stale'
  return (
    <div className="panel">
      <h2>Why this recommendation</h2>
      <p className="explain">{plan.explanation?.text}</p>
      <p className="muted small">Explanation by {plan.explanation?.source?.startsWith('bedrock') ? 'Amazon Bedrock' : 'rule-based template'}; numbers come from the optimisation engine.</p>
      <div className="fresh">
        <span className={`dot ${fresh}`} />
        <span>Data: {f.source === 'open-meteo' ? 'Open-Meteo forecast' : 'Simulated scenario'} · fetched {fmtTime(f.fetched_at, tz)}
          {' '}({f.age_min} min ago) · lead time {f.lead_hours} h</span>
      </div>
      <p className="muted small">{f.aq_resolution_note}</p>
      <div className="aws-trace">
        <span>⚙ {plan.runtime?.platform === 'AWS Lambda' ? `AWS Lambda ${plan.runtime.function ?? ''} (${plan.runtime.region})` : plan.runtime ? 'Local dev server' : 'Bundled sample'}</span>
        {f.cache?.cache_enabled && <span>DynamoDB cache: {f.cache.from_cache}/{f.cache.cells} forecast cells hit, {f.cache.fetched} fetched</span>}
        {plan.compute_ms != null && <span>{plan.grid.length} trips simulated in {plan.compute_ms} ms</span>}
        {plan.runtime?.request_id && <span className="mono">req {plan.runtime.request_id.slice(0, 8)}</span>}
      </div>
      {plan.warnings.map((w) => <p key={w} className="warning">⚠ {w}</p>)}
      <h3>Best trade-offs</h3>
      <table className="pareto">
        <thead><tr><th>Leave</th><th>Route</th><th>Risk</th><th>Minutes</th></tr></thead>
        <tbody>{plan.pareto.slice(0, 5).map((p) => (
          <tr key={p.route_id + p.depart}><td>{fmtTime(p.depart, tz)}</td><td>{plan.routes.find((r) => r.id === p.route_id)?.name}</td>
            <td>{Math.round(p.risk)}</td><td>{Math.round(p.travel_min)}</td></tr>))}
        </tbody>
      </table>
    </div>
  )
}
