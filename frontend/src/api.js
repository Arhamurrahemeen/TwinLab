const BASE = '/api'

async function _get(path, signal) {
  const res = await fetch(`${BASE}${path}`, { signal })
  if (!res.ok) throw new Error(`GET ${path} → ${res.status}`)
  return res.json()
}

export const getDevices = (signal) => _get('/devices', signal)

export const discoverDevices = (signal) => _get('/devices/discover', signal)

export async function deleteDevice(deviceId) {
  const res = await fetch(`${BASE}/devices/${deviceId}`, { method: 'DELETE' })
  if (!res.ok) throw new Error(`DELETE /devices/${deviceId} → ${res.status}`)
}

export const getReadings = (deviceId, sensor, limit = 50, rangeHours = 24, signal) =>
  _get(`/devices/${encodeURIComponent(deviceId)}/readings?sensor=${encodeURIComponent(sensor)}&limit=${limit}&range_hours=${rangeHours}`, signal)

export const getAlerts = (deviceId, limit = 50) =>
  _get(`/devices/${deviceId}/alerts?limit=${limit}`)

export const getRul = (deviceId) => _get(`/devices/${deviceId}/rul`)

export async function postChat(deviceId, message) {
  const res = await fetch(`${BASE}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ device_id: deviceId, message }),
  })
  if (!res.ok) throw new Error(`POST /chat → ${res.status}`)
  return res.json()
}

export const getFleet = (signal) => _get('/fleet', signal)

export const getHealth = (deviceId, signal) => _get(`/devices/${encodeURIComponent(deviceId)}/health`, signal)

export const getFeed = (limit = 12, signal) => _get(`/alerts?limit=${limit}`, signal)

// Phase 26: FYDP twin + engine (separate from the threshold verdict)
export const getEngine = (deviceId, signal) => _get(`/devices/${encodeURIComponent(deviceId)}/engine`, signal)
export const getTwin = (deviceId, signal) => _get(`/devices/${encodeURIComponent(deviceId)}/twin`, signal)

export async function trainEngine(deviceId, minutes = 30) {
  const res = await fetch(`${BASE}/devices/${encodeURIComponent(deviceId)}/engine/train?minutes=${minutes}`, { method: 'POST' })
  if (!res.ok) throw new Error(`POST engine/train → ${res.status}`)
  return res.json()
}

// Phase 27: console fault strip. The sim endpoint replaces the whole doc on PUT, so read, merge one injector, write back.
// Same injector shape and timing as sim-control/src/components/DeviceControl.jsx (60 s ramp, held 10 min).
export const getSim = (deviceId, signal) => _get(`/sim/${encodeURIComponent(deviceId)}`, signal)

export async function setFault(deviceId, name, on) {
  const doc = await getSim(deviceId)
  const now = Date.now()
  doc.inject = { ...(doc.inject ?? {}), [name]: on ? { active: true, since_ts: now, until_ts: now + 600_000, ramp_s: 60 } : { active: false, until_ts: 0 } }
  const res = await fetch(`${BASE}/sim/${encodeURIComponent(deviceId)}`, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(doc),
  })
  if (!res.ok) throw new Error(`PUT sim → ${res.status}`)
  return res.json()
}
