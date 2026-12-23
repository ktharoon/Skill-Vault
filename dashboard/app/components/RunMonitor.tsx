'use client'

import { useEffect, useState } from 'react'

export default function RunMonitor() {
  const [runs, setRuns] = useState<{ id: string; status: string; task: string }[]>([])

  useEffect(() => {
    fetch('/api/runs')
      .then((r) => r.json())
      .then((data: any) => setRuns(data || []))
  }, [])

  return (
    <div className="space-y-3">
      {runs.length === 0 ? (
        <p className="text-xs text-slate-500">No runs yet</p>
      ) : (
        runs.map((run) => (
          <div key={run.id} className="flex items-center gap-3 px-3 py-2 rounded-lg bg-slate-900/50 border border-slate-800">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            <span className="text-xs font-mono">{run.id.split('-')[1]}</span>
            <span className="ml-auto text-xs text-slate-400">{run.status}</span>
          </div>
        ))
      )}
    </div>
  )
}
