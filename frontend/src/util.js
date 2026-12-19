export const fmtTime = (ts, tzMin = 330) => {
  const d = new Date((ts + tzMin * 60) * 1000)
  return d.toISOString().slice(11, 16)
}
// low (blue-green) -> severe (red); colour-blind-safe-ish sequential ramp
const STOPS = [[0, [46, 160, 120]], [30, [190, 200, 60]], [55, [240, 160, 40]], [75, [225, 80, 50]], [100, [150, 20, 60]]]
export function riskColor(r) {
  r = Math.max(0, Math.min(100, r))
  for (let i = 1; i < STOPS.length; i++) {
    const [b, cb] = STOPS[i], [a, ca] = STOPS[i - 1]
    if (r <= b) {
      const f = (r - a) / (b - a)
      const c = ca.map((v, j) => Math.round(v + (cb[j] - v) * f))
      return `rgb(${c.join(',')})`
    }
  }
  return 'rgb(150,20,60)'
}
export const HAZARD = { visibility: 'Fog', ice: 'Ice / frost', air: 'Air quality', cold: 'Wind chill', rain: 'Rain' }
export const fmtVis = (m) => (m >= 1000 ? `${(m / 1000).toFixed(1)} km` : `${Math.round(m)} m`)
