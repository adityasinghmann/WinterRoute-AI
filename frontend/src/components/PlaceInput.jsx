import { useState } from 'react'
import { PLACES } from '../places.js'
import { geocode, hasApi } from '../api.js'

export default function PlaceInput({ label, value, onChange }) {
  const [q, setQ] = useState('')
  const [results, setResults] = useState([])
  const [err, setErr] = useState('')
  const options = [...PLACES, ...results.filter((r) => !PLACES.some((p) => p.name === r.name))]
  const search = async () => {
    setErr('')
    try { setResults((await geocode(q)).map((r) => ({ ...r, name: `${r.name}${r.admin1 ? ', ' + r.admin1 : ''}` }))) }
    catch (e) { setErr('Search failed: ' + e.message) }
  }
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value.name} onChange={(e) => onChange(options.find((p) => p.name === e.target.value))}>
        {options.map((p) => <option key={p.name} value={p.name}>{p.name}</option>)}
      </select>
      {hasApi && (
        <div className="search">
          <input placeholder="Search a place" value={q} onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), search())} />
          <button type="button" onClick={search} disabled={!q}>Find</button>
        </div>
      )}
      {err && <small className="error">{err}</small>}
    </label>
  )
}
