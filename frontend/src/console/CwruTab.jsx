import { useEffect, useState } from 'react'

// Independent validation (docs/eval/cwru_3200.md): CWRU bearing data, 3.2 kHz profile. The strong number is the ranking
// (ROC-AUC); the fixed alarm threshold is NOT claimed, and that limitation is shown right next to it.
const REFERENCE_AUC = 0.78   // Kolok et al. 2025, quoted from the paper, not re-run

const Bar = ({ label, value, note, kind }) => (
  <div className="cw-row">
    <div className="cw-lab"><b>{label}</b>{note && <small>{note}</small>}</div>
    <div className="cw-track" role="img" aria-label={`${label}: ROC-AUC ${value.toFixed(3)}`}>
      <i className={`cw-fill ${kind}`} style={{ width: `${Math.max(0, (value - 0.5) / 0.5) * 100}%` }} />
    </div>
    <span className="cw-val">{value.toFixed(3)}</span>
  </div>
)

export default function CwruTab() {
  const [d, setD] = useState(null)
  const [err, setErr] = useState(null)
  useEffect(() => {
    const ctl = new AbortController()
    fetch('/eval/cwru_3200.json', { signal: ctl.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${r.status}`))))
      .then(setD)
      .catch((e) => { if (e.name !== 'AbortError') setErr(e.message) })
    return () => ctl.abort()
  }, [])

  if (err) return <p className="cw-msg">The benchmark results could not be loaded ({err}).</p>
  if (!d) return <p className="cw-msg">Loading benchmark…</p>

  const seeds = d.engine ?? []
  const mean = seeds.reduce((a, s) => a + s.auc, 0) / (seeds.length || 1)
  const fa = seeds.map((s) => s.false_alarm_rate_healthy)
  const farLo = fa.length ? Math.min(...fa) : null
  const farHi = fa.length ? Math.max(...fa) : null
  const pct = (x) => Math.round(x * 100)
  const base = d.baseline_rms_3sigma

  return (
    <div className="cw">
      <h2 className="cw-h">Independent check on public bearing data</h2>
      <p className="cw-sub">CWRU, {d.profile_hz / 1000} kHz, {d.test_fault_windows} faulty and {d.test_healthy_windows} healthy test windows. ROC-AUC: 1.0 is perfect, 0.5 is a coin flip.</p>
      <Bar label="Twin engine" note={`mean of ${seeds.length} seeds`} value={mean} kind="is-eng" />
      <Bar label="Published reference" note="quoted, not re-run" value={REFERENCE_AUC} kind="is-ref" />
      <Bar label="RMS threshold baseline" value={base.auc} kind="is-base" />
      <p className="cw-limit">
        <b>Limit:</b> this is a ranking score, not an alarm. With a fixed alarm threshold the engine flags {farLo == null ? 'many' : farLo === farHi ? `${pct(farLo)}% of` : `${pct(farLo)} to ${pct(farHi)}% of`} the {d.test_healthy_windows} healthy 3 hp windows (one recording, depending on the seed),
        because CWRU has no speed variation for the twin to normalise and the healthy edge was set on 2 hp data.
        Threshold calibration happens per machine on the live path, which this benchmark does not exercise.
      </p>
    </div>
  )
}
