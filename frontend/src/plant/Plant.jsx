import { useEffect, useRef, useState } from 'react'
import { getFleet } from '../api'
import { usePoll } from '../hooks/usePoll'
import { openPlant } from '../nav'
import { mountPlantStage } from './PlantStage'
import { defaultPlant, placeMachines, plantOf, plantsOf, tagText, worstFirst } from './plantModel'
import './plant.css'

// Status as word + icon + pattern (never colour alone). Words and keys follow the backend verdict: ok | check | danger | no_signal.
const KIND = { danger: ['DANGER', 'danger'], check: ['CHECK', 'check'], ok: ['OK', 'ok'], no_signal: ['NO SIGNAL', 'nosig'] }
const ICON = {
  danger: <><circle cx="12" cy="12" r="9" /><path d="M12 7v6" /><circle cx="12" cy="16.6" r=".7" fill="currentColor" /></>,
  check: <><path d="M12 3.5 21.5 20h-19z" /><path d="M12 10v4.5" /><circle cx="12" cy="17.3" r=".7" fill="currentColor" /></>,
  ok: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  nosig: <><circle cx="12" cy="12" r="8" strokeDasharray="3 3" /><path d="M8 12h8" /></>,
}
const Chip = ({ status, label }) => {
  const [word, k] = KIND[status] ?? KIND.no_signal
  return (
    <span className={`pchip pchip--${k}`}>
      <svg viewBox="0 0 24 24" aria-hidden="true">{ICON[k]}</svg>
      {k === 'check' ? <span className="w">{label ?? word}</span> : <span>{label ?? word}</span>}
    </span>
  )
}

const DEMO_PLANT = 'NK Demo Plant (Simulated)'

export default function Plant({ plant }) {
  const { data: fleet, error } = usePoll(getFleet, 3000)
  const [theme, setTheme] = useState(() => (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'))
  const [sel, setSel] = useState(null)
  const [stageMsg, setStageMsg] = useState(null)
  const stageEl = useRef(null), tagsEl = useRef(null), stage = useRef(null)

  const all = fleet ?? []
  const plants = plantsOf(all)
  const name = plant ?? defaultPlant(all)
  const unknown = !!(fleet && plant && !plants.some((p) => p.name === plant))
  const rows = all.filter((r) => plantOf(r) === name)
  const placed = placeMachines(rows)
  const machines = rows.map((r, i) => ({ id: r.device_id, assetType: r.asset_type, x: placed[i].x, z: placed[i].z, rot: placed[i].rot, status: r.health?.status ?? 'no_signal', tag: tagText(r) }))
  const selected = rows.find((r) => r.device_id === sel) ?? null
  const count = (s) => rows.filter((r) => (r.health?.status ?? 'no_signal') === s).length
  const demo = name === DEMO_PLANT && rows.length > 0 && rows.every((r) => r.source === 'simulator')

  // one 3D stage for the lifetime of the screen; disposed on leaving
  useEffect(() => {
    stage.current = mountPlantStage(stageEl.current, {
      theme, tagsEl: tagsEl.current,
      onPick: (id) => setSel(id),
      onStatus: (st, msg) => setStageMsg(st === 'error' ? msg : null),
    })
    return () => { stage.current?.dispose(); stage.current = null }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])
  useEffect(() => { stage.current?.setTheme(theme) }, [theme])
  useEffect(() => { stage.current?.set({ machines, selected: selected?.device_id ?? null }) })
  useEffect(() => {
    const esc = (e) => { if (e.key === 'Escape') setSel(null) }
    addEventListener('keydown', esc)
    return () => removeEventListener('keydown', esc)
  }, [])

  return (
    <main className="plant" data-theme={theme}>
      <div className="p-scene">
        <div className="p-stage" ref={stageEl} aria-label={`3D hall of ${name ?? 'the plant'}`} />
        <div className="p-tags" ref={tagsEl} />
        {!fleet && !error && <p className="p-msg">Loading plant…</p>}
        {fleet && all.length === 0 && <p className="p-msg">No machines are registered yet.</p>}
        {unknown && <p className="p-msg">No such plant: {plant}. Pick one from the list above.</p>}
        {stageMsg && <p className="p-banner" role="status">{stageMsg}</p>}
      </div>

      <header className="p-bar">
        <a className="p-back" href="#/">← Fleet</a>
        <span className="p-brand">Twin<b>Lab</b></span>
        <span className="p-sep" />
        <label className="p-pick">
          <span className="p-lab">Plant</span>
          <select value={unknown ? '' : name ?? ''} onChange={(e) => { setSel(null); openPlant(e.target.value) }} disabled={!plants.length}>
            {unknown && <option value="">—</option>}
            {plants.map((p) => <option key={p.name} value={p.name}>{p.name} · {p.count}</option>)}
          </select>
        </label>
        {demo && <><span className="p-tag">DEMO PLANT</span><span className="p-tag">SIMULATED</span></>}
        <span className="p-counts">
          {['danger', 'check', 'no_signal', 'ok'].map((s) => count(s) > 0 && <Chip key={s} status={s} label={`${count(s)} ${KIND[s][0]}`} />)}
        </span>
        {error && <span className="p-warn" role="status">Connection lost, retrying…</span>}
        <span className="p-grow" />
        <div className="p-seg" role="group" aria-label="Theme">
          <button aria-pressed={theme === 'dark'} onClick={() => setTheme('dark')}>Dark</button>
          <button aria-pressed={theme === 'light'} onClick={() => setTheme('light')}>Light</button>
        </div>
      </header>

      <section className="p-card" aria-label="Selected machine">
        {selected ? (
          <>
            <h2 className="p-ch">{selected.name}</h2>
            <div className="p-cb">
              <Chip status={selected.health?.status ?? 'no_signal'} />
              <p className="p-head">{selected.health?.headline ?? '—'}</p>
              <dl className="p-kv">
                <div><dt>Plant</dt><dd>{plantOf(selected)}</dd></div>
                <div><dt>Type</dt><dd>{(selected.asset_type ?? '—').replace(/_/g, ' ')}</dd></div>
                <div><dt>Source</dt><dd>{selected.source === 'hardware' ? 'Real sensor' : 'Simulated'}</dd></div>
              </dl>
              <a className="p-open" href={`#/console/${encodeURIComponent(selected.device_id)}`}>Open console →</a>
            </div>
          </>
        ) : (
          <p className="p-note">Click a machine or a tag to see its status.</p>
        )}
      </section>

      <section className="p-table" aria-label="Machines, worst first">
        <table>
          <thead><tr><th>Status</th><th>Machine</th><th>Type</th><th>Reading</th></tr></thead>
          <tbody>
            {worstFirst(rows).map((r) => (
              <tr key={r.device_id} className={r.device_id === selected?.device_id ? 'is-sel' : ''}>
                <td><Chip status={r.health?.status ?? 'no_signal'} /></td>
                <td><button onClick={() => setSel(r.device_id)}>{r.name}</button></td>
                <td>{(r.asset_type ?? '—').replace(/_/g, ' ')}</td>
                <td>{r.health?.headline ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </main>
  )
}
