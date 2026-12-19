import { fmtTime, riskColor } from '../util.js'

export default function Heatmap({ plan, selected, onSelect }) {
  const tz = plan.request.tz_offset_min
  const byKey = Object.fromEntries(plan.grid.map((o) => [`${o.route_id}@${o.depart}`, o]))
  const rec = plan.recommended
  return (
    <div className="panel">
      <h2>Departure × route risk</h2>
      <p className="muted">Each cell simulates the whole trip leaving at that time. Hatched cells miss your deadline.</p>
      <div className="heatmap" style={{ gridTemplateColumns: `140px repeat(${plan.departures.length}, minmax(26px, 1fr))` }}>
        <div />
        {plan.departures.map((d, i) => <div key={d} className="hm-time">{i % 2 === 0 ? fmtTime(d, tz) : ''}</div>)}
        {plan.routes.map((r) => [
          <div key={r.id} className="hm-route" title={r.name}><b>{Math.round(r.distance_km)} km</b> · {r.name}</div>,
          ...plan.departures.map((d) => {
            const o = byKey[`${r.id}@${d}`]
            const isSel = selected.route_id === r.id && selected.depart === d
            const isRec = rec.route_id === r.id && rec.depart === d
            return (
              <button key={r.id + d} aria-label={`Leave ${fmtTime(d, tz)} via ${r.name}, risk ${Math.round(o.risk)}${o.feasible ? '' : ', misses deadline'}`} className={`hm-cell ${o.feasible ? '' : 'late'} ${isSel ? 'sel' : ''} ${isRec ? 'rec' : ''}`}
                style={{ background: riskColor(o.risk) }} onClick={() => onSelect({ route_id: r.id, depart: d })}
                title={`${fmtTime(d, tz)} via ${r.name}: risk ${Math.round(o.risk)}, ${Math.round(o.travel_min)} min, arrive ${fmtTime(o.arrive, tz)}`}>
                {isRec ? '★' : ''}
              </button>
            )
          }),
        ])}
      </div>
    </div>
  )
}
