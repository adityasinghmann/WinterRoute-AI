import { useState } from 'react'
import { saveCommute, hasApi } from '../api.js'

export default function AlertSignup({ form }) {
  const [email, setEmail] = useState('')
  const [msg, setMsg] = useState('')
  if (!hasApi) return null
  const submit = async (e) => {
    e.preventDefault()
    setMsg('Saving…')
    try {
      const r = await saveCommute({
        email, origin: form.origin, destination: form.destination, deadline_local: form.deadline,
        earliest_local: form.earliest, usual_local: form.usual, profile: form.profile, tolerance: form.tolerance, language: form.language, tz_offset_min: 330,
      })
      setMsg(r.message)
    } catch (err) { setMsg('Could not save: ' + err.message) }
  }
  return (
    <form className="panel" onSubmit={submit}>
      <h2>Morning alerts</h2>
      <p className="muted small">We re-plan this commute at 8:30 PM and every 30 minutes from 4:30 to 8:00 AM, and email you (Amazon SNS) if the best departure moves or conditions get worse.</p>
      <div className="search">
        <input type="email" required placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
        <button className="primary">Alert me</button>
      </div>
      {msg && <p className="small">{msg}</p>}
    </form>
  )
}
