// Map uses plain Leaflet (BSD-2-Clause) through a small React wrapper.
import { useEffect, useMemo, useRef, useState } from 'react'
import L from 'leaflet'
import { fmtTime, fmtVis, riskColor } from '../util.js'

// fog opacity: 0 at >=2 km visibility, 0.75 at <=50 m
const fogOpacity = (v) => (v == null ? 0 : Math.max(0, Math.min(0.75,
  (Math.log(2000) - Math.log(Math.max(v, 50))) / (Math.log(2000) - Math.log(50)) * 0.75)))

export default function RouteMap({ plan, selected, onSelect }) {
  const tz = plan.request.tz_offset_min
  const el = useRef(null)
  const map = useRef(null)
  const layers = useRef(null)
  const [playing, setPlaying] = useState(false)
  const byKey = useMemo(() => Object.fromEntries(plan.grid.map((o) => [`${o.route_id}@${o.depart}`, o])), [plan])
  const deps = plan.departures
  const idx = Math.max(0, deps.indexOf(selected.depart))

  // fog layer hour nearest to the selected departure
  const fl = plan.fog_layer
  let hi = 0
  fl.times.forEach((t, i) => { if (Math.abs(t - selected.depart) < Math.abs(fl.times[hi] - selected.depart)) hi = i })

  useEffect(() => {
    map.current = L.map(el.current, { zoomControl: true })
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18, attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    }).addTo(map.current)
    layers.current = L.layerGroup().addTo(map.current)
    return () => map.current.remove()
  }, [])

  useEffect(() => {
    const pts = plan.routes.flatMap((r) => r.segments.flat())
    if (pts.length) map.current.fitBounds(pts, { padding: [30, 30] })
  }, [plan])

  useEffect(() => {
    const g = layers.current
    g.clearLayers()
    fl.cells.forEach((c) => {
      const v = c.visibility[hi]
      L.circle([c.lat, c.lon], { radius: 5500, stroke: false, fillColor: '#c9d3df', fillOpacity: fogOpacity(v) })
        .bindTooltip(`${fmtTime(fl.times[hi], tz)} forecast · visibility ${fmtVis(v ?? 0)}${c.aqi[hi] != null ? ` · AQI ${Math.round(c.aqi[hi])}` : ''}`)
        .addTo(g)
    })
    const ordered = [...plan.routes].sort((a) => (a.id === selected.route_id ? 1 : -1)) // active on top
    ordered.forEach((r) => {
      const opt = byKey[`${r.id}@${selected.depart}`]
      const active = r.id === selected.route_id
      r.segments.forEach((path, i) => {
        L.polyline(path, { color: riskColor(opt.segments[i]), weight: active ? 8 : 4, opacity: active ? 0.95 : 0.45 })
          .bindTooltip(`${r.name} · segment risk ${opt.segments[i]}`, { sticky: true })
          .on('click', () => onSelect((s) => ({ ...s, route_id: r.id })))
          .addTo(g)
      })
    })
    const segs = plan.routes[0].segments
    L.circleMarker(segs[0][0], { radius: 7, color: '#fff', fillColor: '#2563eb', fillOpacity: 1 }).bindTooltip('Start').addTo(g)
    L.circleMarker(segs[segs.length - 1][2], { radius: 7, color: '#fff', fillColor: '#111827', fillOpacity: 1 }).bindTooltip('Destination').addTo(g)
  }, [plan, selected, hi, byKey, fl, tz, onSelect])

  useEffect(() => {
    if (!playing) return
    const id = setInterval(() => onSelect((s) => ({ ...s, depart: deps[(deps.indexOf(s.depart) + 1) % deps.length] })), 700)
    return () => clearInterval(id)
  }, [playing, deps, onSelect])

  const current = byKey[`${selected.route_id}@${selected.depart}`]
  return (
    <div className="panel map-panel">
      <div className="map-head">
        <h2>Fog risk along your route</h2>
        <div className="player">
          <button onClick={() => setPlaying(!playing)}>{playing ? '❚❚ Pause' : '▶ Animate departures'}</button>
          <input type="range" min={0} max={deps.length - 1} value={idx} aria-label="Departure time"
            onChange={(e) => { setPlaying(false); onSelect({ ...selected, depart: deps[+e.target.value] }) }} />
          <strong>Leave {fmtTime(selected.depart, tz)}</strong>
          {current && <span className="muted"> · risk {Math.round(current.risk)} · {Math.round(current.travel_min)} min</span>}
        </div>
      </div>
      <div ref={el} className="map" />
      <p className="muted small">Grey haze is forecast fog at {fmtTime(fl.times[hi], tz)}. Route colours show the risk you would meet on each stretch when you reach it.</p>
    </div>
  )
}
