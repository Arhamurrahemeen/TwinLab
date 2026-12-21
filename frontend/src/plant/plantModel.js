// Plant floor: grouping, placement, pipes and tag text. Pure functions, no React, no DOM. Status is never derived here:
// it arrives from /fleet as health.status.

const SEVERITY = { danger: 0, check: 1, no_signal: 2, ok: 3 }
const WORD = { danger: 'DANGER', check: 'CHECK', no_signal: 'NO SIGNAL', ok: 'OK' }
const sev = (s) => SEVERITY[s] ?? 2
const num = (v) => typeof v === 'number' && Number.isFinite(v)

export const plantOf = (row) => row.plant || row.location || 'Unassigned'

/** One entry per plant: { name, count, worst }, most machines first, then by name. */
export function plantsOf(fleet) {
  const by = new Map()
  for (const r of fleet ?? []) {
    const name = plantOf(r), s = r.health?.status ?? 'no_signal'
    const e = by.get(name) ?? { name, count: 0, worst: 'ok' }
    e.count += 1
    if (sev(s) < sev(e.worst)) e.worst = s
    by.set(name, e)
  }
  return [...by.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name))
}

export const defaultPlant = (fleet) => plantsOf(fleet)[0]?.name ?? null

const COL_X = -5.7, COL_STEP = 3.8, ROW_Z = -3.5, ROW_STEP = 5.8, PER_ROW = 4, NUDGE = 0.9

/** [{ id, x, z, rot }]: the registry layout when valid, else two automatic rows; machines sharing a spot are nudged apart. */
export function placeMachines(rows) {
  let auto = 0
  const placed = (rows ?? []).map((r) => {
    const l = r.layout
    if (l && num(l.x) && num(l.z)) return { id: r.device_id, x: l.x, z: l.z, rot: num(l.rot) ? l.rot : 0 }
    const i = auto++
    return { id: r.device_id, x: COL_X + COL_STEP * (i % PER_ROW), z: ROW_Z + ROW_STEP * Math.floor(i / PER_ROW), rot: 0 }
  })
  const seen = new Map()
  for (const p of placed) {
    const key = `${p.x.toFixed(2)},${p.z.toFixed(2)}`, n = seen.get(key) ?? 0
    seen.set(key, n + 1)
    p.z += NUDGE * n
  }
  return placed
}

/** Footprint of the placed machines plus a 3 m margin, never smaller than 14 x 10 m (a one-machine plant still gets a room):
 *  sizes the floor, the wall and the camera framing. */
export function hallBounds(placed) {
  const MIN_W = 14, MIN_D = 10, M = 3
  if (!placed?.length) return { minX: -MIN_W / 2, maxX: MIN_W / 2, minZ: -MIN_D / 2, maxZ: MIN_D / 2 }
  const xs = placed.map((p) => p.x), zs = placed.map((p) => p.z)
  let minX = Math.min(...xs) - M, maxX = Math.max(...xs) + M, minZ = Math.min(...zs) - M, maxZ = Math.max(...zs) + M
  const padX = Math.max(0, MIN_W - (maxX - minX)) / 2, padZ = Math.max(0, MIN_D - (maxZ - minZ)) / 2
  return { minX: minX - padX, maxX: maxX + padX, minZ: minZ - padZ, maxZ: maxZ + padZ }
}

/** Segments { x1, z1, x2, z2 }: a header run along the back wall plus one drop from it to each machine's centre. */
export function pipeRoutes(placed) {
  if (!placed?.length) return []
  const xs = placed.map((p) => p.x), hz = Math.min(...placed.map((p) => p.z)) - 2.2
  const header = { x1: Math.min(...xs) - 1, z1: hz, x2: Math.max(...xs) + 1, z2: hz }
  return [header, ...placed.map((p) => ({ x1: p.x, z1: hz, x2: p.x, z2: p.z }))]
}

/** Worst status first (danger, check, no_signal, ok), then by name. */
export const worstFirst = (rows) =>
  [...(rows ?? [])].sort((a, b) => sev(a.health?.status) - sev(b.health?.status) || String(a.name).localeCompare(String(b.name)))

/** Short tag label: the id without its leading plant segment ('NK-M-01' -> 'M-01'); detail only for danger / check. */
export function tagText(row) {
  const parts = String(row.device_id).split('-')
  const s = row.health?.status ?? 'no_signal'
  return {
    id: parts.length > 1 ? parts.slice(1).join('-') : parts[0],
    word: WORD[s] ?? WORD.no_signal,
    detail: s === 'danger' || s === 'check' ? row.health?.headline ?? null : null,
  }
}
