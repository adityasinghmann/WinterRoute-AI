import { fmtTime, fmtVis, riskColor, HAZARD } from '../util.js'

function Card({ title, opt, routes, tz, tag }) {
  const minVis = Math.min(...opt.segments.map((s) => s.visibility_m))
  const route = routes.find((r) => r.id === opt.route_id)
  return (
    <div className={`card ${tag}`}>
      <div className="card-head">
        <h3>{fmtTime(opt.depart, tz)} departure</h3>
        <span className="badge" style={{ background: riskColor(opt.risk) }}>{title}</span>
      </div>
      <p className="muted">{route?.name} · arrive {fmtTime(opt.arrive, tz)}</p>
      <dl>
        <div><dt>Lowest visibility</dt><dd>{fmtVis(minVis)}</dd></div>
        <div><dt>Risk score</dt><dd>{Math.round(opt.risk)}<small>/100</small></dd></div>
        <div><dt>Travel time</dt><dd>{Math.round(opt.travel_min)}<small> min</small></dd></div>
      </dl>
      <div className="band" title="Forecast uncertainty range">
        <div className="band-fill" style={{ left: `${opt.risk_low}%`, width: `${Math.max(1, opt.risk_high - opt.risk_low)}%` }} />
        <div className="band-dot" style={{ left: `${opt.risk}%`, background: riskColor(opt.risk) }} />
      </div>
      <small className="muted">Uncertainty {Math.round(opt.risk_low)}–{Math.round(opt.risk_high)} ·
        {opt.main_hazards.length ? ' ' + opt.main_hazards.map((h) => HAZARD[h]).join(', ') : ' no major hazard'}
        {opt.fog_delay_min > 1 ? ` · +${Math.round(opt.fog_delay_min)} min fog slowdown` : ''}</small>
    </div>
  )
}

export default function CompareCards({ plan }) {
  const tz = plan.request.tz_offset_min
  const same = plan.baseline.depart === plan.recommended.depart && plan.baseline.route_id === plan.recommended.route_id
  return (
    <div className="cards">
      {!same && <Card title={`${plan.baseline.risk_level} risk`} opt={plan.baseline} routes={plan.routes} tz={tz} tag="baseline" />}
      <Card title="Recommended" opt={plan.recommended} routes={plan.routes} tz={tz} tag="recommended" />
    </div>
  )
}
