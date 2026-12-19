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
