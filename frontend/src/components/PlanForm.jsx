import PlaceInput from './PlaceInput.jsx'

export default function PlanForm({ form, setForm, onSubmit, loading }) {
  const set = (k) => (v) => setForm({ ...form, [k]: v?.target ? v.target.value : v })
  return (
    <form className="panel form" onSubmit={(e) => { e.preventDefault(); onSubmit() }}>
      <PlaceInput label="From" value={form.origin} onChange={set('origin')} />
      <PlaceInput label="To" value={form.destination} onChange={set('destination')} />
      <div className="row">
        <label className="field"><span>Date</span><input type="date" value={form.date} onChange={set('date')} /></label>
        <label className="field"><span>Must arrive by</span><input type="time" value={form.deadline} onChange={set('deadline')} /></label>
      </div>
      <div className="row">
        <label className="field"><span>Earliest I can leave</span><input type="time" value={form.earliest} onChange={set('earliest')} /></label>
        <label className="field"><span>I usually leave at</span><input type="time" value={form.usual} onChange={set('usual')} /></label>
      </div>
      <div className="row">
        <label className="field"><span>Vehicle</span>
          <select value={form.profile} onChange={set('profile')}>
            <option value="car">Car</option><option value="two_wheeler">Two-wheeler / bike</option><option value="bus">Bus</option>
          </select>
        </label>
        <label className="field"><span>Risk preference</span>
          <select value={form.tolerance} onChange={set('tolerance')}>
            <option value="cautious">Cautious</option><option value="balanced">Balanced</option><option value="fast">Fastest</option>
          </select>
        </label>
      </div>
      <label className="field"><span>Explanation language</span>
        <select value={form.language} onChange={set('language')}>
          <option value="en">English</option><option value="hi">हिन्दी (Hindi, via Bedrock)</option>
        </select>
      </label>
      <label className="field"><span>Weather data</span>
        <select value={form.mode} onChange={set('mode')}>
          <option value="live">Live forecast (Open-Meteo)</option>
          <option value="simulated">Simulated foggy morning (demo)</option>
        </select>
      </label>
      <button className="primary" disabled={loading}>{loading ? 'Optimising…' : 'Plan my commute'}</button>
    </form>
  )
}
