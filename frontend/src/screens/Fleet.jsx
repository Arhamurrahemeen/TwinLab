import { useMemo, useState } from 'react'
import { getFleet, getFeed, discoverDevices } from '../api'
import { usePoll } from '../hooks/usePoll'
import { StatusChip, WORD, RANK, limitText } from '../status'
import { openMachine } from '../nav'
import Twin from '../twin/Twin'
import TopBar from '../components/TopBar'
import RegisterDevice from '../components/RegisterDevice'

const plantOf = (d) => d.plant || d.location || 'Unassigned'

function ago(iso) {
  // Mongo hands back naive UTC datetimes; without a zone JS would read them as local time
  const t = new Date(/Z|[+-]\d\d:\d\d$/.test(iso) ? iso : `${iso}Z`)
  const m = Math.round((Date.now() - t) / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m} min ago`
  if (m < 1440) return `${Math.floor(m / 60)} h ago`
  return t.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
}

const FEED_STATUS = { critical: 'danger', warning: 'check' }

export function sinceText(ms) {
  const m = Math.floor((Date.now() - ms) / 60000)
  return m < 1 ? 'under a minute' : m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min`
}

// An alert belongs in "Needs attention" only while its condition is still true:
// the sensor is still out of limits, or a consumable came due in the last 24 h.
function stillActive(a, byId) {
  if (a.alert_type === 'consumable_reorder') return Date.now() - new Date(/Z|[+-]\d\d:\d\d$/.test(a.created_at) ? a.created_at : `${a.created_at}Z`) < 86_400_000
  const s = byId[a.device_id]?.health.sensors.find((x) => x.sensor === a.sensor)
  return !!s && (s.status === 'danger' || s.status === 'check')
}

function Tile({ d, big }) {
  const h = d.health
  return (
    <button className={`t ${big ? 't--big' : ''} ${h.status === 'no_signal' ? 't--grey' : ''}`} onClick={() => openMachine(d.device_id)} aria-label={`${d.name}: ${WORD[h.status]}. ${h.headline}`}>
      <span className={`tag ${d.source === 'hardware' ? 'tag--real' : ''}`}>{d.source === 'hardware' ? 'REAL SENSOR' : 'SIMULATED'}</span>
      <span className="t__n" title={d.name}>{d.name}</span>
      <span className="p">{plantOf(d)}{big && d.asset_type ? ` · ${d.asset_type.replace(/_/g, ' ')}` : ''}</span>
      <Twin device={d} spin="hover" className="t__twin" />
      {big && <span className="hint">Open to rotate the twin and inspect each part</span>}
      <StatusChip status={h.status} size={big ? 'xl' : 'md'} />
      <span className="r">
        {h.headline}
        {big && h.trend?.name && <small>{h.trend.title}</small>}
        {big && h.sensors[0]?.since_ms && <small>{limitText(h.sensors[0])} · for {sinceText(h.sensors[0].since_ms)}</small>}
      </span>
    </button>
  )
}

