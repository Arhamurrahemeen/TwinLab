// Measured vs the twin's expected value for one sensor, from /twin history (vibration RMS and temperature only).
// Vertical markers: when the twin flagged (P-point) and when the threshold verdict left OK.
const KEYS = { vibration: ['rms', 'exp_rms'], temperature: ['temp', 'exp_temp'] }
const W = 800, H = 150, PAD = { l: 8, r: 8, t: 14, b: 22 }

export default function TrendChart({ rows, sensor, flaggedAt, alertAt, limit }) {
  const k = KEYS[sensor]
  if (!k) return <p className="c-note">The twin predicts vibration and temperature. Select one of those to see its trend.</p>
  const pts = (rows ?? []).filter((r) => r[k[0]] != null && r[k[1]] != null)
  if (pts.length < 2) return <p className="c-note">Collecting readings…</p>

  const t0 = pts[0].ts, t1 = pts[pts.length - 1].ts
  const vals = pts.flatMap((r) => [r[k[0]], r[k[1]]]).concat(limit != null ? [limit] : [])
  const lo = Math.min(...vals), hi = Math.max(...vals), span = hi - lo || Math.abs(hi) * 0.1 || 1
  const x = (t) => PAD.l + ((t - t0) / (t1 - t0 || 1)) * (W - PAD.l - PAD.r)
  const y = (v) => PAD.t + (1 - (v - (lo - span * 0.1)) / (span * 1.2)) * (H - PAD.t - PAD.b)
  const line = (key) => pts.map((r, i) => `${i ? 'L' : 'M'}${x(r.ts).toFixed(1)},${y(r[key]).toFixed(1)}`).join(' ')
  const mark = (t, label, cls) => t >= t0 && t <= t1 && (
    <g key={cls} className={`ct-mark ${cls}`}>
      <line x1={x(t)} x2={x(t)} y1={PAD.t} y2={H - PAD.b} />
      <text x={Math.min(x(t) + 4, W - 70)} y={H - 8}>{label}</text>
    </g>
  )

  return (
    <svg className="ct" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`${sensor}: measured against the twin's expected value`}>
      {limit != null && <line className="ct-limit" x1={PAD.l} x2={W - PAD.r} y1={y(limit)} y2={y(limit)} />}
      <path className="ct-exp" d={line(k[1])} />
      <path className="ct-meas" d={line(k[0])} />
      {mark(flaggedAt, 'Twin flags', 'is-twin')}
      {mark(alertAt, 'Alert', 'is-alert')}
    </svg>
  )
}
