// Console screen: which detailed model a machine gets, which part carries which sensor,
// and the twin-deviation bands. Pure functions, no React, no DOM.

const MODEL_FOR = { motor: 'motor', pump: 'pump', compressor: 'compressor', genset: 'genset', generator: 'genset', chiller: 'chiller' }

/** asset_type from the device registry -> model file key, or null (no detailed model, e.g. cold_storage). */
export const modelKeyFor = (assetType) => MODEL_FOR[String(assetType ?? '').toLowerCase()] ?? null

/** sensor -> name of the `part_<name>` mesh that carries it (tint + selection). Pick a part you can see from the default camera
 *  (the compressor's bearing_de is hidden behind its motor, so its vibration is shown on the housing = compressor head). */
export const PART_FOR = {
  motor: { vibration: 'bearing_de', temperature: 'housing', load_current: 'terminal', humidity: 'housing' },
  pump: { vibration: 'bearing_de', temperature: 'casing', load_current: 'terminal', humidity: 'housing' },
  compressor: { vibration: 'housing', temperature: 'housing', load_current: 'terminal', humidity: 'housing' },
  genset: { vibration: 'housing', temperature: 'exhaust', load_current: 'terminal', fuel_level: 'base', humidity: 'housing' },
  chiller: { vibration: 'housing', temperature: 'coil', load_current: 'terminal', humidity: 'housing' },
}

/** sensor -> name of the `pin_<name>` empty its label hangs from. Falls back to `housing` when a model has no such pin. */
export const PIN_FOR = {
  motor: { vibration: 'bearing_de', temperature: 'housing', load_current: 'terminal', humidity: 'housing' },
  pump: { vibration: 'bearing_de', temperature: 'casing', load_current: 'terminal', humidity: 'housing' },
  compressor: { vibration: 'bearing_de', temperature: 'housing', load_current: 'terminal', humidity: 'housing' },
  genset: { vibration: 'housing', temperature: 'exhaust', load_current: 'terminal', fuel_level: 'base', humidity: 'housing' },
  chiller: { vibration: 'housing', temperature: 'housing', load_current: 'terminal', humidity: 'housing' },
}

export const SENSOR_LABEL = {
  vibration: { name: 'Vibration', unit: 'g' },
  temperature: { name: 'Temperature', unit: '°C' },
  humidity: { name: 'Humidity', unit: '%' },
  load_current: { name: 'Load current', unit: 'A' },
  fuel_level: { name: 'Fuel level', unit: '%' },
}

/** Twin deviation band for a z-score: < 2 ok, 2..<3 check, >= 3 danger, 'none' when unknown. Not the alert verdict. */
export function bandOf(z) {
  if (z == null || Number.isNaN(Number(z))) return 'none'
  const a = Math.abs(Number(z))
  return a >= 3 ? 'danger' : a >= 2 ? 'check' : 'ok'
}

/** '+1.4σ', '−0.3σ' (real minus), '±0.0σ' when |z| < 0.05, '—' when unknown. */
export function fmtSigma(z) {
  if (z == null || Number.isNaN(Number(z))) return '—'
  const v = Number(z)
  if (Math.abs(v) < 0.05) return '±0.0σ'
  return `${v > 0 ? '+' : '−'}${Math.abs(v).toFixed(1)}σ`
}
