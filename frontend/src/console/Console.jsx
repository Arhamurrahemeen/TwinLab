import { useEffect, useRef, useState } from 'react'
import { useConsoleData } from './useConsoleData'
import { setFault } from '../api'
import { mountConsoleStage } from './ConsoleStage'
import { modelKeyFor, PART_FOR, SENSOR_LABEL, bandOf, fmtSigma } from './consoleModel'
import TrendChart from './TrendChart'
import CwruTab from './CwruTab'
import './console.css'

// Status as word + icon + pattern (never colour alone). Keys follow the backend verdict: ok | check | danger | no_signal.
const ST = { danger: ['DANGER', 'danger'], check: ['CHECK', 'check'], ok: ['OK', 'ok'], no_signal: ['NO SIGNAL', 'nosig'] }
const ICON = {
  danger: <><circle cx="12" cy="12" r="9" /><path d="M12 7v6" /><circle cx="12" cy="16.6" r=".7" fill="currentColor" /></>,
  check: <><path d="M12 3.5 21.5 20h-19z" /><path d="M12 10v4.5" /><circle cx="12" cy="17.3" r=".7" fill="currentColor" /></>,
  ok: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  nosig: <><circle cx="12" cy="12" r="8" strokeDasharray="3 3" /><path d="M8 12h8" /></>,
}
const Chip = ({ status, big }) => {
  const [word, k] = ST[status] ?? ST.no_signal
  return (
    <span className={`cchip cchip--${k} ${big ? "cchip--lg" : ""}`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">{ICON[k]}</svg>
      {k === 'check' ? <span className="w">{word}</span> : <span>{word}</span>}
    </span>
  )
}

const HEALTH = [{ min: 0.8, word: 'HEALTHY', cls: 'ok' }, { min: 0.5, word: 'WATCH', cls: 'check' }, { min: 0, word: 'DEGRADED', cls: 'danger' }]   // same cut-offs as TwinHealth.jsx
const healthBand = (hi) => HEALTH.find((b) => hi >= b.min)
const fmt = (v, unit) => (v == null ? '—' : `${unit === 'g' ? Number(v).toFixed(3) : Number(v).toFixed(1)}`)

// One tile per console sensor; expected + sigma exist only for the two the twin predicts.
function tileFor(s, twin) {
  const ok = twin?.state === 'ok'
  if (s.sensor === 'vibration') return { exp: ok ? twin.expected.rms : null, z: ok ? twin.z_rms : null }
  if (s.sensor === 'temperature') return { exp: ok ? twin.expected.temp : null, z: ok ? twin.z_temp : null }
  return { exp: null, z: null }
}

export default function Console({ id }) {
  const { health, twin, engine, error, training, train } = useConsoleData(id)
  const [theme, setTheme] = useState(() => (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'))
  const [sel, setSel] = useState(null)
  const [tab, setTab] = useState('live')
  const [stageMsg, setStageMsg] = useState(null)
  const [note, setNote] = useState(null)
  const [fault, setFaultState] = useState({ busy: false, on: null, err: null })
  const stageEl = useRef(null), pinsEl = useRef(null), stage = useRef(null)
  const marks = useRef({ id, flaggedAt: null, alertAt: null })
  if (marks.current.id !== id) marks.current = { id, flaggedAt: null, alertAt: null }

  const h = health?.health
  const modelKey = modelKeyFor(health?.asset_type)
  const sensors = (h?.sensors ?? []).filter((s) => SENSOR_LABEL[s.sensor])
  const selected = sel && sensors.some((s) => s.sensor === sel) ? sel : sensors.find((s) => s.sensor === 'vibration')?.sensor ?? sensors[0]?.sensor ?? null
  const real = health?.source === 'hardware'
  const hasVib = sensors.some((s) => s.sensor === 'vibration')   // the twin and the fault injectors work on vibration
  const status = h?.status ?? 'no_signal'

  // when the twin flagged vs when the threshold verdict left OK (cleared when the machine is back to normal)
  const m = marks.current
  if (engine?.p_point && m.flaggedAt == null) m.flaggedAt = engine.p_since != null ? engine.p_since * 1000 : Date.now()   // p_since is epoch seconds
  // The twin judges vibration, so compare against the vibration sensor's own alert (backend since_ms), not the machine's
  // overall verdict (a machine can be DANGER from temperature for unrelated reasons).
  const vib = (h?.sensors ?? []).find((s) => s.sensor === 'vibration')
  if (vib && vib.status !== 'ok' && vib.since_ms) m.alertAt = vib.since_ms
  if (!engine?.p_point) m.flaggedAt = null
  if (!vib || vib.status === 'ok') m.alertAt = null

  // 3D stage: one per model, disposed on change and on leaving the screen
  useEffect(() => {
    if (tab !== 'live' || !modelKey || !stageEl.current) return undefined
    setStageMsg(null)
    stage.current = mountConsoleStage(stageEl.current, {
      modelKey, theme, pinsEl: pinsEl.current,
      onPick: (s) => s && setSel(s),
      onStatus: (st, msg) => setStageMsg(st === 'error' ? msg : null),
    })
    return () => { stage.current?.dispose(); stage.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [modelKey, tab])
  useEffect(() => { stage.current?.setTheme(theme) }, [theme])

  useEffect(() => {
    if (!stage.current) return
    const tint = {}, pins = {}
    for (const s of sensors) {
      const { z } = tileFor(s, twin)
      const band = status === 'no_signal' ? 'none' : bandOf(z)
      const part = PART_FOR[modelKey]?.[s.sensor]
      if (part && (band === 'check' || band === 'danger') && tint[part] !== 'danger') tint[part] = band
      pins[s.sensor] = { label: status === 'no_signal' ? '—' : `${fmt(s.value, s.unit)} ${s.unit}`, band }
    }
    stage.current.set({ running: !!h?.running && status !== 'no_signal', tint, selected: PART_FOR[modelKey]?.[selected] ?? null, pins })
  })

  const FAULTS = [['imbalance', 'Imbalance'], ['looseness', 'Looseness'], ['bearing_wear', 'Bearing wear']]
  const runFault = async (name, on) => {
    setFaultState({ busy: true, on: fault.on, err: null })
    try {
      if (name === 'reset') for (const [k] of FAULTS) await setFault(id, k, false)
      else await setFault(id, name, on)
      setFaultState({ busy: false, on: name === 'reset' || !on ? null : name, err: null })
    } catch (e) { setFaultState({ busy: false, on: fault.on, err: `Fault change failed: ${e.message}` }) }
  }
  const doTrain = async () => { setNote(null); setNote(await train()) }
  const hb = engine?.state === 'ok' ? healthBand(engine.hi) : null
  const filled = engine?.state === 'ok' ? Math.round(engine.hi * 20) : 0
  const lead = m.flaggedAt != null && m.alertAt != null && m.flaggedAt <= m.alertAt ? Math.round((m.alertAt - m.flaggedAt) / 1000) : null
  const limit = sensors.find((s) => s.sensor === selected)?.max ?? null

  return (
    <main className="console" data-theme={theme}>
      <div className="c-scene">
        <div className="c-stage" ref={stageEl} aria-label={`3D twin of ${health?.name ?? id}`} />
        <div className="c-pins" ref={pinsEl} />
        {!health && !error && <p className="c-msg">Loading machine…</p>}
        {tab === 'live' && health && !modelKey && <p className="c-msg">No 3D model for this machine type. The readings still work.</p>}
        {stageMsg && <p className="c-msg">{stageMsg}</p>}
      </div>

      <header className="c-bar">
        <a className="c-back" href="#/">← Fleet</a>
        <span className="c-brand">Twin<b>Lab</b></span>
        <span className="c-sep" />
        <span className="c-title"><b>{health?.name ?? id}</b><span>{health?.asset_type?.replace(/_/g, ' ')}</span></span>
        <span className={`c-tag ${real ? 'real' : ''}`}>{real ? 'REAL SENSOR' : 'SIMULATED'}</span>
        {h && <Chip status={status} big />}
        {error && <span className="c-warn" role="status">Connection lost, retrying…</span>}
        <span className="c-grow" />
        <div className="c-seg" role="group" aria-label="View">
          <button aria-pressed={tab === 'live'} onClick={() => setTab('live')}>Live</button>
          <button aria-pressed={tab === 'cwru'} onClick={() => setTab('cwru')}>CWRU benchmark</button>
        </div>
        <div className="c-seg" role="group" aria-label="Theme">
          <button aria-pressed={theme === 'dark'} onClick={() => setTheme('dark')}>Dark</button>
          <button aria-pressed={theme === 'light'} onClick={() => setTheme('light')}>Light</button>
        </div>
      </header>

      {tab === 'cwru' ? <section className="c-cwru" aria-label="CWRU benchmark"><CwruTab /></section> : (
        <>
      <section className="c-panel c-left" aria-label="Sensors">
        <h2 className="c-ph">Sensors</h2>
        <div className="c-tiles">
          {sensors.map((s) => {
            const t = tileFor(s, twin), b = status === 'no_signal' ? 'none' : bandOf(t.z)
            return (
              <button key={s.sensor} className={`c-tile ${s.sensor === selected ? 'is-sel' : ''} b-${b}`} aria-pressed={s.sensor === selected} onClick={() => setSel(s.sensor)}>
                <span className="c-tn">{SENSOR_LABEL[s.sensor].name}</span>
                <span className="c-tv">{status === 'no_signal' ? '—' : fmt(s.value, s.unit)}<u>{s.unit}</u></span>
                <span className="c-ts"><em>{fmtSigma(t.z)}</em><span>{t.exp != null ? `twin ${fmt(t.exp, s.unit)}` : ''}</span></span>
              </button>
            )
          })}
          {h && sensors.length === 0 && <p className="c-note">No sensors reporting yet.</p>}
        </div>
      </section>

      <section className="c-panel c-right" aria-label="Twin health">
        <h2 className="c-ph">Twin health</h2>
        {health && !hasVib ? (
          <p className="c-note">The twin needs a vibration sensor, and this machine has none.</p>
        ) : engine?.state === 'ok' ? (
          <>
            <div className="c-hi"><span className="c-hn">{engine.hi.toFixed(2)}</span><span className={`c-hw is-${hb.cls}`}>{hb.word}</span></div>
            <div className={`c-segs is-${hb.cls}`}>{Array.from({ length: 20 }, (_, i) => <i key={i} className={i < filled ? 'f' : ''} />)}</div>
            <dl className="c-kv">
              <div><dt>P-point</dt><dd>{engine.p_point ? 'Reached' : 'Not reached'}</dd></div>
              <div><dt>Time to failure</dt><dd>{engine.ttf_h == null ? '—' : engine.ttf_h >= 1 ? `${engine.ttf_h.toFixed(1)} h` : `${Math.max(1, Math.round(engine.ttf_h * 60))} min`}<small>trend extrapolation</small></dd></div>
            </dl>
            {lead != null && <p className="c-callout">Twin flagged it {lead} s before the alert.</p>}
            {m.flaggedAt != null && m.alertAt == null && <p className="c-callout">Twin flagged it. No vibration alert has fired.</p>}
          </>
        ) : (
          <p className="c-note">{{ untrained: 'No twin yet. Run the machine healthy, then train.', no_signal: 'No signal. The twin cannot judge without live data.', idle: 'The machine is idle.' }[engine?.state] ?? 'Waiting for the engine…'}</p>
        )}
        {hasVib && engine && engine.state !== 'no_signal' && (
          <div className="c-act">
            <button className="c-btn" onClick={doTrain} disabled={training}>{training ? 'Training…' : 'Train on last 30 min'}</button>
            {note && <span className="c-note" role="status">{note}</span>}
          </div>
        )}
      </section>

      <section className="c-panel c-bottom" aria-label="Trend">
        <h2 className="c-ph">{selected ? SENSOR_LABEL[selected].name : 'Trend'}
          {!real && hasVib && (
            <span className="c-faults" role="group" aria-label="Inject a simulated fault">
              {FAULTS.map(([k, label]) => (
                <button key={k} className="c-fb" aria-pressed={fault.on === k} disabled={fault.busy} onClick={() => runFault(k, fault.on !== k)}>{label}</button>
              ))}
              <button className="c-fb" disabled={fault.busy} onClick={() => runFault('reset')}>Reset</button>
              {fault.err && <span className="c-warn" role="status">{fault.err}</span>}
            </span>
          )}
          <span className="c-key"><i className="k-meas" />measured<i className="k-exp" />twin expects</span></h2>
        <div className="c-chart"><TrendChart rows={twin?.history} sensor={selected} flaggedAt={m.flaggedAt} alertAt={m.alertAt} limit={limit} /></div>
      </section>
        </>
      )}
    </main>
  )
}
