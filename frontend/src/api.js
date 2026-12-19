const API = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')
export const hasApi = Boolean(API)

async function call(path, opts = {}) {
  const res = await fetch(API + path, { headers: { 'content-type': 'application/json' }, ...opts })
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.error || `HTTP ${res.status}`)
  return body
}

export const planTrip = (req) => call('/plan', { method: 'POST', body: JSON.stringify(req) })
export const geocode = (q) => call('/geocode?q=' + encodeURIComponent(q)).then((b) => b.results)
export const saveCommute = (c) => call('/commutes', { method: 'POST', body: JSON.stringify(c) })
