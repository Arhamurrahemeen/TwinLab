import { useCallback, useState } from 'react'
import { usePoll } from '../hooks/usePoll'
import { getEngine, getHealth, getTwin, trainEngine } from '../api'

/**
 * Everything the console screen shows, polled every 3 s (same cadence as TwinHealth).
 * error is set while a poll is failing; the last good values stay in place.
 */
export function useConsoleData(id) {
  const h = usePoll((s) => getHealth(id, s), 3000, [id])
  const t = usePoll((s) => getTwin(id, s), 3000, [id])
  const e = usePoll((s) => getEngine(id, s), 3000, [id])
  const [busy, setBusy] = useState(false)

  const train = useCallback(async () => {
    setBusy(true)
    try {
      const r = await trainEngine(id, 30)
      e.reload?.()
      return r.state === 'trained' ? `Trained on ${r.n_rows} healthy windows.` : `Not trained: ${r.reason ?? 'not enough data'}`
    } catch (err) {
      return `Training failed: ${err.message}`
    } finally { setBusy(false) }
  }, [id, e])

  return { health: h.data, twin: t.data, engine: e.data, error: h.error || t.error || e.error, training: busy, train, reloadEngine: e.reload }
}
