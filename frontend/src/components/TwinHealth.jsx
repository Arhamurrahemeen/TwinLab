import { useState } from 'react'
import { getEngine, getTwin, trainEngine } from '../api'
import { usePoll } from '../hooks/usePoll'

// "Twin and health" (FYDP O3 + O4): the twin's expected behaviour vs what the sensors say, and the engine's health index.
// Separate from the threshold verdict above it: this never raises an alert, it only explains and anticipates.
const BANDS = [
  { min: 0.8, word: 'HEALTHY', icon: '✓', cls: 'th-ok' },
  { min: 0.5, word: 'WATCH', icon: '!', cls: 'th-watch' },
  { min: 0, word: 'DEGRADED', icon: '✕', cls: 'th-bad' },
]
const band = (hi) => BANDS.find((b) => hi >= b.min)
const SOURCE = { real: 'REAL SENSOR', simulated: 'SIMULATED' }

const sigma = (z) => (z == null ? '–' : `${z >= 0 ? '+' : '−'}${Math.abs(z).toFixed(1)}σ`)
const ttfText = (e) => {
  if (!e.p_point) return 'No degradation detected.'
  if (e.ttf_h == null) return `P-point reached. ${e.ttf_reason ?? ''}`
  if (e.ttf_h === 0) return 'P-point reached. Already at the failure level.'
  const h = e.ttf_h
  return `P-point reached. Estimated time to failure level: about ${h >= 1 ? `${h.toFixed(1)} h` : `${Math.max(1, Math.round(h * 60))} min`} (trend extrapolation).`
}

// Any machine that publishes vibration can have a health index. With rpm or load current it also gets a speed twin;
// without them it runs as a fixed-speed machine and the "twin" is its healthy baseline.
export default function TwinHealth({ deviceId, sensors = [] }) {
  const capable = sensors.includes('vibration')
  return capable ? <TwinHealthPanel deviceId={deviceId} /> : null
}

function TwinHealthPanel({ deviceId }) {
  const { data: engine, reload } = usePoll((s) => getEngine(deviceId, s), 3000, [deviceId])
  const { data: twin } = usePoll((s) => getTwin(deviceId, s), 3000, [deviceId])
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState(null)

  const train = async () => {
    setBusy(true); setNote(null)
    try {
      const r = await trainEngine(deviceId, 30)
      setNote(r.state === 'trained' ? `Trained on ${r.n_rows} healthy windows.` : `Not trained: ${r.reason ?? 'not enough data'}`)
      reload()
    } catch (e) { setNote(`Training failed: ${e.message}`) } finally { setBusy(false) }
  }

  if (!engine) return null
  const state = engine.state
  return (
    <section className="th" aria-label="Twin and health">
      <h2><span>Twin and health</span><span className="tag">{SOURCE[engine.source] ?? ''}</span></h2>

      {state === 'untrained' && <p className="p">No twin yet. Run the machine healthy through its normal speed/load range, then train on the last 30 minutes.</p>}
      {state === 'no_signal' && <p className="p">No signal. The twin can't judge without live data.</p>}
      {state === 'idle' && <p className="p">The machine is idle. The twin compares a running machine against its learned behaviour.</p>}

      {state === 'ok' && <Ok e={engine} twin={twin} />}

      <div className="th__act">
        <button className="btn-s" onClick={train} disabled={busy}>{busy ? 'Training…' : 'Train on last 30 min (machine must be healthy)'}</button>
        {note && <span className="p" role="status">{note}</span>}
      </div>
    </section>
  )
}

function Ok({ e, twin }) {
  const b = band(e.hi)
  const vib = twin?.state === 'ok' ? twin : null
  return (
    <>
      <div className={`th__hi ${b.cls}`} aria-live="polite">
        <span className="th__icon" aria-hidden="true">{b.icon}</span>
        <b>{e.hi.toFixed(2)}</b>
        <span>{b.word}</span>
        <small>health index, 0 to 1</small>
      </div>
      <p className="p">{ttfText(e)}</p>
      {vib && (
        <>
          <table className="sens">
            <thead><tr><th>Twin says</th><th>Expected</th><th>Measured</th><th>Off by</th></tr></thead>
            <tbody>
              <tr><td>Vibration (RMS)</td><td>{vib.expected.rms.toFixed(3)} g</td><td>{vib.measured.rms.toFixed(3)} g</td><td>{sigma(vib.z_rms)}</td></tr>
              {vib.expected.temp != null && vib.measured.temp != null && (
                <tr><td>Temperature</td><td>{vib.expected.temp.toFixed(1)} °C</td><td>{vib.measured.temp.toFixed(1)} °C</td><td>{sigma(vib.z_temp)}</td></tr>
              )}
            </tbody>
          </table>
          <p className="p th__note">{vib.u_name === 'fixed'
                ? 'Expected is the healthy level at the speed this machine was trained at (no speed signal, so this is a baseline, not a speed model).'
                : `Expected is what this machine does when healthy at ${vib.u_name === 'rpm' ? `${Math.round(vib.u)} rpm` : `${vib.u.toFixed(1)} A load`}.`} "σ" = healthy scatter.</p>
          <ExpectedChart history={vib.history} />
        </>
      )}
    </>
  )
}

function ExpectedChart({ history }) {
  if (!history || history.length < 2) return null
  const W = 520, H = 120, L = 8, R = 512, T = 10, B = 110
  const vals = history.flatMap((p) => [p.rms, p.exp_rms])
  const lo = Math.min(...vals), hi = Math.max(...vals)
  const X = (i) => L + (i / (history.length - 1)) * (R - L)
  const Y = (v) => B - ((v - lo) / (hi - lo || 1)) * (B - T)
  const line = (key) => history.map((p, i) => `${X(i).toFixed(1)},${Y(p[key]).toFixed(1)}`).join(' ')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Vibration RMS: measured against the twin's expected value">
      <polyline points={line('exp_rms')} fill="none" stroke="#7A8591" strokeWidth="2" strokeDasharray="5 4" />
      <polyline points={line('rms')} fill="none" stroke="#1B2F5E" strokeWidth="2.5" />
      <text x={R} y={T + 2} textAnchor="end" fontSize="11" fill="#55627A">dashed = expected · solid = measured</text>
    </svg>
  )
}
