import { useCallback, useEffect, useRef, useState } from 'react'

const TIMEOUT_MS = 8000

/**
 * Calls `fn(signal)` now and every `ms`; keeps the last good value on a failed call.
 * - never overlaps: a slow backend can't pile requests up behind each other
 * - aborts after TIMEOUT_MS, and drops a response that arrives after `deps` changed
 * - pauses while the tab is hidden, refreshes the moment it's visible again
 */
export function usePoll(fn, ms, deps = []) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const busy = useRef(null)   // AbortController of the request in flight
  const gen = useRef(0)       // bumps when deps change: older responses are stale

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const run = useCallback(async () => {
    if (busy.current) return
    const ctl = new AbortController()
    const timer = setTimeout(() => ctl.abort(), TIMEOUT_MS)
    const mine = gen.current
    busy.current = ctl
    try {
      const d = await fn(ctl.signal)
      if (mine === gen.current) { setData(d); setError(null) }
    } catch (e) {
      if (mine === gen.current) setError(e)
    } finally {
      clearTimeout(timer)
      if (busy.current === ctl) busy.current = null
    }
  }, deps)

  useEffect(() => {
    let id = null
    const start = () => { if (id == null) { run(); id = setInterval(run, ms) } }
    const stop = () => { clearInterval(id); id = null }
    const vis = () => (document.hidden ? stop() : start())
    if (!document.hidden) start()
    document.addEventListener('visibilitychange', vis)
    return () => {
      stop()
      document.removeEventListener('visibilitychange', vis)
      gen.current++
      busy.current?.abort()
      busy.current = null
    }
  }, [run, ms])

  return { data, error, reload: run }
}
