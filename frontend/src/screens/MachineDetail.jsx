import { useEffect, useMemo, useRef, useState } from 'react'
import { getHealth, getReadings, deleteDevice } from '../api'
import { usePoll } from '../hooks/usePoll'
import { useDeviceSocket } from '../hooks/useDeviceSocket'
import { StatusChip, fmt, limitText } from '../status'
import { sinceText } from './Fleet'
import Twin from '../twin/Twin'
import { kindFor, partFor } from '../twin/models'
import TopBar from '../components/TopBar'
import EditDevice from '../components/EditDevice'
import TrendChart from '../components/TrendChart'
import TwinHealth from '../components/TwinHealth'

const cap = (s) => s[0].toUpperCase() + s.slice(1)

export default function MachineDetail({ id }) {
  const { data: polled, error, reload } = usePoll((s) => getHealth(id, s), 3000, [id])
  const { messages, connected } = useDeviceSocket(id)

  // Values come live off the socket; status/headline stay on the 3 s backend verdict.
  const d = useMemo(() => {
    if (!polled?.health) return polled
    const latest = {}
    for (const m of messages) if (m.type !== 'alert') latest[m.sensor] = m.value
    const sensors = polled.health.sensors.map((s) => (s.sensor in latest ? { ...s, value: latest[s.sensor] } : s))
    return { ...polled, health: { ...polled.health, sensors } }
  }, [polled, messages])
  const [picked, setPicked] = useState(null)
  const [editing, setEditing] = useState(false)
  const pinsRef = useRef(null)
  const twinRef = useRef(null)

  // a fresh alert on the socket → refresh the verdict now, not in 3 s
  // Keyed on the newest message, not a count over the 200-message window (a count stops changing once old alerts slide out).
  const last = messages.at(-1)
  useEffect(() => { if (last?.type === 'alert') reload() }, [last, reload])

  const h = d?.health
  const stale = h?.status === 'no_signal'
  const lastAt = h?.last_seen_ms ? new Date(h.last_seen_ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : null
  // Same live value as the pins/table/chart; the backend still owns the words around it.
  const lead = !stale && h?.headline ? h.sensors[0] : null
  const headline = lead ? `${lead.label} ${fmt(lead.value, lead.unit)}` : h?.headline
  const kind = kindFor(d?.asset_type)
  const sensorName = picked ?? h?.sensors?.[0]?.sensor
  const sensor = h?.sensors?.find((s) => s.sensor === sensorName)

  const byPart = useMemo(() => {
    const m = new Map()
    for (const s of h?.sensors ?? []) {
      const p = partFor(kind, s.sensor)
      if (p) m.set(p, [...(m.get(p) ?? []), s])
    }
    return m
  }, [h, kind])

  const pickPart = (part) => {
    const s = byPart.get(part)?.[0]
    if (s) setPicked(s.sensor)
  }

  if (error && !d) {
    return (
      <div className="screen">
        <TopBar live={false} />
        <main className="empty" role="alert">
          <p>Can’t reach this machine right now. TwinLab keeps trying every few seconds.</p>
          <p><button className="btn" onClick={reload}>Retry</button> <a href="#/">Back to all machines</a></p>
        </main>
      </div>
    )
  }
  if (!d) return <div className="screen"><TopBar /><p className="empty">Loading machine…</p></div>

  const remove = async () => {
    if (!window.confirm(`Delete ${d.name}? Its readings stay in InfluxDB, but it disappears from TwinLab.`)) return
    await deleteDevice(d.device_id)
    location.hash = '#/'
  }

  return (
    <main className="screen">
      <TopBar live={connected || !error} />
      <nav className="crumb" aria-label="Breadcrumb"><a href="#/">All machines</a><span aria-hidden="true">/</span><span>{d.name}</span><a className="btn-s" style={{ marginLeft: 'auto' }} href={`#/console/${encodeURIComponent(d.device_id)}`}>Open console</a></nav>
      <div className="detail">
        <section className="stage" aria-label={`3D twin of ${d.name}`}>
          <div className="stage__meta">
            <h1>{d.name}</h1>
            <p className="p">{[d.plant || d.location, d.asset_type?.replace(/_/g, ' '), d.source === 'hardware' ? 'real sensor' : 'simulated'].filter(Boolean).join(' · ')}</p>
          </div>
          <Twin device={d} orbit selected={partFor(kind, sensorName)} onPick={pickPart} pinsRef={pinsRef} twinRef={twinRef} className="stage__twin" />
          <div className="pins" ref={pinsRef}>
            {[...byPart].map(([part, ss]) => (
              <div key={part} data-pin={part} className={`pin pin--${ss[0].status} ${partFor(kind, sensorName) === part ? 'pin--sel' : ''}`}>
                <button onClick={() => pickPart(part)} aria-pressed={partFor(kind, sensorName) === part} aria-label={`${cap(part)}: ${ss.map((s) => `${s.label} ${fmt(s.value, s.unit)}`).join(', ')}`}>
                  <i aria-hidden="true" />{cap(part)} · {fmt(ss[0].value, ss[0].unit)}
                </button>
              </div>
            ))}
          </div>
          <p className="hint stage__hint">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3" /><path d="M18 3v4h-4M6 21v-4h4" /></svg>
            Drag to rotate · scroll to zoom · tap a part to see its sensor
          </p>
          <button className="btn-s stage__reset" onClick={() => twinRef.current?.resetCamera()}>Reset view</button>
        </section>

        <aside className="side">
          <div aria-live="polite" aria-atomic="true">
            <StatusChip status={h.status} size="xxl" />
          </div>
          <p className="head-read">{headline}{stale ? null : sensor && <small>{limitText(sensor)}{sensor.since_ms ? ` · outside the limit for ${sinceText(sensor.since_ms)}` : ''}</small>}</p>

          <section className={`trend trend--${h.status}`} aria-label="Fault trend">
            <b>{h.trend.title}</b>
            <p>{h.trend.text}</p>
            {h.trend.checks.length > 0 && (
              <>
                <small>CHECK FIRST</small>
                <ul>{h.trend.checks.map((c) => <li key={c}>{c}</li>)}</ul>
              </>
            )}
          </section>

          {sensor && <SensorHistory deviceId={id} sensor={sensor} live={messages} />}

          <TwinHealth deviceId={id} sensors={d.sensors} />

          <table className={`sens ${stale ? 'sens--stale' : ''}`}>
            <thead><tr><th>Sensor</th><th>{stale ? `Last reading${lastAt ? ` (${lastAt})` : ''}` : 'Now'}</th><th>Limit</th><th>Status</th></tr></thead>
            <tbody>
              {h.sensors.map((s) => (
                <tr key={s.sensor} className={s.sensor === sensorName ? 'sel' : ''} onClick={() => setPicked(s.sensor)}>
                  <td><button className="rowbtn" aria-pressed={s.sensor === sensorName} onClick={() => setPicked(s.sensor)}>{s.label}</button></td>
                  <td>{fmt(s.value, s.unit)}</td>
                  <td>{limitText(s)}</td>
                  <td><StatusChip status={s.status} size="sm" /></td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="acts">
            <button className="btn" onClick={() => setEditing(true)}>Edit machine and limits</button>
            <span className="sp" />
            <button className="btn-danger" onClick={remove}>Delete machine</button>
          </div>
        </aside>
      </div>
      {editing && <EditDevice device={d} onUpdated={() => { setEditing(false); reload() }} onClose={() => setEditing(false)} />}
    </main>
  )
}

function SensorHistory({ deviceId, sensor, live }) {
  const { data } = usePoll((s) => getReadings(deviceId, sensor.sensor, 300, 1, s), 10000, [deviceId, sensor.sensor])
  const points = useMemo(() => {
    const hist = (data ?? []).map((p) => ({ t: new Date(p.ts).getTime(), v: p.value }))
    const last = hist.at(-1)?.t ?? 0
    const fresh = live.filter((m) => m.sensor === sensor.sensor && m.type !== 'alert' && m.ts > last).map((m) => ({ t: m.ts, v: m.value }))
    return [...hist, ...fresh].slice(-160)
  }, [data, live, sensor.sensor])
  return (
    <section className="chart" aria-label={`${sensor.label}, recent readings`}>
      <h2><span>{sensor.label} · {fmt(sensor.value, sensor.unit)}</span><span className="p">recent readings</span></h2>
      <TrendChart points={points} min={sensor.min} max={sensor.max} unit={sensor.unit} status={sensor.status} sinceMs={sensor.since_ms} />
    </section>
  )
}
