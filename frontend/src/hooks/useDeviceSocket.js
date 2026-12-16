import { useEffect, useRef, useState } from 'react'

const MAX_MESSAGES = 200
// 1 s, 2 s, 4 s … capped, with jitter so every open tab doesn't reconnect in the same instant after a backend restart
const backoff = (n) => Math.min(30000, 1000 * 2 ** n) * (0.75 + Math.random() * 0.5)

export function useDeviceSocket(deviceId) {
  const [messages, setMessages] = useState([])
  const [connected, setConnected] = useState(false)
  const wsRef = useRef(null)
  const timerRef = useRef(null)

  useEffect(() => {
    if (!deviceId) {
      setMessages([])
      setConnected(false)
      return
    }

    let cancelled = false
    let attempt = 0

    function connect() {
      if (cancelled) return
      const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const ws = new WebSocket(`${protocol}//${window.location.host}/ws/${deviceId}`)
      wsRef.current = ws

      ws.onopen = () => { if (!cancelled) { attempt = 0; setConnected(true) } }

      ws.onmessage = (event) => {
        if (cancelled) return
        try {
          const data = JSON.parse(event.data)
          setMessages(prev => {
            const next = [...prev, data]
            return next.length > MAX_MESSAGES ? next.slice(-MAX_MESSAGES) : next
          })
        } catch {}
      }

      ws.onclose = () => {
        if (cancelled || ws !== wsRef.current) return   // a superseded socket must not spawn a second one
        setConnected(false)
        clearTimeout(timerRef.current)
        timerRef.current = setTimeout(connect, backoff(attempt++))
      }

      ws.onerror = () => {
        ws.close()
      }
    }

    // network back (laptop wakes, phone off a dead spot): retry now, not at the end of a long backoff
    const online = () => {
      if (cancelled || wsRef.current?.readyState <= WebSocket.OPEN) return
      clearTimeout(timerRef.current)
      attempt = 0
      connect()
    }

    setMessages([])
    connect()
    addEventListener('online', online)

    return () => {
      cancelled = true
      removeEventListener('online', online)
      clearTimeout(timerRef.current)
      wsRef.current?.close()
      wsRef.current = null
      setConnected(false)
    }
  }, [deviceId])

  return { messages, connected }
}