export default function Fleet() {
  const { data: fleet, error, reload } = usePoll(getFleet, 3000)
  const { data: feed, error: feedError } = usePoll((s) => getFeed(12, s), 5000)
  const { data: unregistered } = usePoll(discoverDevices, 15000)
  const [plant, setPlant] = useState(null)
  const [adding, setAdding] = useState(false)

  const plants = useMemo(() => {
    const m = new Map()
    for (const d of fleet ?? []) m.set(plantOf(d), (m.get(plantOf(d)) ?? 0) + 1)
    return [...m]
  }, [fleet])
  const shown = (fleet ?? []).filter((d) => !plant || plantOf(d) === plant)
  const lead = shown.length > 0 && shown[0].health.status !== 'ok'
  // rows the small tiles (+ the Add tile) fill in two columns; the lead tile and feed span them all
  const rows = Math.max(2, Math.ceil((shown.length - (lead ? 1 : 0) + 1) / 2))
  // small tiles + the Add tile = shown.length cells in two columns; an odd count leaves one bare cell,
  // so the Add tile takes both columns
  const addWide = lead && shown.length % 2 === 1
  // latest alert per machine + sensor + kind: the feed lists what needs attention, not every repeat
  const attention = useMemo(() => {
    const seen = new Set()
    const byId = Object.fromEntries((fleet ?? []).map((d) => [d.device_id, d]))
    const list = (feed ?? []).filter((a) => stillActive(a, byId)).filter((a) => {
      const k = `${a.device_id}|${a.sensor}|${a.alert_type}`
      if (seen.has(k)) return false
      seen.add(k)
      return true
    })
    // worst first, like every other list: DANGER above CHECK, consumables (shown as DUE) last; newest first within a status
    const rank = (a) => a.alert_type === 'consumable_reorder' ? 9 : RANK[FEED_STATUS[a.severity] ?? 'check']
    return [...list].sort((x, y) => rank(x) - rank(y)).slice(0, 8)
  }, [feed, fleet])
  const names = Object.fromEntries((fleet ?? []).map((d) => [d.device_id, d.name]))

  return (
    <main className="screen">
      <h1 className="sr-only">All machines</h1>
      <TopBar live={!error} actions={<><a className="btn-o" href="#/plant">Plant view</a><a className="btn-o" href="#/floor">Floor view (TV)</a></>}>
        <nav className="tabs" aria-label="Plants">
          <button className="tab" aria-pressed={!plant} onClick={() => setPlant(null)}>All plants · {fleet?.length ?? 0}</button>
          {plants.map(([p, n]) => (
            <button key={p} className="tab" aria-pressed={plant === p} onClick={() => setPlant(p)}>{p} · {n}</button>
          ))}
        </nav>
      </TopBar>

      <nav className="rib" aria-label="Every machine, worst first">
        {shown.map((d) => (
          <button key={d.device_id} className="rc" onClick={() => openMachine(d.device_id)} aria-label={`${d.name}: ${WORD[d.health.status]}`}>
            <StatusChip status={d.health.status} size="lg" />
            <span className="rc__n" title={d.name}>{d.name}</span>
          </button>
        ))}
      </nav>

      {error && !fleet && (
        <div className="empty" role="alert">
          <p>Can’t reach TwinLab right now. It keeps trying every few seconds; if this stays, check that the TwinLab server is running.</p>
          <p><button className="btn" onClick={reload}>Retry</button></p>
        </div>
      )}
      {fleet && shown.length === 0 && <p className="empty">No machines registered yet. Add one to see its twin here.</p>}

      <div className="fleet" style={{ '--rows': rows }}>
        {shown.map((d, i) => <Tile key={d.device_id} d={d} big={i === 0 && lead} />)}
        <button className={`t t--add ${addWide ? 't--wide' : ''}`} onClick={() => setAdding(true)}>
          <b>+ Add machine</b>
          <span className="p">{unregistered?.length ? `${unregistered.length} sensor${unregistered.length > 1 ? 's' : ''} found, not registered yet` : 'Register a sensor node'}</span>
        </button>
        <aside className="feed">
          <h2>Needs attention</h2>
          {/* feed is null until the first response: that is "not known yet", never "all clear" */}
          {feed == null && <p className="p" role="status">{feedError ? 'Can’t load alerts right now. Retrying.' : 'Checking alerts…'}</p>}
          {feed != null && attention.length === 0 && <p className="p">Nothing needs attention right now.</p>}
          {attention.map((a, i) => (
            <button key={i} className="al" onClick={() => openMachine(a.device_id)}>
              <StatusChip status={a.alert_type === 'consumable_reorder' ? 'ok' : FEED_STATUS[a.severity] ?? 'check'} label={a.alert_type === 'consumable_reorder' ? 'DUE' : a.alert_type === 'fuel_theft' ? 'THEFT' : undefined} size="sm" />
              <b>{names[a.device_id] ?? a.device_id}</b>
              <span className="al__d">{a.alert_type === 'consumable_reorder' ? `${Math.round(a.value)} h reached · reorder consumables` : `${(a.sensor ?? '').replace(/_/g, ' ')} ${a.value} ${a.unit}, ${a.detail}`} · {ago(a.created_at)}</span>
            </button>
          ))}
        </aside>
      </div>

      {adding && <RegisterDevice onCreated={() => setAdding(false)} onClose={() => setAdding(false)} />}
    </main>
  )
}
