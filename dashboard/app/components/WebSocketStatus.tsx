'use client'

import { useEffect, useState } from 'react'

export default function WebSocketStatus() {
  const [connected, setConnected] = useState(false)

  useEffect(() => {
    const ws = new WebSocket(
      (window.location.protocol === 'https:' ? 'wss:' : 'ws:') +
        window.location.host +
        '/ws'
    )
    ws.onopen = () => setConnected(true)
    ws.onclose = () => setConnected(false)
    return () => ws.close()
  }, [])

  return (
    <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-900/50 border border-slate-800">
      <span className={`w-2 h-2 rounded-full ${connected ? 'bg-emerald-500' : 'bg-rose-500'}`} />
      <span className="text-xs">{connected ? 'Gateway connected' : 'Gateway disconnected'}</span>
    </div>
  )
}
